# Frontend Redesign — 设计规格

## 概述

将 RAG NoteBook 前端从单文件深色主题升级为**现代简约浅色风格**，新增对话历史、Markdown 渲染功能，优化文档展示和整体交互体验。

## 技术决策

- 方案 B：全栈升级 — 前端模块化重构 + 后端新增会话 API
- 前端保持 vanilla JS（无框架依赖），引入 marked.js + highlight.js CDN
- 后端新增 SQLite conversations/messages 表 + REST API

---

## 1. 配色与排版

从深色转为现代简约浅色基调：

| 层级 | 色值 | 用途 |
|------|------|------|
| 页面背景 | `#f8f9fa` | body 底色 |
| 卡片/侧边栏背景 | `#ffffff` | 侧边栏、消息气泡(AI)、卡片 |
| 边框 | `#e5e7eb` | 分隔线、卡片边框、输入框边框 |
| 主文字 | `#1a1a2e` | 正文、标题 |
| 次文字 | `#6b7280` | 时间戳、辅助信息、placeholder |
| 强调色(主) | `#7c3aed` | 按钮、链接、选中态、发送按钮 |
| 强调色(辅) | `#f5f3ff` | hover 背景、用户消息气泡 |
| 代码块背景 | `#1e1e2e` | 深色代码区域 |
| 成功 | `#059669` | 上传成功、在线状态 |
| 错误 | `#ef4444` | 删除按钮 hover、错误提示 |

- 字体：`-apple-system, "Microsoft YaHei", sans-serif`
- 圆角：统一 `8-12px`，按钮/卡片/输入框一致
- 卡片加 `box-shadow: 0 1px 3px rgba(0,0,0,0.08)`
- 不引入图标库，使用 emoji 作为图标

## 2. 整体布局

侧边栏(260px) + 主内容区双栏结构，重新划分功能区域：

```
┌──────────┬──────────────────────────────┐
│ Sidebar  │  Header (对话标题 + 新建按钮)  │
│ 260px    ├──────────────────────────────┤
│          │                             │
│ +新对话  │   Messages                  │
│          │   (Markdown 渲染 + 代码高亮)  │
│ 💬 会话  │                             │
│ (历史)   │                             │
│          ├──────────────────────────────┤
│ 📄 文档  │  Input (textarea + 模式切换)  │
│ (卡片)   │                             │
└──────────┴──────────────────────────────┘
```

- 侧边栏：新对话按钮 → 会话历史列表 → 分隔线 → 文档卡片列表
- Header：当前对话标题(可编辑) + 删除对话按钮
- 输入区：多行 textarea + 模式切换(基础/流式/Agent) + 发送按钮
- Shift+Enter 换行，Enter 发送

## 3. 前端文件结构

从单文件 `static/index.html` 拆分为：

```
static/
├── index.html          # 主页面结构
├── css/
│   └── style.css       # 所有样式
└── js/
    ├── app.js          # 初始化、事件绑定、全局状态
    ├── chat.js         # 消息发送、SSE 处理、Markdown 渲染
    ├── conversations.js # 对话历史 CRUD
    └── documents.js    # 文档上传、列表、删除
```

marked.js + highlight.js 通过 CDN 引入（JS 模块使用 ES modules 或直接使用全局变量）。

## 4. 对话历史

### 数据库

新增两张表：

```sql
CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '新对话',
    mode TEXT NOT NULL DEFAULT 'stream',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL CHECK(role IN ('user','assistant')),
    content TEXT NOT NULL,
    sources TEXT DEFAULT '[]',
    created_at TEXT NOT NULL
);
```

### API 端点

挂载在 `/api/v1/conversations`：

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/` | 对话列表（按 updated_at 倒序） |
| `POST` | `/` | 创建新对话，返回 conversation_id |
| `GET` | `/{id}` | 获取单个对话 + 所有消息 |
| `PUT` | `/{id}` | 更新标题 |
| `DELETE` | `/{id}` | 删除对话及其所有消息 |

### 现有问答端点改动

`POST /api/v1/qa/ask`、`/ask/stream`、`/agent` 的 `AskRequest` 新增可选字段：

```python
conversation_id: Optional[str] = None
```

传入后，问答完成时自动将 user message 和 assistant response 写入该对话。

### 标题自动生成

- 创建对话时默认标题为「新对话」
- 当对话标题仍为默认值「新对话」且收到第一条用户消息后，异步调用 LLM（不阻塞用户）生成 8 字以内标题
- 生成 prompt：`"根据以下问题，生成一个8字以内的简短标题：{question}"`

### 前端交互

- 侧边栏列表：显示标题 + 最后更新时间（"2 小时前"格式） + 选中高亮
- 点击历史对话 → 加载消息记录，切换 `currentConversationId`
- 点击「+ 新对话」→ 创建新对话
- 悬停显示删除按钮，删除前无确认（有 toast 撤销提示）
- Header 标题可点击编辑（inline edit）

## 5. Markdown + 代码高亮

### 依赖

- [marked.js](https://cdn.jsdelivr.net/npm/marked/marked.min.js) — Markdown 解析
- [highlight.js](https://cdn.jsdelivr.net/gh/highlightjs/cdn-release/build/highlight.min.js) — 代码语法高亮
- highlight.js 主题：`github`（适配浅色背景）

### 渲染策略

- AI 消息内容过 `marked.parse()` 渲染
- 用户消息保持纯文本
- 代码块加「复制」按钮（右上角，hover 显示）
- 链接自动 `target="_blank" rel="noopener"`

### 安全

- marked 设置 `sanitize` 或手动对 HTML 实体转义
- 不执行 `<script>` 标签

## 6. 文档展示优化

侧边栏底部文档区改为小卡片：

- 文件类型 emoji（📄/📑/📝/📃 按扩展名区分）
- 文件名（超长截断 + tooltip）
- 上传时间（相对时间格式："刚刚""5分钟前""2小时前""昨天""3天前"等）
- 分块数（需修复现有文档列表 API 返回真实 chunk_count，当前硬编码为 0）
- 上传成功时卡片边框短暂绿色闪烁
- 删除按钮常显但弱化，hover 变红
- 上传进度改为顶部细进度条（`<progress>` 或定制 div）
- Toast 只保留成功/失败通知，2 秒自动消失

## 7. 动效与交互细节

- 消息出现：`fadeIn` 动画（已有，保留）
- 模式切换：按钮组 pill 样式，切换时高亮平滑过渡 `transition: 0.2s`
- 侧边栏会话选中：左侧紫色竖条指示器
- 输入框自动调整高度（最大 4 行，超出滚动）
- 发送按钮在无输入时半透明禁用
- 流式输出时，消息底部显示闪烁光标效果
- 上传进度条：页面顶部 2px 紫色进度条

## 8. 不做的

- 不引入框架（React/Vue）
- 不做用户认证/多用户
- 不做对话搜索
- 不做深色模式切换（保持浅色）
- 不做移动端适配（保持桌面端优先）
