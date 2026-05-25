"""
PDF 解析器
==========
"""
import hashlib
from pathlib import Path
from .base import BaseParser, ParsedDocument, DocumentChunk
from src.logger import pipeline_logger


class PDFParser(BaseParser):
    SUPPORTED_EXTENSIONS = [".pdf"]

    def parse(self, file_path: Path) -> ParsedDocument:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            raise ImportError("请安装 PyPDF2: pip install PyPDF2>=3.0.0")

        doc_id = hashlib.md5(file_path.name.encode()).hexdigest()[:16]
        texts: list[tuple[int, str]] = []  # (page_num, text)

        reader = PdfReader(str(file_path))
        total_pages = len(reader.pages)

        for page_num, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                texts.append((page_num, text.strip()))

        # 合并所有文本
        full_text = "\n\n".join(f"[第 {pn} 页]\n{t}" for pn, t in texts)

        # 分块
        chunks = self.chunk_text(full_text, file_path.name)
        for i, chunk in enumerate(chunks):
            chunk.metadata["page_start"] = texts[i][0] if i < len(texts) else 1
            chunk.metadata["total_pages"] = total_pages

        pipeline_logger.log(
            step="parse",
            doc_id=doc_id,
            input_data={"file": str(file_path), "pages": total_pages},
            output_data={"chunks": len(chunks), "chars": len(full_text)},
        )

        return ParsedDocument(
            doc_id=doc_id,
            filename=file_path.name,
            file_type="pdf",
            chunks=chunks,
            metadata={"pages": total_pages, "source": str(file_path)},
        )

    def chunk_text(self, text: str, filename: str) -> list[DocumentChunk]:
        from src.config import settings

        chunks = []
        chunk_size = settings.CHUNK_SIZE
        overlap = settings.CHUNK_OVERLAP
        paragraphs = text.split("\n\n")
        current = ""

        for para in paragraphs:
            if len(current) + len(para) < chunk_size:
                current += para + "\n\n"
            else:
                if current.strip():
                    chunks.append(DocumentChunk(
                        chunk_id="",
                        content=current.strip(),
                        metadata={"source_file": filename, "file_type": "pdf"},
                    ))
                # 保留 overlap
                current = current[-overlap:] + para + "\n\n"

        if current.strip():
            chunks.append(DocumentChunk(
                chunk_id="",
                content=current.strip(),
                metadata={"source_file": filename, "file_type": "pdf"},
            ))

        return chunks
