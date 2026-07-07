# RAG NoteBook 智能笔记助手

AI 驱动的个人知识管理工具，基于 RAG（检索增强生成）架构，支持多格式文档知识库构建、智能问答、Agent 驱动笔记管理。

## 功能特性

- **文档知识库**: 支持 PDF / DOCX / MD / TXT 多格式文档上传与自动向量化
- **智能问答**: 三层检索链路（HyDE → 混合检索 → Reranker），首 token 响应 < 500ms
- **AI Agent**: 基于 LangGraph 的智能体，集成 9 个工具函数，异步并发调度
- **流式推送**: SSE 实时推送检索过程与答案生成
- **笔记管理**: LLM 自动标签分类、语义搜索、向量双写

## 技术栈

| 层 | 技术 |
|---|------|
| Web 框架 | FastAPI |
| AI 编排 | LangChain + LangGraph |
| 大模型 | DeepSeek (Chat + Embedding) |
| 向量数据库 | ChromaDB |
| 关系数据库 | SQLite / MySQL |
| 关键词检索 | BM25 (rank_bm25 + jieba) |

## 快速开始

### 环境要求
- Python 3.11+
- DeepSeek API Key

### 安装运行

```bash
git clone https://github.com/YOUR_USERNAME/rag-notebook.git
cd rag-notebook
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env，填入你的 DEEPSEEK_API_KEY
uvicorn app.main:app --reload
```

打开 http://localhost:8000/docs 使用 Swagger UI 测试 API。

### Docker 部署

```bash
docker build -t rag-notebook .
docker run -p 8000:8000 -e DEEPSEEK_API_KEY=sk-xxx rag-notebook
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/documents/upload` | 上传文档 |
| GET | `/api/v1/documents` | 文档列表 |
| DELETE | `/api/v1/documents/{id}` | 删除文档 |
| POST | `/api/v1/qa/ask` | 基础问答 |
| POST | `/api/v1/qa/ask/stream` | SSE 流式问答 |
| POST | `/api/v1/qa/agent` | Agent 智能对话 |
| POST | `/api/v1/qa/agent/stream` | Agent 流式对话 |

## 项目结构

```
app/
├── api/          # FastAPI 路由
├── services/     # 业务逻辑（parser, chunker, embedder, retriever, agent, tools）
├── models/       # Pydantic 数据模型
└── db/           # 数据库（ChromaDB, SQLAlchemy）
```

## 架构亮点

1. **三层检索链路**: HyDE 假设文档嵌入 → BM25+向量混合检索 → Reranker 精排
2. **向量双写**: 笔记元数据存 SQLite，向量存 ChromaDB，保证一致性
3. **Agent 异步并发**: 无依赖工具 asyncio.gather 并行执行
