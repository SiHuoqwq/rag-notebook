# RAG NoteBook 智能笔记助手

AI 驱动的个人知识管理工具，基于 RAG（检索增强生成）架构，支持多格式文档知识库构建、智能问答、Agent 驱动笔记管理。

## 功能特性

- **文档知识库**: 支持 PDF / DOCX / MD / TXT 多格式文档上传与自动向量化
- **智能问答**: 三层检索链路（HyDE → 混合检索 → Reranker），SSE 流式推送
- **AI Agent**: 基于 LangGraph 的智能体，集成 9 个工具函数（搜索笔记、创建/更新/删除笔记、文档问答等）
- **对话管理**: 自动标题生成、对话历史持久化、模式切换（基础/流式/Agent）
- **笔记管理**: LLM 自动标签分类、语义搜索

## 技术栈

| 层 | 技术 |
|---|------|
| Web 框架 | FastAPI |
| AI 编排 | LangChain + LangGraph |
| Chat 模型 | DeepSeek (deepseek-v4-pro) |
| Embedding | BAAI/bge-small-zh-v1.5（本地运行） |
| 向量数据库 | ChromaDB |
| 关系数据库 | SQLite |
| 关键词检索 | BM25 (rank_bm25 + jieba) |

## 快速开始

### 环境要求
- Python 3.10+
- DeepSeek API Key
- 首次运行需下载 Embedding 模型（约 100MB），国内用户见下方[常见问题](#常见问题)

### 安装运行

```bash
git clone https://github.com/SiHuoqwq/rag-notebook.git
cd rag-notebook

# 创建虚拟环境
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置 API Key
cp .env.example .env
# 编辑 .env，填入你的 DEEPSEEK_API_KEY

# 启动（Windows 用户推荐双击 start.bat）
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开浏览器访问:
- **聊天界面**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs

### Docker 部署

```bash
docker build -t rag-notebook .
docker run -p 8000:8000 -e DEEPSEEK_API_KEY=sk-xxx rag-notebook
```

## 使用指南

### 三种对话模式

| 模式 | 说明 |
|------|------|
| 基础 | 普通问答，返回完整答案 |
| 流式 | SSE 流式输出，逐字显示（推荐） |
| Agent | 智能体模式，可调用工具搜索/管理笔记 |

### Agent 可用工具

搜索笔记、创建笔记、更新笔记、删除笔记、列出笔记、自动标签、上传文档、知识库问答、统计信息

## 项目结构

```
rag-notebook/
├── app/
│   ├── api/              # FastAPI 路由（documents, qa, conversations）
│   ├── services/         # 业务逻辑（parser, chunker, embedder, retriever, agent, tools）
│   ├── models/           # Pydantic 数据模型
│   └── db/               # 数据库（ChromaDB, SQLAlchemy）
├── static/
│   ├── index.html        # 前端页面
│   ├── css/style.css     # 样式（浅色主题）
│   └── js/               # 前端逻辑（chat, conversations, documents）
├── storage/              # 上传文件存储
├── chroma_data/          # 向量数据库持久化
├── start.bat             # Windows 一键启动脚本
└── requirements.txt
```

## 常见问题

### 国内用户 HuggingFace 无法下载模型

项目已内置 hf-mirror.com 镜像配置，会自动使用。若仍有问题，手动设置环境变量:

**Windows (CMD):**
```cmd
set HF_ENDPOINT=https://hf-mirror.com
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**macOS/Linux:**
```bash
HF_ENDPOINT=https://hf-mirror.com uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 端口 8000 被占用

Windows 用户直接双击 `start.bat`，会自动清理旧进程后启动。

或手动:
```bash
# 查找占用进程
netstat -ano | grep ":8000.*LISTENING"
# 杀掉对应 PID
taskkill /PID <PID> /F       # Windows
kill -9 <PID>                 # macOS/Linux
```

### API Key 从哪里获取

在 [platform.deepseek.com](https://platform.deepseek.com) 注册并获取 API Key。
