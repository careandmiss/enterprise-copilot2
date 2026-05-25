"""
FastAPI 路由
=============
"""
import json
import tempfile
import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.rag_pipeline import RAGPipeline
from src.llm_engine import LLMEngine
from src.config import settings
from src.logger import pipeline_logger

# ===== 数据模型 =====

class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, description="用户问题")
    top_k: int = Field(default=5, ge=1, le=20, description="检索块数")
    doc_id: Optional[str] = Field(default=None, description="限定文档ID")

class SummarizeRequest(BaseModel):
    doc_id: Optional[str] = Field(default=None, description="文档ID")
    filename: Optional[str] = Field(default=None, description="文件名")

class HealthResponse(BaseModel):
    status: str
    pipeline: dict
    llm: dict

# ===== 全局 Pipeline =====

pipeline: RAGPipeline | None = None
llm: LLMEngine | None = None


def get_pipeline() -> RAGPipeline:
    global pipeline
    if pipeline is None:
        pipeline = RAGPipeline()
    return pipeline


def get_llm() -> LLMEngine:
    global llm
    if llm is None:
        llm = LLMEngine()
    return llm


# ===== API 实例 =====

app = FastAPI(
    title="Enterprise Document Copilot API",
    description="企业文档智能处理 Copilot - REST API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===== 路由 =====

@app.get("/health", response_model=HealthResponse, tags=["系统"])
async def health_check():
    """健康检查"""
    p = get_pipeline()
    lm = get_llm()
    return HealthResponse(
        status="ok",
        pipeline=p.stats(),
        llm=lm.health_check(),
    )


@app.post("/ingest", tags=["文档"])
async def ingest_file(file: UploadFile = File(...)):
    """
    上传并索引文档
    ==============
    支持 PDF/DOCX/XLSX/TXT/MD/CSV
    """
    p = get_pipeline()

    # 保存到临时文件
    with tempfile.NamedTemporaryFile(
        delete=False, suffix=Path(file.filename).suffix
    ) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        result = p.ingest(tmp_path)
        return {
            "status": "success",
            "message": f"文档 {file.filename} 已成功索引",
            **result,
        }
    except Exception as e:
        pipeline_logger.error("api_ingest", None, str(e))
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        os.unlink(tmp_path)


@app.post("/ask", tags=["问答"])
async def ask_question(req: AskRequest):
    """
    问答接口
    =======
    基于已索引的文档回答问题
    """
    p = get_pipeline()
    result = p.ask(
        question=req.question,
        top_k=req.top_k,
        doc_id=req.doc_id,
    )
    return {
        "answer": result.answer,
        "sources": result.sources,
        "doc_id": result.doc_id,
        "query": result.query,
        "duration_ms": result.duration_ms,
    }


@app.post("/summarize", tags=["摘要"])
async def summarize_document(req: SummarizeRequest):
    """
    结构化摘要
    =========
    生成 JSON 格式的结构化摘要
    """
    p = get_pipeline()
    result = p.summarize(doc_id=req.doc_id, filename=req.filename)
    return {
        "summary": result.summary,
        "sources": result.sources,
        "duration_ms": result.duration_ms,
    }


@app.get("/documents", tags=["文档"])
async def list_documents():
    """列出所有已加载的文档"""
    p = get_pipeline()
    return {"documents": p.list_documents()}


@app.delete("/documents/{doc_id}", tags=["文档"])
async def delete_document(doc_id: str):
    """删除指定文档"""
    p = get_pipeline()
    p.delete_document(doc_id=doc_id)
    return {"status": "success", "message": f"文档 {doc_id} 已删除"}


@app.get("/logs", tags=["日志"])
async def get_logs(
    limit: int = Query(default=50, ge=1, le=500),
    step: Optional[str] = None,
):
    """
    查看运行时日志
    =============
    支持按 step 过滤（parse/embed/retrieve/generate/rag_ask/summarize）
    """
    log_dir = settings.LOGS_DIR
    if not log_dir.exists():
        return {"logs": []}

    logs = []
    for log_file in sorted(log_dir.glob("*.jsonl"), reverse=True)[:3]:
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                    if step is None or record.get("step") == step:
                        logs.append(record)
                except json.JSONDecodeError:
                    continue

    logs = logs[-limit:] if len(logs) > limit else logs
    return {"logs": logs, "total": len(logs)}


@app.get("/stats", tags=["系统"])
async def get_stats():
    """系统统计信息"""
    p = get_pipeline()
    return p.stats()
