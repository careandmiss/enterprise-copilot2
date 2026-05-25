"""
文档处理器基类与工厂
====================
"""
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class DocumentChunk:
    """文档块数据结构"""
    chunk_id: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None

    def __post_init__(self):
        if not self.chunk_id:
            self.chunk_id = hashlib.md5(self.content.encode()).hexdigest()[:12]


@dataclass
class ParsedDocument:
    """解析后的完整文档"""
    doc_id: str
    filename: str
    file_type: str
    chunks: list[DocumentChunk] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.doc_id:
            self.doc_id = hashlib.md5(
                f"{self.filename}_{self.file_type}".encode()
            ).hexdigest()[:16]


class BaseParser(ABC):
    """文档解析器基类"""

    SUPPORTED_EXTENSIONS: list[str] = []

    @classmethod
    def can_parse(cls, file_path: Path) -> bool:
        return file_path.suffix.lower() in cls.SUPPORTED_EXTENSIONS

    @abstractmethod
    def parse(self, file_path: Path) -> ParsedDocument:
        """解析文档，返回完整结构"""
        pass

    @abstractmethod
    def chunk_text(self, text: str, filename: str) -> list[DocumentChunk]:
        """将文本分块"""
        pass


class DocumentFactory:
    """文档解析工厂 - 自动选择合适的解析器"""

    _parsers: list[BaseParser] = []

    @classmethod
    def register(cls, parser: BaseParser):
        cls._parsers.append(parser)

    @classmethod
    def get_parser(cls, file_path: Path) -> BaseParser | None:
        for parser in cls._parsers:
            if parser.can_parse(file_path):
                return parser
        return None

    @classmethod
    def parse(cls, file_path: Path) -> ParsedDocument | None:
        parser = cls.get_parser(file_path)
        if not parser:
            return None
        return parser.parse(file_path)
