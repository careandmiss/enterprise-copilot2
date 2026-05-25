"""
测试用例
=========
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.document_processor import parse_document
from src.vector_store import VectorStore
from src.llm_engine import LLMEngine
from src.rag_pipeline import RAGPipeline


def test_parse_documents():
    """测试文档解析"""
    print("=== 测试文档解析 ===")

    test_files = [
        "data/员工手册.md",
        "data/技术方案.md",
        "data/季度报告.md",
    ]

    for fp in test_files:
        path = Path(fp)
        if not path.exists():
            print(f"⚠ 跳过（文件不存在）: {fp}")
            continue

        doc = parse_document(fp)
        assert doc is not None, f"解析失败: {fp}"
        assert len(doc.chunks) > 0, f"分块为空: {fp}"
        print(f"✅ {doc.filename}")
        print(f"   类型: {doc.file_type}")
        print(f"   块数: {len(doc.chunks)}")
        print(f"   元数据: {doc.metadata}")
        print()


def test_vector_store():
    """测试向量存储"""
    print("=== 测试向量存储 ===")

    vs = VectorStore(persist_path="/tmp/test_chroma")

    # 解析文档
    doc = parse_document("data/员工手册.md")
    assert doc is not None

    # 添加
    result = vs.add_document(doc)
    print(f"✅ 添加成功: {result['chunks_added']} 块, {result['duration_ms']}ms")

    # 检索
    chunks = vs.retrieve("年假有多少天", top_k=3)
    assert len(chunks) > 0, "检索结果为空"
    print(f"✅ 检索成功: {len(chunks)} 条结果")
    for c in chunks:
        print(f"   [{c.metadata.get('filename','')}] "
              f"相关度={1 - c.distance:.3f} "
              f"→ {c.content[:50]}...")

    # 统计
    stats = vs.stats()
    print(f"✅ 统计: {stats['document_count']} 文档, {stats['total_chunks']} 块")

    # 清理
    vs.delete_by_doc_id(doc.doc_id)
    print(f"✅ 清理完成")


def test_llm_engine():
    """测试 LLM 引擎"""
    print("=== 测试 LLM 引擎 ===")

    lm = LLMEngine()

    # 健康检查
    health = lm.health_check()
    print(f"健康状态: {health['status']}")
    print(f"已连接: {health['connected']}")
    print(f"当前模型: {health['current_model']}")

    if not health['connected']:
        print("⚠ Ollama 未连接，跳过生成测试")
        return

    # 生成测试
    result = lm.generate(
        prompt="请用一句话介绍自己。",
        temperature=0.7,
    )
    print(f"✅ 生成结果: {result[:100]}...")


def test_rag_pipeline():
    """测试完整 RAG Pipeline"""
    print("=== 测试 RAG Pipeline ===")

    # 清理旧数据
    vs = VectorStore(persist_path="/tmp/test_chroma")
    for doc in vs.list_documents():
        vs.delete_by_doc_id(doc["doc_id"])

    pipeline = RAGPipeline(vector_store=vs)

    # 索引文档
    for fp in ["data/员工手册.md", "data/技术方案.md", "data/季度报告.md"]:
        path = Path(fp)
        if not path.exists():
            continue
        r = pipeline.ingest(fp)
        print(f"✅ 索引 {r['filename']}: {r['chunks_added']} 块, {r['duration_ms']}ms")

    # 问答测试 1
    q1 = "员工有多少天带薪年假？"
    print(f"\n问题: {q1}")
    r1 = pipeline.ask(q1)
    print(f"回答: {r1.answer[:200]}...")
    print(f"来源: {[s['filename'] for s in r1.sources]}")
    print(f"耗时: {r1.duration_ms}ms")

    # 问答测试 2
    q2 = "Q1营收是多少？同比增长了多少？"
    print(f"\n问题: {q2}")
    r2 = pipeline.ask(q2)
    print(f"回答: {r2.answer[:200]}...")
    print(f"来源: {[s['filename'] for s in r2.sources]}")

    # 问答测试 3
    q3 = "系统的技术架构是怎样的？"
    print(f"\n问题: {q3}")
    r3 = pipeline.ask(q3)
    print(f"回答: {r3.answer[:200]}...")

    # 清理
    for doc in vs.list_documents():
        vs.delete_by_doc_id(doc["doc_id"])
    print("\n✅ 全部测试完成")


if __name__ == "__main__":
    import os
    os.chdir(Path(__file__).parent.parent)

    try:
        test_parse_documents()
        test_vector_store()
        test_llm_engine()
        test_rag_pipeline()
        print("\n🎉 所有测试通过！")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
