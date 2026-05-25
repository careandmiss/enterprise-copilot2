"""
向量存储模块 - ChromaDB 封装
=============================
支持文档的向量化存储、检索、按文档分组管理
"""
import time
from dataclasses import dataclass
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer

from src.config import settings
from src.logger import pipeline_logger
from src.document_processor.base import ParsedDocument


@dataclass
class RetrievedChunk:
    """检索结果"""
    content: str
    metadata: dict[str, Any]
    distance: float
    doc_id: str
    chunk_index: int


class VectorStore:
    """
    ChromaDB 向量存储封装
    ======================
    功能：
    - 向量化文档块并存储
    - 相似度检索
    - 按文档管理（添加/删除/列表）
    """

    def __init__(self, persist_path: str | None = None):
        persist_path = persist_path or str(settings.VECTOR_STORE_PATH)

        self._client = chromadb.PersistentClient(
            path=persist_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        # 加载嵌入模型
        self._embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL)

        # 集合名称
        self._collection_name = "enterprise_docs"

        # 获取或创建集合
        self._collection = self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"description": "企业文档向量库"},
        )

    def add_document(self, doc: ParsedDocument) -> dict:
        """
        将解析后的文档添加到向量库
        ============================
        """
        start = time.time()

        # 批量生成嵌入
        texts = [chunk.content for chunk in doc.chunks]
        embeddings = self._embedding_model.encode(texts, show_progress_bar=False)

        # 构建 ChromaDB 格式的 metadata
        metadatas = []
        for i, chunk in enumerate(doc.chunks):
            meta = {
                "doc_id": doc.doc_id,
                "filename": doc.filename,
                "file_type": doc.file_type,
                "chunk_index": i,
                **doc.metadata,
                **chunk.metadata,
            }
            metadatas.append(meta)

        # 去重：如果 doc_id 已存在，先删除
        self.delete_by_doc_id(doc.doc_id)

        # 添加到集合
        self._collection.add(
            ids=[f"{doc.doc_id}_{i}" for i in range(len(doc.chunks))],
            embeddings=embeddings.tolist(),
            documents=texts,
            metadatas=metadatas,
        )

        duration_ms = int((time.time() - start) * 1000)

        pipeline_logger.log(
            step="embed",
            doc_id=doc.doc_id,
            input_data={"filename": doc.filename, "chunks": len(doc.chunks)},
            output_data={"duration_ms": duration_ms, "model": settings.EMBEDDING_MODEL},
        )

        return {
            "doc_id": doc.doc_id,
            "filename": doc.filename,
            "chunks_added": len(doc.chunks),
            "duration_ms": duration_ms,
        }

    def retrieve(self, query: str, top_k: int | None = None, doc_id: str | None = None) -> list[RetrievedChunk]:
        """
        检索与查询最相关的文档块
        =======================
        """
        top_k = top_k or settings.TOP_K
        start = time.time()

        # 查询向量
        query_embedding = self._embedding_model.encode([query])

        # 过滤条件：只查某个文档
        where_filter = {"doc_id": doc_id} if doc_id else None

        results = self._collection.query(
            query_embeddings=query_embedding.tolist(),
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        retrieved = []
        if results["documents"] and results["documents"][0]:
            for i, (doc, meta, dist) in enumerate(zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            )):
                retrieved.append(RetrievedChunk(
                    content=doc,
                    metadata=meta,
                    distance=dist,
                    doc_id=meta.get("doc_id", ""),
                    chunk_index=meta.get("chunk_index", i),
                ))

        duration_ms = int((time.time() - start) * 1000)

        pipeline_logger.log(
            step="retrieve",
            doc_id=None,
            input_data={"query": query[:100], "top_k": top_k},
            output_data={"results": len(retrieved), "duration_ms": duration_ms},
        )

        return retrieved

    def list_documents(self) -> list[dict]:
        """列出所有已存储的文档"""
        all_meta = self._collection.get(include=["metadatas"])

        doc_map: dict[str, dict] = {}
        for meta in all_meta["metadatas"]:
            doc_id = meta.get("doc_id", "")
            if doc_id and doc_id not in doc_map:
                doc_map[doc_id] = {
                    "doc_id": doc_id,
                    "filename": meta.get("filename", ""),
                    "file_type": meta.get("file_type", ""),
                }

        return list(doc_map.values())

    def delete_by_doc_id(self, doc_id: str):
        """删除指定 doc_id 的所有块"""
        try:
            items = self._collection.get(where={"doc_id": doc_id}, include=["ids"])
            if items["ids"]:
                self._collection.delete(ids=items["ids"])
                pipeline_logger.info("delete", doc_id, f"Deleted {len(items['ids'])} chunks")
        except Exception:
            pass

    def delete_by_filename(self, filename: str):
        """按文件名删除文档"""
        items = self._collection.get(where={"filename": filename}, include=["ids"])
        if items["ids"]:
            self._collection.delete(ids=items["ids"])
            pipeline_logger.info("delete", None, f"Deleted {len(items['ids'])} chunks for {filename}")

    def count(self) -> int:
        """返回向量库中的总块数"""
        return self._collection.count()

    def stats(self) -> dict:
        """返回统计信息"""
        docs = self.list_documents()
        return {
            "total_chunks": self.count(),
            "document_count": len(docs),
            "documents": docs,
            "embedding_model": settings.EMBEDDING_MODEL,
        }
