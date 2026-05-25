"""
RAG Pipeline - 检索增强生成核心流程
====================================
整合：文档解析 → 向量存储 → 检索 → 生成
"""
import json
import time
from dataclasses import dataclass, field
from typing import Any
from src.config import settings, get_system_prompt
from src.document_processor import parse_document, ParsedDocument
from src.vector_store import VectorStore, RetrievedChunk
from src.llm_engine import LLMEngine
from src.logger import pipeline_logger


@dataclass
class QAResponse:
    """问答响应结构"""
    answer: str
    sources: list[dict[str, Any]]
    doc_id: str | None
    query: str
    duration_ms: int


@dataclass
class SummaryResponse:
    """结构化摘要响应"""
    summary: dict
    sources: list[dict[str, Any]]
    duration_ms: int


class RAGPipeline:
    """
    检索增强生成 Pipeline
    ====================
    用法示例：
        pipeline = RAGPipeline()
        pipeline.ingest("data/sample.pdf")
        result = pipeline.ask("这份文档的主要内容是什么？")
    """

    def __init__(
        self,
        vector_store: VectorStore | None = None,
        llm_engine: LLMEngine | None = None,
    ):
        self.vector_store = vector_store or VectorStore()
        self.llm = llm_engine or LLMEngine()

    # ===== 文档管理 =====

    def ingest(self, file_path: str) -> dict:
        """
        加载并索引文档
        =============
        """
        start = time.time()

        # 解析文档
        doc = parse_document(file_path)
        if not doc:
            raise ValueError(f"无法解析文件: {file_path}")

        # 写入向量库
        result = self.vector_store.add_document(doc)

        duration_ms = int((time.time() - start) * 1000)
        result["duration_ms"] = duration_ms
        result["status"] = "success"

        return result

    def ingest_batch(self, file_paths: list[str]) -> list[dict]:
        """批量加载文档"""
        results = []
        for fp in file_paths:
            try:
                r = self.ingest(fp)
                results.append(r)
            except Exception as e:
                results.append({
                    "file": fp,
                    "status": "error",
                    "error": str(e),
                })
        return results

    # ===== 问答 =====

    def ask(
        self,
        question: str,
        top_k: int | None = None,
        doc_id: str | None = None,
        include_sources: bool = True,
    ) -> QAResponse:
        """
        检索 + 生成回答
        ===============
        """
        start = time.time()
        top_k = top_k or settings.TOP_K

        # 1. 检索相关块
        chunks = self.vector_store.retrieve(question, top_k=top_k, doc_id=doc_id)

        if not chunks:
            return QAResponse(
                answer="未找到相关内容文档，请先上传文档。",
                sources=[],
                doc_id=doc_id,
                query=question,
                duration_ms=int((time.time() - start) * 1000),
            )

        # 2. 构建上下文（带引用标注）
        context = self._build_context_with_sources(chunks)

        # 3. 构建提示词
        prompt = f"""基于以下文档内容，回答用户的问题。

## 文档内容：
{context}

## 用户问题：
{question}

请根据文档内容准确回答，并在引用时标注来源。"""

        # 4. 调用 LLM 生成
        answer = self.llm.generate(
            prompt=prompt,
            system_prompt=get_system_prompt("qa"),
            temperature=0.3,
        )

        # 5. 格式化来源
        sources = []
        for chunk in chunks:
            sources.append({
                "filename": chunk.metadata.get("filename", ""),
                "chunk_index": chunk.chunk_index,
                "distance": round(chunk.distance, 4),
                "excerpt": chunk.content[:200] + ("..." if len(chunk.content) > 200 else ""),
                "doc_id": chunk.doc_id,
            })

        duration_ms = int((time.time() - start) * 1000)

        pipeline_logger.log(
            step="rag_ask",
            doc_id=doc_id,
            input_data={"question": question, "chunks_retrieved": len(chunks)},
            output_data={"answer_len": len(answer), "duration_ms": duration_ms},
        )

        return QAResponse(
            answer=answer,
            sources=sources,
            doc_id=doc_id,
            query=question,
            duration_ms=duration_ms,
        )

    # ===== 结构化摘要 =====

    def summarize(
        self,
        doc_id: str | None = None,
        filename: str | None = None,
    ) -> SummaryResponse:
        """
        生成结构化摘要（JSON 格式）
        ==========================
        """
        start = time.time()

        # 如果指定了 doc_id 或 filename，检索该文档内容
        if doc_id or filename:
            filter_meta = {}
            if doc_id:
                filter_meta["doc_id"] = doc_id
            if filename:
                filter_meta["filename"] = filename

            # 直接从向量库获取所有块
            try:
                all_chunks = self.vector_store._collection.get(
                    where=filter_meta,
                    include=["documents", "metadatas"],
                )
                texts = all_chunks.get("documents", [])
                metadatas = all_chunks.get("metadatas", [])
            except Exception:
                texts = []
                metadatas = []
        else:
            # 全局摘要：取 top-20 块
            chunks = self.vector_store.retrieve("企业文档摘要", top_k=20)
            texts = [c.content for c in chunks]
            metadatas = [c.metadata for c in chunks]

        if not texts:
            return SummaryResponse(
                summary={"error": "未找到文档内容"},
                sources=[],
                duration_ms=int((time.time() - start) * 1000),
            )

        # 构建摘要上下文
        context = "\n\n".join(texts[:10])  # 最多取前10块

        prompt = f"""请提取以下文档的结构化摘要信息。

## 文档内容：
{context[:4000]}

## 输出要求：
严格返回 JSON 格式，字段说明：
- "company": 公司/组织名称（string）
- "products": 产品/服务列表（array of strings）
- "key_metrics": 关键数据指标（array of objects, 每个含 name/value/description）
- "events": 重要事件列表（array of objects, 每个含 date/event/description）
- "timeline": 时间线（array of objects, 每个含 year/event）
- "key_points": 主要结论/要点（array of strings）
- "summary_text": 一段话总结（string）

请只返回 JSON，不要包含任何其他文字。"""

        summary_data = self.llm.generate_json(
            prompt=prompt,
            system_prompt=get_system_prompt("summary"),
        )

        sources = [
            {
                "filename": m.get("filename", ""),
                "doc_id": m.get("doc_id", ""),
            }
            for m in metadatas[:5]
        ]

        duration_ms = int((time.time() - start) * 1000)

        pipeline_logger.log(
            step="summarize",
            doc_id=doc_id,
            input_data={"doc_id": doc_id, "chunks": len(texts)},
            output_data={"summary_keys": list(summary_data.keys()) if isinstance(summary_data, dict) else [], "duration_ms": duration_ms},
        )

        return SummaryResponse(
            summary=summary_data,
            sources=sources,
            duration_ms=duration_ms,
        )

    # ===== 辅助方法 =====

    def _build_context_with_sources(self, chunks: list[RetrievedChunk]) -> str:
        """将检索结果格式化为带编号的上下文"""
        parts = []
        for i, chunk in enumerate(chunks, start=1):
            filename = chunk.metadata.get("filename", "unknown")
            parts.append(
                f"[来源 {i}: {filename}, 相关度={1 - chunk.distance:.3f}]\n"
                f"{chunk.content}"
            )
        return "\n\n".join(parts)

    # ===== 状态查询 =====

    def list_documents(self) -> list[dict]:
        """列出已加载的文档"""
        return self.vector_store.list_documents()

    def delete_document(self, doc_id: str | None = None, filename: str | None = None):
        """删除文档"""
        if doc_id:
            self.vector_store.delete_by_doc_id(doc_id)
        elif filename:
            self.vector_store.delete_by_filename(filename)

    def stats(self) -> dict:
        """返回系统统计"""
        return {
            **self.vector_store.stats(),
            "llm_model": settings.OLLAMA_MODEL,
            "embedding_model": settings.EMBEDDING_MODEL,
        }
