"""
Enterprise Document Copilot - 统一启动入口
==========================================
支持三种启动方式：
    python main.py --web        # Streamlit Web UI
    python main.py --api        # FastAPI HTTP 服务
    python main.py --cli        # CLI 交互模式（交互式问答）
"""
import sys
import argparse
from pathlib import Path

# 确保 src 在 Python 路径中
sys.path.insert(0, str(Path(__file__).parent))

from src.config import settings


def start_web():
    """启动 Streamlit Web UI"""
    import subprocess
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "src/web/app.py",
        "--server.port", str(settings.STREAMLIT_PORT),
        "--server.address", "0.0.0.0",
        "--browser.gatherUsageStats", "false",
    ])


def start_api():
    """启动 FastAPI HTTP 服务"""
    import uvicorn
    from src.api import app
    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
    )


def start_cli():
    """启动交互式 CLI"""
    from src.rag_pipeline import RAGPipeline
    from src.llm_engine import LLMEngine

    print("=" * 50)
    print("  Enterprise Document Copilot - CLI 模式")
    print("=" * 50)
    print()

    # 检查 Ollama
    llm = LLMEngine()
    health = llm.health_check()
    if not health["connected"]:
        print("❌ Ollama 未连接！请先运行: ollama serve")
        print(f"   或运行: python main.py check")
        sys.exit(1)

    print(f"✅ Ollama 已连接，模型: {health['current_model']}")
    print(f"   可用模型: {health['available_models']}")
    print()
    print("📌 命令提示：")
    print("   ingest <文件路径>  - 索引文档")
    print("   ask <问题>        - 问答")
    print("   summarize         - 结构化摘要")
    print("   list              - 列出已加载文档")
    print("   logs              - 查看日志")
    print("   stats             - 系统统计")
    print("   quit / exit       - 退出")
    print()

    pipeline = RAGPipeline()

    while True:
        try:
            cmd = input(">>> ").strip()
            if not cmd:
                continue

            if cmd.lower() in ("quit", "exit", "q"):
                print("👋 再见！")
                break

            parts = cmd.split(maxsplit=1)
            action = parts[0].lower()

            if action == "ingest" and len(parts) > 1:
                r = pipeline.ingest(parts[1])
                print(f"✅ 已索引: {r['filename']}，{r['chunks_added']} 块，{r['duration_ms']}ms")

            elif action == "ask" and len(parts) > 1:
                result = pipeline.ask(parts[1])
                print(f"\n{result.answer}\n")
                print(f"📚 来源 ({len(result.sources)} 条):")
                for i, s in enumerate(result.sources, 1):
                    print(f"  [{i}] {s['filename']} (相关度: {s['distance']:.3f})")
                print(f"\n⏱ {result.duration_ms}ms\n")

            elif action == "summarize":
                result = pipeline.summarize()
                import json
                print(json.dumps(result.summary, ensure_ascii=False, indent=2))
                print(f"\n⏱ {result.duration_ms}ms\n")

            elif action == "list":
                docs = pipeline.list_documents()
                print(f"📚 已加载 {len(docs)} 个文档:")
                for d in docs:
                    print(f"  - {d['filename']} ({d['doc_id']})")

            elif action == "logs":
                from src.config import settings
                import json
                log_dir = settings.LOGS_DIR
                if log_dir.exists():
                    logs = []
                    for f in sorted(log_dir.glob("*.jsonl"), reverse=True)[:1]:
                        with open(f) as lf:
                            logs = [json.loads(l) for l in lf if l.strip()]
                    for log in logs[-10:]:
                        print(f"  {log.get('timestamp','')[11:19]} [{log.get('step','')}] → {log.get('output',{})}")
                else:
                    print("暂无日志")

            elif action == "stats":
                s = pipeline.stats()
                print(f"📊 文档: {s['document_count']} 个，共 {s['total_chunks']} 块")
                print(f"   模型: {s['llm_model']}")

            else:
                print("未知命令，输入 help 查看")

        except KeyboardInterrupt:
            print("\n👋 再见！")
            break
        except Exception as e:
            print(f"❌ 错误: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Enterprise Document Copilot - 企业文档智能处理助手"
    )
    parser.add_argument(
        "--web", action="store_true", help="启动 Streamlit Web UI (默认)"
    )
    parser.add_argument(
        "--api", action="store_true", help="启动 FastAPI HTTP 服务"
    )
    parser.add_argument(
        "--cli", action="store_true", help="启动交互式 CLI"
    )
    parser.add_argument(
        "--check", action="store_true", help="检查 Ollama 连接状态"
    )

    args = parser.parse_args()

    if args.check:
        from src.llm_engine import LLMEngine
        lm = LLMEngine()
        h = lm.health_check()
        print(json.dumps(h, ensure_ascii=False, indent=2))

    elif args.api:
        start_api()

    elif args.cli:
        start_cli()

    else:
        # 默认启动 Web UI
        print(f"🚀 启动 Web UI: http://localhost:{settings.STREAMLIT_PORT}")
        print(f"   或访问 API: http://localhost:{settings.API_PORT}/docs")
        start_web()
