"""
CLI 命令行工具 - Typer 实现
============================
用法示例：
    python main.py ingest ./data/sample.pdf
    python main.py ask "这份合同的主要条款是什么？"
    python main.py summarize
    python main.py list-docs
"""
import json
from pathlib import Path
import typer
from typing import Optional

from src.rag_pipeline import RAGPipeline
from src.llm_engine import LLMEngine
from src.config import settings

app = typer.Typer(
    name="enterprise-copilot",
    help="企业文档智能处理 Copilot",
    add_completion=False,
)

pipeline: RAGPipeline | None = None


def get_pipeline() -> RAGPipeline:
    global pipeline
    if pipeline is None:
        pipeline = RAGPipeline()
    return pipeline


@app.command()
def ingest(
    file_path: str = typer.Argument(..., help="文档路径（支持 PDF/DOCX/XLSX/TXT/MD/CSV）"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="显示详细信息"),
):
    """
    上传并索引文档
    """
    p = get_pipeline()
    typer.echo(f"📄 正在解析文档: {file_path}")

    try:
        result = p.ingest(file_path)
        typer.secho(f"✅ 成功！", fg=typer.colors.GREEN, bold=True)
        typer.echo(f"   文件: {result['filename']}")
        typer.echo(f"   块数: {result['chunks_added']}")
        typer.echo(f"   耗时: {result['duration_ms']}ms")

        if verbose:
            typer.echo(f"\n   doc_id: {result['doc_id']}")
            typer.echo(f"   向量化耗时: {result.get('_embed_duration', 'N/A')}ms")

    except FileNotFoundError:
        typer.secho(f"❌ 文件不存在: {file_path}", fg=typer.colors.RED)
        raise typer.Exit(1)
    except Exception as e:
        typer.secho(f"❌ 索引失败: {e}", fg=typer.colors.RED)
        raise typer.Exit(1)


@app.command()
def ask(
    question: str = typer.Argument(..., help="要问的问题"),
    doc_id: Optional[str] = typer.Option(None, "--doc-id", help="限定文档ID"),
    top_k: int = typer.Option(5, "--top-k", help="检索块数"),
    stream: bool = typer.Option(False, "--stream", help="流式输出"),
):
    """
    问答
    """
    p = get_pipeline()
    typer.secho(f"🤔 正在思考...\n", fg=typer.colors.YELLOW)

    try:
        result = p.ask(question, top_k=top_k, doc_id=doc_id)

        if stream:
            # 流式输出
            words = result.answer.split()
            for i, word in enumerate(words):
                typer.echo(word + " ", nl=False)
                if (i + 1) % 10 == 0:
                    typer.echo("")
        else:
            typer.secho(result.answer, fg=typer.colors.WHITE)

        # 显示来源
        if result.sources:
            typer.echo(f"\n{'─' * 40}")
            typer.secho(f"📚 参考来源 ({len(result.sources)} 条):", fg=typer.colors.CYAN)
            for i, src in enumerate(result.sources, 1):
                typer.echo(f"  [{i}] {src['filename']} (相关度: {src['distance']:.3f})")

        typer.echo(f"\n⏱ 耗时: {result.duration_ms}ms")

    except Exception as e:
        typer.secho(f"❌ 问答失败: {e}", fg=typer.colors.RED)
        raise typer.Exit(1)


@app.command()
def summarize(
    doc_id: Optional[str] = typer.Option(None, "--doc-id", help="文档ID"),
    filename: Optional[str] = typer.Option(None, "--file", help="文件名"),
    pretty: bool = typer.Option(True, "--pretty/--no-pretty", help="美化输出"),
):
    """
    生成结构化摘要
    """
    p = get_pipeline()
    typer.secho("📋 正在生成结构化摘要...\n", fg=typer.colors.YELLOW)

    try:
        result = p.summarize(doc_id=doc_id, filename=filename)

        if pretty:
            output = json.dumps(result.summary, ensure_ascii=False, indent=2)
        else:
            output = json.dumps(result.summary, ensure_ascii=False)

        typer.echo(output)

        typer.echo(f"\n⏱ 耗时: {result.duration_ms}ms")

    except Exception as e:
        typer.secho(f"❌ 摘要生成失败: {e}", fg=typer.colors.RED)
        raise typer.Exit(1)


