"""
文本解析器（TXT / MD / CSV / JSON）
===================================
"""
import hashlib
from pathlib import Path
from .base import BaseParser, ParsedDocument, DocumentChunk
from src.logger import pipeline_logger


class TXTParser(BaseParser):
    SUPPORTED_EXTENSIONS = [".txt", ".md", ".csv", ".json", ".log"]

    def parse(self, file_path: Path) -> ParsedDocument:
        # 检测编码
        text = self._read_with_encoding(file_path)
        doc_id = hashlib.md5(file_path.name.encode()).hexdigest()[:16]
        chunks = self.chunk_text(text, file_path.name)

        pipeline_logger.log(
            step="parse",
            doc_id=doc_id,
            input_data={"file": str(file_path), "encoding": "utf-8"},
            output_data={"chunks": len(chunks), "chars": len(text)},
        )

        return ParsedDocument(
            doc_id=doc_id,
            filename=file_path.name,
            file_type=file_path.suffix.lstrip("."),
            chunks=chunks,
            metadata={"source": str(file_path), "encoding": "utf-8"},
        )

    def _read_with_encoding(self, file_path: Path) -> str:
        """尝试多种编码读取文件"""
        encodings = ["utf-8", "gbk", "gb2312", "utf-16", "latin-1"]
        for enc in encodings:
            try:
                return file_path.read_text(encoding=enc)
            except (UnicodeDecodeError, UnicodeError):
                continue
        # 最后 fallback
        return file_path.read_text(encoding="utf-8", errors="ignore")

    def chunk_text(self, text: str, filename: str) -> list[DocumentChunk]:
        from src.config import settings

        chunks = []
        chunk_size = settings.CHUNK_SIZE
        overlap = settings.CHUNK_OVERLAP
        # 按行分块
        lines = text.split("\n")
        current = ""

        for line in lines:
            if len(current) + len(line) < chunk_size:
                current += line + "\n"
            else:
                if current.strip():
                    chunks.append(DocumentChunk(
                        chunk_id="",
                        content=current.strip(),
                        metadata={"source_file": filename, "file_type": "txt"},
                    ))
                current = current[-overlap:] + line + "\n"

        if current.strip():
            chunks.append(DocumentChunk(
                chunk_id="",
                content=current.strip(),
                metadata={"source_file": filename, "file_type": "txt"},
            ))

        return chunks
