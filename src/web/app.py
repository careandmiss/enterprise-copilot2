"""
Streamlit Web UI - 企业文档智能处理 Copilot
"""
import sys
from pathlib import Path

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import json
from src.rag_pipeline import RAGPipeline
from src.llm_engine import LLMEngine
from src.config import settings

# 页面配置
st.set_page_config(
    page_title="Enterprise Document Copilot",
    page_icon="📄",
    layout="wide",
)

# 初始化 session state
if "pipeline" not in st.session_state:
    st.session_state.pipeline = RAGPipeline()

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# 侧边栏
with st.sidebar:
    st.title("📄 文档管理")

    # 上传文档
    st.subheader("上传文档")
    uploaded_files = st.file_uploader(
        "支持 PDF / Word / Excel / TXT / MD",
        type=["pdf", "docx", "xlsx", "txt", "md"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        for file in uploaded_files:
            # 保存到临时文件
            temp_path = Path(settings.DATA_DIR) / file.name
            with open(temp_path, "wb") as f:
                f.write(file.getvalue())

            # 索引文档
            with st.spinner(f"正在索引 {file.name}..."):
                try:
                    result = st.session_state.pipeline.ingest(str(temp_path))
                    st.success(f"✅ {file.name}: {result['chunks_added']} 块")
                except Exception as e:
                    st.error(f"❌ {file.name}: {e}")

    # 已加载文档
    st.subheader("已加载文档")
    try:
        docs = st.session_state.pipeline.list_documents()
        if docs:
            for doc in docs:
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.text(doc["filename"])
                with col2:
                    if st.button("删除", key=f"del_{doc['doc_id']}"):
                        st.session_state.pipeline.delete_document(doc_id=doc["doc_id"])
                        st.rerun()
        else:
            st.info("暂无文档")
    except Exception as e:
        st.error(f"获取文档列表失败: {e}")

    # 系统状态
    st.subheader("系统状态")
    try:
        stats = st.session_state.pipeline.stats()
        st.write(f"📊 文档: {stats['document_count']} 个")
        st.write(f"🧩 块数: {stats['total_chunks']} 块")
        st.write(f"🤖 模型: {stats['llm_model']}")
    except Exception as e:
        st.error(f"获取统计失败: {e}")

    # 检查 Ollama
    if st.button("检查 Ollama 连接"):
        llm = LLMEngine()
        health = llm.health_check()
        if health["connected"]:
            st.success(f"✅ 已连接: {health['current_model']}")
        else:
            st.error(f"❌ 未连接: {health.get('error', '未知错误')}")

# 主区域
st.title("🤖 Enterprise Document Copilot")
st.markdown("基于本地 Ollama 的 RAG 智能助手")

# 标签页
tab1, tab2, tab3 = st.tabs(["💬 智能问答", "📋 结构化摘要", "📝 日志查看"])

# 问答标签页
with tab1:
    st.subheader("智能问答")

    # 显示对话历史
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # 输入框
    question = st.chat_input("输入您的问题...")

    if question:
        # 添加用户消息
        st.session_state.chat_history.append({"role": "user", "content": question})

        with st.chat_message("user"):
            st.markdown(question)

        # 生成回答
        with st.chat_message("assistant"):
            with st.spinner("思考中..."):
                try:
                    result = st.session_state.pipeline.ask(question)

                    # 显示回答
                    st.markdown(result.answer)

                    # 显示来源
                    if result.sources:
                        with st.expander("📚 查看来源"):
                            for i, src in enumerate(result.sources, 1):
                                st.markdown(
                                    f"**[{i}] {src['filename']}** "
                                    f"(相关度: {src['distance']:.3f})"
                                )
                                st.caption(src['excerpt'])

                    # 添加助手消息
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": result.answer,
                    })

                except Exception as e:
                    st.error(f"生成回答失败: {e}")

    # 清空对话
    if st.button("清空对话"):
        st.session_state.chat_history = []
        st.rerun()

# 结构化摘要标签页
with tab2:
    st.subheader("结构化摘要")

    col1, col2 = st.columns(2)

    with col1:
        # 选择文档
        try:
            docs = st.session_state.pipeline.list_documents()
            doc_options = ["全部文档"] + [d["filename"] for d in docs]
            selected_doc = st.selectbox("选择文档", doc_options)
        except Exception:
            doc_options = ["全部文档"]
            selected_doc = st.selectbox("选择文档", doc_options)

    with col2:
        if st.button("生成摘要"):
            with st.spinner("生成中..."):
                try:
                    filename = None if selected_doc == "全部文档" else selected_doc
                    result = st.session_state.pipeline.summarize(filename=filename)

                    # 显示摘要
                    st.json(result.summary)

                    st.info(f"⏱ 耗时: {result.duration_ms}ms")

                except Exception as e:
                    st.error(f"生成摘要失败: {e}")

# 日志标签页
with tab3:
    st.subheader("运行日志")

    try:
        log_dir = settings.LOGS_DIR
        if log_dir.exists():
            log_files = sorted(log_dir.glob("*.jsonl"), reverse=True)

            if log_files:
                selected_log = st.selectbox(
                    "选择日志文件",
                    [f.name for f in log_files]
                )

                log_path = log_dir / selected_log
                with open(log_path) as f:
                    logs = [json.loads(line) for line in f if line.strip()]

                # 显示日志表格
                import pandas as pd
                df = pd.DataFrame(logs)
                if not df.empty:
                    st.dataframe(df, use_container_width=True)
                else:
                    st.info("日志为空")
            else:
                st.info("暂无日志文件")
        else:
            st.info("日志目录不存在")
    except Exception as e:
        st.error(f"读取日志失败: {e}")

# 页脚
st.markdown("---")
st.caption("Enterprise Document Copilot | Powered by Ollama & ChromaDB")