@app.command()
def list_docs():
    """
    列出已加载的文档
    """
    p = get_pipeline()
    docs = p.list_documents()

    if not docs:
        typer.secho("📭 暂无已加载的文档", fg=typer.colors.YELLOW)
        return

    stats = p.stats()
    typer.secho(f"📚 已加载 {len(docs)} 个文档（共 {stats['total_chunks']} 个块）\n",
                fg=typer.colors.GREEN, bold=True)

    table = []
    for doc in docs:
        table.append((doc["doc_id"], doc["filename"], doc["file_type"]))

    typer.echo(typer.style("doc_id", fg=typer.colors.CYAN) + " | " +
               typer.style("filename", fg=typer.colors.CYAN) + " | " +
               typer.style("type", fg=typer.colors.CYAN))
    typer.echo("-" * 60)
    for row in table:
        typer.echo(f"{row[0]} | {row[1]} | {row[2]}")


@app.command()
def delete(
    doc_id: Optional[str] = typer.Option(None, "--doc-id", help="文档ID"),
    filename: Optional[str] = typer.Option(None, "--file", help="文件名"),
):
    """
    删除已加载的文档
    """
    if not doc_id and not filename:
        typer.secho("❌ 请指定 --doc-id 或 --file", fg=typer.colors.RED)
        raise typer.Exit(1)

    p = get_pipeline()
    p.delete_document(doc_id=doc_id, filename=filename)
    typer.secho("✅ 文档已删除", fg=typer.colors.GREEN)


@app.command()
def logs(
    step: Optional[str] = typer.Option(None, "--step", help="按步骤过滤"),
    limit: int = typer.Option(20, "--limit", "-n", help="显示条数"),
):
    """
    查看运行时日志
    """
    from src.config import settings

    typer.echo(f"📋 最近 {limit} 条日志 (logs/ 目录)\n")

    log_dir = settings.LOGS_DIR
    if not log_dir.exists():
        typer.secho("📭 暂无日志", fg=typer.colors.YELLOW)
        return

    all_logs = []
    for log_file in sorted(log_dir.glob("*.jsonl"), reverse=True)[:3]:
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        record = json.loads(line.strip())
                        if step is None or record.get("step") == step:
                            all_logs.append(record)
                    except json.JSONDecodeError:
                        continue

    all_logs = all_logs[-limit:] if len(all_logs) > limit else all_logs
    all_logs.reverse()

    for log in all_logs:
        ts = log.get("timestamp", "")[11:19]
        step_name = log.get("step", "")
        doc_id = log.get("doc_id", "")[:8] if log.get("doc_id") else "global"
        out = log.get("output", {})

        color = {
            "parse": typer.colors.BLUE,
            "embed": typer.colors.MAGENTA,
            "retrieve": typer.colors.YELLOW,
            "generate": typer.colors.GREEN,
            "rag_ask": typer.colors.CYAN,
            "summarize": typer.colors.WHITE,
        }.get(step_name, typer.colors.WHITE)

        typer.echo(
            f"{typer.style(ts, fg=typer.colors.BLACK)} "
            f"{typer.style(f'[{step_name}]', fg=color, bold=True)} "
            f"{typer.style(doc_id, fg=typer.colors.BLACK)} "
            f"→ {out}"
        )


@app.command()
def stats():
    """
    显示系统统计
    """
    p = get_pipeline()
    s = p.stats()

    typer.secho("📊 系统统计\n", fg=typer.colors.GREEN, bold=True)
    typer.echo(f"  文档数量:    {s['document_count']}")
    typer.echo(f"  向量块总数:  {s['total_chunks']}")
    typer.echo(f"  嵌入模型:    {s['embedding_model']}")
    typer.echo(f"  LLM 模型:    {s['llm_model']}")


@app.command()
def check():
    """
    检查 Ollama 连接状态
    """
    lm = LLMEngine()
    health = lm.health_check()

    if health["connected"]:
        typer.secho("✅ Ollama 已连接", fg=typer.colors.GREEN)
        typer.echo(f"   当前模型: {health['current_model']}")
        typer.echo(f"   模型可用: {health['current_available']}")
        typer.echo(f"\n   可用模型列表:")
        for m in health["available_models"]:
            marker = "← 当前" if m == health["current_model"] else ""
            typer.echo(f"   - {m} {marker}")
    else:
        typer.secho("❌ Ollama 未连接", fg=typer.colors.RED)
        typer.echo(f"   错误: {health.get('error', '')}")
        typer.secho(f"\n💡 请运行以下命令启动 Ollama:", fg=typer.colors.YELLOW)
        typer.echo(f"   ollama serve")
        typer.echo(f"   ollama pull {settings.OLLAMA_MODEL}")


if __name__ == "__main__":
    app()
