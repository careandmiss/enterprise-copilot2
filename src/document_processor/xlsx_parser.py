"""
Excel (XLSX) 解析器
===================
"""
import hashlib
from pathlib import Path
from .base import BaseParser, ParsedDocument, DocumentChunk
from src.logger import pipeline_logger


class XLSXParser(BaseParser):
    SUPPORTED_EXTENSIONS = [".xlsx", ".xls"]

    def parse(self, file_path: Path) -> ParsedDocument:
        try:
            import openpyxl
        except ImportError:
            raise ImportError("请安装 openpyxl: pip install openpyxl>=3.1.2")

        doc_id = hashlib.md5(file_path.name.encode()).hexdigest()[:16]
        wb = openpyxl.load_workbook(str(file_path), data_only=True)
        sheet_texts: list[str] = []
        total_rows = 0

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            lines = [f"[Sheet: {sheet_name}]"]

            for row in ws.iter_rows(values_only=True):
                # 过滤空行
                values = [str(c) if c is not None else "" for c in row]
                if any(v.strip() for v in values):
                    total_rows += 1
                    lines.append(" | ".join(v for v in values if v))

            if len(lines) > 1:
                sheet_texts.append("\n".join(lines))

        full_text = "\n\n".join(sheet_texts)
        chunks = self.chunk_text(full_text, file_path.name)
        for chunk in chunks:
            chunk.metadata["sheet_count"] = len(wb.sheetnames)
            chunk.metadata["sheets"] = wb.sheetnames

        pipeline_logger.log(
            step="parse",
            doc_id=doc_id,
            input_data={"file": str(file_path)},
            output_data={
                "chunks": len(chunks),
                "sheets": wb.sheetnames,
                "rows": total_rows,
            },
        )

        return ParsedDocument(
            doc_id=doc_id,
            filename=file_path.name,
            file_type="xlsx",
            chunks=chunks,
            metadata={
                "sheets": wb.sheetnames,
                "total_rows": total_rows,
                "source": str(file_path),
            },
        )

    def chunk_text(self, text: str, filename: str) -> list[DocumentChunk]:
        from src.config import settings

        chunks = []
        chunk_size = settings.CHUNK_SIZE
        # Excel 以行为单位，不做 overlap
        lines = [l for l in text.split("\n") if l.strip()]
        current = ""

        for line in lines:
            if len(current) + len(line) < chunk_size:
                current += line + "\n"
            else:
                if current.strip():
                    chunks.append(DocumentChunk(
                        chunk_id="",
                        content=current.strip(),
                        metadata={"source_file": filename, "file_type": "xlsx"},
                    ))
                current = line + "\n"

        if current.strip():
            chunks.append(DocumentChunk(
                chunk_id="",
                content=current.strip(),
                metadata={"source_file": filename, "file_type": "xlsx"},
            ))

        return chunks
