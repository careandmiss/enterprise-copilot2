# 企业资料处理 Copilot — 设计规格文档
**版本**: v1.0.0 | **日期**: 2026-05-20

---

## 1. 项目概述

**项目名称**: Enterprise Document Copilot (EDC)
**项目类型**: 本地 RAG 智能助手（MVP）
**核心价值**: 在企业内网环境中，对混合格式文档（PDF/Word/Excel/TXT）实现智能读取、问答引用、结构化摘要

### 目标用户
- 企业内部员工（处理合同、报告、报表等）
- 技术团队（快速检索技术文档）
- 管理者（汇总多份文档生成摘要）

---

## 2. 技术架构

```
┌──────────────────────────────────────────────────────────────┐
│                         入口层                                │
│   Streamlit Web UI  │  FastAPI HTTP  │  Typer CLI           │
└────────────────────────┬────────────────────────────────────┘
                         │  unified API call
┌────────────────────────▼────────────────────────────────────┐
│                    RAG Pipeline Core                          │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────┐   │
│  │ DocProcessor │→│ VectorStore   │→│  LLM Engine       │   │
│  │ (多格式解析)  │  │ (ChromaDB)   │  │  (Ollama)         │   │
│  └──────────────┘  └──────────────┘  └───────────────────┘   │
│         ↓                 ↓                  ↓               │
│   [logs/parsing]    [logs/retrieval]   [logs/generation]    │
└──────────────────────────────────────────────────────────────┘
                         ↓
              ┌──────────────────────┐
              │   日志持久化层         │
              │  logs/YYYY-MM-DD.jsonl│
              └──────────────────────┘
```

---

## 3. 功能模块规格

### 3.1 文档解析器 (DocumentProcessor)
- **支持格式**: PDF, DOCX, XLSX, TXT, MD, CSV
- **处理逻辑**: 
  - PDF: 提取文本，处理多级标题
  - DOCX: 段落 + 表格结构化提取
  - XLSX: Sheet 遍历，表格还原为文本
  - TXT/MD/CSV: 直接读取
- **分块策略**: 按段落分块，chunk_size=500 tokens，overlap=50 tokens
- **元数据保留**: source_file, file_type, chunk_index, page_number

### 3.2 向量存储 (VectorStore)
- **引擎**: ChromaDB（本地持久化）
- **集合管理**: 每个文档独立 collection，支持按文件名删除
- **嵌入模型**: sentence-transformers/all-MiniLM-L6-v2
- **相似度**: 余弦相似度，top_k=5

