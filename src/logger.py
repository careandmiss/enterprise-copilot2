"""
日志工具 - 结构化 JSONL 日志，记录 RAG 全流程中间结果
======================================================
"""
import json
import time
from datetime import datetime
from pathlib import Path
from loguru import logger
from src.config import settings


class PipelineLogger:
    """
    RAG Pipeline 专用日志记录器
    - 输出到 logs/YYYY-MM-DD.jsonl（结构化 JSONL）
    - 同时输出到控制台（彩色格式化）
    """

    def __init__(self):
        self.log_file = self._get_log_file()
        self._setup_logger()

    def _get_log_file(self) -> Path:
        today = datetime.now().strftime("%Y-%m-%d")
        return settings.LOGS_DIR / f"{today}.jsonl"

    def _setup_logger(self):
        # 移除默认 handler
        logger.remove()

        # 控制台输出（彩色）
        logger.add(
            sink=lambda msg: print(msg, end=""),
            format="<level>{time:HH:mm:ss}</level> | <level>{level: <8}</level> | <level>{message}</level>",
            level=settings.LOG_LEVEL,
            colorize=True,
        )

        # 文件输出（JSONL）
        logger.add(
            sink=str(self.log_file),
            format="{message}",
            rotation="00:00",        # 每天轮转
            retention=f"{settings.LOG_RETENTION_DAYS} days",
            enqueue=True,
            serialize=True,
        )

    def log(self, step: str, doc_id: str | None, input_data: dict, output_data: dict, level: str = "INFO"):
        """记录一条 Pipeline 日志"""
        duration_ms = output_data.pop("_duration_ms", 0) if isinstance(output_data, dict) else 0
        record = {
            "timestamp": datetime.now().isoformat(),
            "step": step,
            "doc_id": doc_id or "global",
            "input": input_data,
            "output": output_data,
            "duration_ms": duration_ms,
        }
        logger.log(level, json.dumps(record, ensure_ascii=False))

    def info(self, step: str, doc_id: str | None, msg: str, **kwargs):
        logger.info(f"[{step}] {msg} | doc={doc_id} | {kwargs}")

    def error(self, step: str, doc_id: str | None, msg: str, **kwargs):
        logger.error(f"[{step}] {msg} | doc={doc_id} | {kwargs}")


# 全局单例
pipeline_logger = PipelineLogger()
