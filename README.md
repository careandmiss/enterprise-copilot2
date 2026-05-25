# Enterprise Document Copilot

> 企业资料智能处理 Copilot — 基于本地 Ollama 的 RAG 助手

**适用硬件**: RTX 5060 8GB / RTX 4060 8GB / RTX 3090 等 8GB+ 显卡

---

## 功能特性

| 功能 | 说明 |
|------|------|
| 📄 多格式文档解析 | PDF / Word / Excel / TXT / Markdown / CSV |
| 🔍 RAG 智能问答 | 基于向量检索 + LLM 生成，支持引用溯源 |
| 📋 结构化摘要 | 按公司、产品、财务、时间线等维度提取信息 |
| 🖥️ 三种调用入口 | Web UI (Streamlit) / HTTP API (FastAPI) / CLI |
| 📝 完整日志记录 | JSONL 格式，保留每步中间过程，支持回溯 |

---

## 硬件要求

```
GPU:     NVIDIA RTX 5060 / 4060 / 3090 等（8GB+ VRAM）
内存:    8GB+
系统:    Linux / Windows / macOS
CUDA:    12.1+
Python:  3.10+
```

### 推荐模型（8GB 显卡）

| 模型 | 量化 | VRAM | 说明 |
|------|------|------|------|
| `llama3.2:3b` | Q4 | ~2GB | 默认，速度快，**推荐** |
| `mistral:7b` | Q4 | ~4.5GB | 质量更高，稍慢 |
| `llama3.2:8b` | Q4 | ~5GB | 平衡之选 |

---

## 最小可运行方式（5 分钟验证）

### 前置依赖

```bash
# 1. 安装 Ollama（Linux/macOS）
curl -fsSL https://ollama.com/install.sh | sh

# Windows: 从 https://ollama.com/download 下载安装

# 2. 拉取模型（约 2GB，首次需下载）
ollama pull llama3.2:3b

# 3. 启动 Ollama 服务（保持终端运行）
ollama serve
```

### 项目启动

```bash
# 1. 克隆/解压项目后进入目录
cd enterprise-copilot

# 2. 安装 Python 依赖（使用国内镜像加速）
pip install -r requirements.txt --break-system-packages -i https://pypi.tuna.tsinghua.edu.cn/simple

# 3. 快速验证（CLI 模式，无需浏览器）
python main.py --cli

# 在 CLI 中输入:
>>> ingest ./data/员工手册.md
>>> ask "员工有多少天带薪年假？"
>>> quit
```

**预期输出示例：**
```
==================================================
  Enterprise Document Copilot - CLI 模式
==================================================

✅ Ollama 已连接，模型: llama3.2:3b
   可用模型: ['llama3.2:3b']

📌 命令提示：
   ingest <文件路径>  - 索引文档
   ask <问题>        - 问答
   summarize         - 结构化摘要
   list              - 列出已加载文档
   logs              - 查看日志
   stats             - 系统统计
   quit / exit       - 退出

>>> ingest ./data/员工手册.md
✅ 已索引: 员工手册.md，5 块，1200ms

>>> ask "员工有多少天带薪年假？"
根据员工手册规定，员工享有 10 天带薪年假。

📚 来源 (1 条):
  [1] 员工手册.md (相关度: 0.125)

⏱ 3200ms
```

---

## 环境/依赖详细说明

### 系统环境

| 组件 | 版本要求 | 验证命令 |
|------|----------|----------|
| Python | 3.10+ | `python --version` |
| CUDA | 12.1+ | `nvidia-smi` |
| Ollama | 最新版 | `ollama --version` |

### Python 依赖清单

```
# 核心依赖（requirements.txt）
chromadb>=0.5.0          # 向量数据库
sentence-transformers>=2.5.0  # 嵌入模型
httpx>=0.27.0            # HTTP 客户端（连接 Ollama）
pydantic>=2.0.0          # 数据验证
pydantic-settings>=2.0.0 # 配置管理

# 文档解析
pypdf>=4.0.0             # PDF 解析
python-docx>=1.1.0       # Word 解析
openpyxl>=3.1.0          # Excel 解析

# 服务入口
streamlit>=1.32.0        # Web UI
fastapi>=0.110.0         # API 框架
uvicorn>=0.27.0          # ASGI 服务器
python-multipart>=0.0.9  # 文件上传

# 工具
numpy>=1.24.0
tqdm>=4.66.0
```

### 网络依赖说明

| 依赖项 | 用途 | 离线可用性 | 超时处理 |
|--------|------|------------|----------|
| Ollama API | LLM 推理 | ✅ 本地服务 | 120s 超时 |
| embedding模型下载 | 首次初始化向量模型 | ⚠️ 首次需联网 | 300s 超时 |
| sentence-transformers | 文本向量化 | ⚠️ 首次需下载 | 自动重试3次 |