### 3.3 LLM 引擎 (LLMEngine)
- **默认模型**: llama3.2:3b（2GB VRAM，适合 8GB 显卡）
- **备选模型**: mistral:7b-q4（4.5GB VRAM）
- **调用方式**: Ollama REST API (http://localhost:11434/api/generate)
- **超时**: 120 秒
- **系统提示词**: 内置 RAG 专用提示模板，含引用要求

### 3.4 RAG Pipeline
1. **文档加载** → 解析 → 分块
2. **向量化** → 存入 ChromaDB
3. **用户查询** → 检索相关块 → 构建上下文 → LLM 生成
4. **输出** → 回答文本 + 引用来源列表

### 3.5 问答引用
- 格式: 回答文本中嵌入 `[source: filename, chunk N]` 标记
- 额外返回: 相关度分数、原文摘录

### 3.6 结构化摘要
- 按维度提取: 公司/组织、产品/服务、财务数据、关键事件、时间线
- 使用专用提示词引导 LLM 输出 JSON 格式结构

---

## 4. 调用入口规格

### 4.1 Web UI (Streamlit)
- 侧边栏: 上传文档（批量 ZIP 支持）、查看已加载文档列表、删除文档
- 主区域: 问答输入框、对话历史、结构化摘要按钮
- 底部: 日志查看器（实时 tail logs/）

### 4.2 CLI (Typer)
```bash
# 上传文档
python main.py ingest ./data/sample.pdf

# 问答
python main.py ask "这份合同的主要条款是什么？"

# 结构化摘要
python main.py summarize

# 列出已加载文档
python main.py list-docs

# 删除文档
python main.py delete sample.pdf
```

### 4.3 API (FastAPI)
```bash
# 健康检查
GET /health

# 上传文档
POST /ingest
  Body: multipart/form-data (file)
  Response: { "chunks": 12, "doc_id": "uuid" }

# 问答
POST /ask
  Body: { "question": "...", "top_k": 5 }
  Response: { "answer": "...", "sources": [...] }

# 结构化摘要
POST /summarize
  Body: { "doc_id": "uuid" }
  Response: { "summary": { "company": "...", "products": [...] } }

# 文档列表
GET /documents

# 删除文档
DELETE /documents/{doc_id}

# 获取日志
GET /logs
```

---

## 5. 日志规范

- **格式**: JSONL，每行一条记录
- **字段**: `timestamp, level, step, doc_id, input, output, duration_ms`
- **步骤标识**:
  - `parse` — 文档解析
  - `chunk` — 分块
  - `embed` — 向量化
  - `retrieve` — 检索
  - `generate` — LLM 生成
- **文件路径**: `logs/YYYY-MM-DD.jsonl`
- **保留策略**: 保留最近 30 天日志

---

## 6. 硬件与依赖

### 硬件要求
- **GPU**: NVIDIA RTX 5060（8GB VRAM）
- **内存**: 8GB RAM
- **存储**: 10GB+ 可用空间

### 推荐模型（按 VRAM 选择）
| 模型 | 参数量 | 量化 | VRAM 需求 | 适用场景 |
|------|--------|------|-----------|---------|
| llama3.2:3b | 3B | Q4 | ~2GB | 快速问答（推荐） |
| mistral:7b | 7B | Q4 | ~4.5GB | 复杂推理 |
| llama3.2:8b | 8B | Q4 | ~5GB | 高质量生成 |

### Python 环境
- Python 3.10+
- CUDA 12.1+（PyTorch with CUDA）

---

## 7. 项目目录结构

```
enterprise-copilot/
├── SPEC.md                    # 本规格文档
├── README.md                  # 启动说明
├── requirements.txt           # Python 依赖
├── main.py                    # 统一启动入口
├── src/
│   ├── __init__.py
│   ├── config.py              # 全局配置
│   ├── document_processor/
│   │   ├── __init__.py
│   │   ├── base.py            # 基础解析接口
│   │   ├── pdf_parser.py      # PDF 解析
│   │   ├── docx_parser.py     # Word 解析
│   │   ├── xlsx_parser.py     # Excel 解析
│   │   └── txt_parser.py      # 文本解析
│   ├── vector_store.py        # ChromaDB 封装
│   ├── llm_engine.py          # Ollama 调用
│   ├── rag_pipeline.py        # RAG 核心流程
│   ├── structured_summary.py  # 结构化摘要
│   ├── logger.py              # 日志工具
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py          # FastAPI 路由
│   ├── cli/
│   │   ├── __init__.py
│   │   └── commands.py        # Typer CLI 命令
│   └── web/
│       ├── __init__.py
│       └── app.py             # Streamlit 页面
├── data/                      # 样例文档
│   ├── sample_contract.pdf
│   ├── company_report.docx
│   └── financial_data.xlsx
├── logs/                      # 运行时日志
└── tests/
    ├── __init__.py
    ├── test_document_processor.py
    ├── test_rag_pipeline.py
    └── test_api.py
```

---

## 8. 验收标准

- [ ] 能解析 PDF/DOCX/XLSX/TXT 四种格式
- [ ] 向量检索返回相关块，含来源标注
- [ ] LLM 生成的回答引用了相关原文
- [ ] 结构化摘要输出 JSON 格式
- [ ] Web/CLI/API 三入口均可正常工作
- [ ] 日志文件记录了每个步骤的输入输出
- [ ] 8GB VRAM + 5060 显卡可流畅运行 llama3.2:3b
