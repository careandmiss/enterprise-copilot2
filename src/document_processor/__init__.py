"""
文档处理器统一入口
=================
"""
from pathlib import Path
from typing import Literal
from .base import BaseParser, ParsedDocument, DocumentFactory
from .pdf_parser import PDFParser
from .docx_parser import DOCXParser
from .xlsx_parser import XLSXParser
from .txt_parser import TXTParser

# 注册所有解析器
DocumentFactory.register(PDFParser())
DocumentFactory.register(DOCXParser())
DocumentFactory.register(XLSXParser())
DocumentFactory.register(TXTParser())


def parse_document(file_path: str | Path) -> ParsedDocument | None:
    """
    解析单个文档文件
    自动识别格式并选择对应解析器
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    doc = DocumentFactory.parse(path)
    if doc is None:
        supported = [".pdf", ".docx", ".doc", ".xlsx", ".xls", ".txt", ".md", ".csv", ".json"]
        raise ValueError(f"不支持的文件格式: {path.suffix}，支持的格式: {supported}")

    return doc


def parse_documents_batch(file_paths: list[str | Path]) -> list[ParsedDocument]:
    """批量解析多个文档"""
    results = []
    for fp in file_paths:
        try:
            doc = parse_document(fp)
            if doc:
                results.append(doc)
        except Exception as e:
            # 单个文件失败不影响其他文件
            print(f"[警告] 解析失败 {fp}: {e}")
    return results


__all__ = [
    "parse_document",
    "parse_documents_batch",
    "ParsedDocument",
    "DocumentChunk",
    "DocumentFactory",
]