**离线运行准备：**
```bash
# 首次联网运行后，以下目录已缓存，可离线使用：
~/.cache/chroma/              # ChromaDB 本地数据
~/.cache/torch/sentence_transformers/  # 嵌入模型
./chroma_db/                  # 项目向量库
./logs/                       # 本地日志
```

---

## 三种启动方式（任选其一）

```bash
# 方式 A：Web UI（推荐首次使用）
python main.py
# 访问 http://localhost:8501

# 方式 B：HTTP API 服务
python main.py --api
# 访问 http://localhost:8000/docs 查看 API 文档

# 方式 C：交互式 CLI
python main.py --cli
```

---

## 运行日志示例

### CLI 启动日志

```bash
$ python main.py --cli

==================================================
  Enterprise Document Copilot - CLI 模式
==================================================

✅ Ollama 已连接，模型: llama3.2:3b
   可用模型: ['llama3.2:3b']

📌 命令提示：
   ingest <文件路径>  - 索引文档
   ask <问题>        - 问答
   summarize         - 结构化摘要
   list              - 列出已加载文档
   logs              - 查看日志
   stats             - 系统统计
   quit / exit       - 退出

>>> ingest ./data/员工手册.md
✅ 已索引: 员工手册.md，5 块，1200ms

>>> ask "员工有多少天带薪年假？"
根据员工手册第三章规定，正式员工每年享有 10 天带薪年假，入职满一年后可用。

📚 来源 (1 条):
  [1] 员工手册.md (相关度: 0.125)

⏱ 3200ms

>>> stats
📊 文档: 1 个，共 5 块
   模型: llama3.2:3b

>>> quit
👋 再见！
```

### JSONL 日志格式

运行时日志保存在 `logs/YYYY-MM-DD.jsonl`，每行一条 JSON 记录：

```json
{"timestamp": "2026-05-20T10:30:15.123", "step": "rag_ask", "doc_id": "abc12345", "input": {"question": "年假有多少天？", "chunks_retrieved": 3}, "output": {"answer_len": 256, "duration_ms": 3200}, "duration_ms": 3200}
{"timestamp": "2026-05-20T10:32:01.456", "step": "generate", "doc_id": null, "input": {"model": "llama3.2:3b", "prompt_len": 512}, "output": {"answer_len": 128, "duration_ms": 2800}, "duration_ms": 2800}
```

步骤类型（step）：
- `parse` — 文档解析
- `embed` — 向量化存储
- `retrieve` — 语义检索
- `generate` — LLM 生成
- `rag_ask` — 完整问答流程
- `summarize` — 结构化摘要

---

## 真实排错记录

### 问题：sentence-transformers 模型下载超时

**现象：**
```bash
$ python main.py --cli
Traceback (most recent call last):
  File "/usr/lib/python3.10/site-packages/urllib3/connection.py", line 174, in _new_conn
    conn = connection.create_connection(
  File "/usr/lib/python3.10/site-packages/urllib3/util/connection.py", line 95, in _new_conn
    raise err
  File "/usr/lib/python3.10/site-packages/urllib3/util/connection.py", line 85, in _new_conn
    sock.connect(sa)
TimeoutError: [Errno 110] Connection timed out

During handling of the above exception, another exception occurred:
...
requests.exceptions.ConnectionError: HTTPSConnectionPool(host='huggingface.co', port=443)
```

**根因分析：**
首次运行时需要从 HuggingFace 下载 `sentence-transformers/all-MiniLM-L6-v2` 模型（约 90MB），国内网络连接超时。

**解决方案：**

```bash
# 方法 1：设置镜像源（推荐）
export HF_ENDPOINT=https://hf-mirror.com
python main.py --cli

# 方法 2：手动下载并放置
# 1. 从镜像站下载模型文件
wget -r -np -nH --cut-dirs=3 https://hf-mirror.com/sentence-transformers/all-MiniLM-L6-v2/tree/main/
# 2. 放置到本地缓存目录
mkdir -p ~/.cache/torch/sentence_transformers/
mv all-MiniLM-L6-v2 ~/.cache/torch/sentence_transformers/

# 方法 3：使用离线模式（模型已下载后）
# 确认缓存目录存在：
ls ~/.cache/torch/sentence_transformers/sentence-transformers_all-MiniLM-L6-v2/
```

**验证修复：**
```bash
$ export HF_ENDPOINT=https://hf-mirror.com
$ python main.py --cli

==================================================
  Enterprise Document Copilot - CLI 模式
==================================================

✅ Ollama 已连接，模型: llama3.2:3b
   可用模型: ['llama3.2:3b']

>>> ingest ./data/员工手册.md
✅ 已索引: 员工手册.md，5 块，1200ms
```

