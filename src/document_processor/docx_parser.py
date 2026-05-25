"""
Word (DOCX) 解析器
==================
"""
import hashlib
from pathlib import Path
from .base import BaseParser, ParsedDocument, DocumentChunk
from src.logger import pipeline_logger


class DOCXParser(BaseParser):
    SUPPORTED_EXTENSIONS = [".docx", ".doc"]

    def parse(self, file_path: Path) -> ParsedDocument:
        try:
            import docx
        except ImportError:
            raise ImportError("请安装 python-docx: pip install python-docx>=1.1.0")

        doc_id = hashlib.md5(file_path.name.encode()).hexdigest()[:16]
        paragraphs: list[str] = []
        tables: list[str] = []

        doc = docx.Document(str(file_path))

        # 提取段落
        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text.strip())

        # 提取表格
        for i, table in enumerate(doc.tables):
            table_text = f"[表格 {i + 1}]\n"
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text:
                    table_text += row_text + "\n"
            tables.append(table_text)

        # 合并
        full_text = "\n".join(paragraphs) + "\n\n" + "\n\n".join(tables)

        chunks = self.chunk_text(full_text, file_path.name)
        for chunk in chunks:
            chunk.metadata["has_tables"] = len(tables) > 0
            chunk.metadata["paragraph_count"] = len(paragraphs)

        pipeline_logger.log(
            step="parse",
            doc_id=doc_id,
            input_data={"file": str(file_path)},
            output_data={"chunks": len(chunks), "paragraphs": len(paragraphs), "tables": len(tables)},
        )

        return ParsedDocument(
            doc_id=doc_id,
            filename=file_path.name,
            file_type="docx",
            chunks=chunks,
            metadata={
                "paragraphs": len(paragraphs),
                "tables": len(tables),
                "source": str(file_path),
            },
        )

    def chunk_text(self, text: str, filename: str) -> list[DocumentChunk]:
        from src.config import settings

        chunks = []
        chunk_size = settings.CHUNK_SIZE
        overlap = settings.CHUNK_OVERLAP
        paragraphs = [p for p in text.split("\n") if p.strip()]
        current = ""

        for para in paragraphs:
            if len(current) + len(para) < chunk_size:
                current += para + "\n"
            else:
                if current.strip():
                    chunks.append(DocumentChunk(
                        chunk_id="",
                        content=current.strip(),
                        metadata={"source_file": filename, "file_type": "docx"},
                    ))
                current = current[-overlap:] + para + "\n"

        if current.strip():
            chunks.append(DocumentChunk(
                chunk_id="",
                content=current.strip(),
                metadata={"source_file": filename, "file_type": "docx"},
            ))

        return chunks
