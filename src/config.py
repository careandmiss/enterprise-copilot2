"""
Enterprise Document Copilot - 全局配置
======================================
所有配置项集中管理，支持环境变量覆盖
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings

# ========== 路径配置 ==========
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
VECTOR_STORE_DIR = BASE_DIR / "chroma_db"

DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
VECTOR_STORE_DIR.mkdir(exist_ok=True)


class Settings(BaseSettings):
    """应用配置"""

    # --- 路径配置 ---
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    LOGS_DIR: Path = BASE_DIR / "logs"
    VECTOR_STORE_DIR: Path = BASE_DIR / "chroma_db"

    # --- Ollama LLM 配置 ---
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2:3b"       # 8GB 显卡推荐：~2GB VRAM
    # 备选模型（需要更多 VRAM）：
    # OLLAMA_MODEL: str = "mistral:7b-q4"    # ~4.5GB VRAM
    # OLLAMA_MODEL: str = "llama3.2:8b-q4"  # ~5GB VRAM
    OLLAMA_TIMEOUT: int = 120                # 生成超时（秒）

    # --- 向量存储配置 ---
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    VECTOR_STORE_PATH: Path = VECTOR_STORE_DIR
    TOP_K: int = 5                           # 检索返回的相关块数量

    # --- 文档分块配置 ---
    CHUNK_SIZE: int = 500                    # 每块 token 数（近似）
    CHUNK_OVERLAP: int = 50                  # 块间重叠 token 数

    # --- 日志配置 ---
    LOG_RETENTION_DAYS: int = 30             # 日志保留天数
    LOG_LEVEL: str = "INFO"

    # --- API 配置 ---
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # --- Streamlit 配置 ---
    STREAMLIT_PORT: int = 8501

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # 确保目录存在
        self.DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self.VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)


settings = Settings()

# ========== 系统提示词模板 ==========
SYSTEM_PROMPT = """你是一个专业的企业文档分析助手。请根据提供的文档内容，准确回答用户的问题。

**回答规范：**
1. 仅基于提供的文档内容回答，不要编造信息
2. 在回答中引用相关原文，使用格式：[来源: {filename}, 段落 {chunk_id}]
3. 如果文档中没有相关信息，明确告知用户
4. 回答要简洁、清晰、有条理

**输出格式：**
- 直接回答问题
- 在末尾列出参考来源
"""

SYSTEM_PROMPT_SUMMARY = """你是一个专业的企业文档摘要助手。请从文档中提取结构化信息。

**提取维度（请全部覆盖）：**
1. 公司/组织信息
2. 产品/服务
3. 关键数据（财务、指标等）
4. 重要事件/里程碑
5. 时间线（按时间顺序列出关键节点）
6. 主要结论/要点

**输出格式：**
- 严格返回 JSON 格式
- 不要包含任何非 JSON 内容
- 字段为空时使用空列表 [] 或 null
"""


def get_system_prompt(mode: str = "qa") -> str:
    """获取指定模式的系统提示词"""
    if mode == "summary":
        return SYSTEM_PROMPT_SUMMARY
    return SYSTEM_PROMPT