**预防措施：**
- 在 README 中增加国内镜像说明
- 首次运行前设置 `HF_ENDPOINT` 环境变量
- 考虑将模型打包到项目中（离线部署场景）

---

## 使用示例

### Web UI 使用

1. 打开 http://localhost:8501
2. 侧边栏上传文档（支持批量）
3. 切换到「智能问答」输入问题
4. 查看回答和引用来源

### CLI 使用

```bash
# 检查 Ollama 连接
python main.py check

# 索引文档
python main.py --cli
>>> ingest ./data/员工手册.md

# 问答
>>> ask "员工有多少天带薪年假？"

# 批量问答
>>> ask "Q1营收同比增长了多少？"

# 结构化摘要
>>> summarize

# 列出已加载文档
>>> list

# 查看日志
>>> logs
```

### API 调用

```bash
# 健康检查
curl http://localhost:8000/health

# 上传文档
curl -X POST http://localhost:8000/ingest \
  -F "file=@./data/员工手册.md"

# 问答
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "员工有多少天带薪年假？", "top_k": 3}'

# 结构化摘要
curl -X POST http://localhost:8000/summarize \
  -H "Content-Type: application/json" \
  -d '{"filename": "员工手册.md"}'

# 查看日志
curl http://localhost:8000/logs?limit=10
```

---

## 项目结构

```
enterprise-copilot/
├── main.py                     # 统一启动入口
├── requirements.txt             # Python 依赖
├── SPEC.md                      # 设计规格文档
│
├── src/
│   ├── config.py               # 全局配置（Ollama URL、模型、路径）
│   ├── logger.py                # JSONL 结构化日志
│   ├── document_processor/       # 文档解析模块
│   │   ├── pdf_parser.py        # PDF 解析
│   │   ├── docx_parser.py       # Word 解析
│   │   ├── xlsx_parser.py       # Excel 解析
│   │   └── txt_parser.py        # 文本解析（TXT/MD/CSV）
│   ├── vector_store.py           # ChromaDB 向量存储
│   ├── llm_engine.py            # Ollama LLM 调用封装
│   ├── rag_pipeline.py          # RAG 核心流程
│   ├── api/routes.py            # FastAPI 路由
│   ├── cli/commands.py          # Typer CLI 命令
│   └── web/app.py               # Streamlit Web 界面
│
├── data/                        # 样例文档
│   ├── 员工手册.md
│   ├── 技术方案.md
│   └── 季度报告.md
│
├── logs/                        # 运行时日志（JSONL）
│   └── 2026-05-20.jsonl
│
├── chroma_db/                   # ChromaDB 持久化目录
└── tests/
    └── test_rag_pipeline.py     # 测试用例
```

---

## 配置文件

编辑 `src/config.py` 或创建 `.env` 文件覆盖默认配置：

```env
# LLM 配置
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b

# 向量存储
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
TOP_K=5

# API 服务
API_HOST=0.0.0.0
API_PORT=8000
STREAMLIT_PORT=8501

# 国内镜像（解决下载超时）
HF_ENDPOINT=https://hf-mirror.com
```

---

## 测试运行

```bash
cd enterprise-copilot
python tests/test_rag_pipeline.py
```

预期输出：
```
=== 测试文档解析 ===
✅ 员工手册.md
   类型: md
   块数: 5

=== 测试向量存储 ===
✅ 添加成功: 5 块, 850ms

=== 测试 RAG Pipeline ===
✅ 索引 员工手册.md: 5 块, 1200ms
...
🎉 所有测试通过！
```

---

## 常见问题

### Q: 提示 "无法连接 Ollama"
```bash
# 确认 Ollama 服务已启动
ollama serve

# 拉取模型
ollama pull llama3.2:3b

# 验证模型可用
ollama list
```

### Q: 显存不足 (CUDA OOM)
修改 `src/config.py`，使用更小的模型：
```python
OLLAMA_MODEL = "llama3.2:3b"   # ~2GB VRAM（推荐）
# OLLAMA_MODEL = "llama3.2:1b"  # ~1GB VRAM（最小）
```

### Q: 文档上传后检索不到相关内容
- 检查向量库中是否有文档：`python main.py --cli` → `list`
- 确认问题与文档内容相关（当前不支持网络检索）

### Q: 生成速度慢
- 使用更小的模型：`llama3.2:3b` 比 `mistral:7b` 快 2-3 倍
- 减少 `top_k` 参数（默认 5）

### Q: 依赖安装超时
```bash
# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 或分步安装
pip install chromadb sentence-transformers -i https://pypi.tuna.tsinghua.edu.cn/simple
pip install streamlit fastapi uvicorn -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 许可证

MIT License — 可自由使用、修改和商业化
