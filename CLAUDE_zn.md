# CLAUDE.md

本文件为 Claude Code (claude.ai/code) 在本仓库中工作时提供指引。

## 项目概述

旅游平台，包含业务数据 API（酒店、机票、火车、景区、订单、退款）和 LLM 驱动的 AI 智能客服。Python 3.12，MySQL，FastAPI。

## 常用命令

```bash
uv sync                                          # 安装依赖
uv run init_db.py                                # 初始化数据库（创建库+表）
uv run -m generate.main --profile full           # 生成全量测试数据
uv run -m generate.main --profile smoke          # 生成小规模测试数据
uv run -m app.main                               # 启动数据 API（端口 8000）
uv run uvicorn ai.api.app:app --port 8001        # 启动 AI 客服服务（端口 8001）
cd frontend && npm install && npm run dev         # 启动前端（端口 5173）
python -m py_compile <文件>                       # 语法检查单个文件
```

Windows 下没有 `make`，直接运行上述命令。Makefile 目标：`init_db`、`gen`、`smoke`、`run`、`ai`、`frontend`、`clean`。

## 架构

两个独立的 FastAPI 服务共享一个 MySQL 数据库：

**数据 API（`app/`）** — 端口 8000，同步 pymysql（`app/database.py`）。提供用户、产品、订单、退款、营销的 CRUD 接口。入口：`app/main.py`。认证：`X-User-Id` 请求头（演示模式）。

**AI 服务（`ai/`）** — 端口 8001，异步 FastAPI。LLM 驱动的智能客服，包含意图识别、槽位填充、知识检索和对话状态管理。入口：`ai/api/app.py`。认证：`X-API-Key` 请求头（通过 `AI_API_KEY` 环境变量配置，为空则禁用）。

### AI 服务处理流程

`用户消息 → 意图识别 → 槽位提取 → 槽位完整性检查 → 知识检索 → 响应生成`

核心模块：
- `ai/engine/dialogue_engine.py` — 编排器，管理对话状态和任务栈
- `ai/intent/recognizer.py` — 基于 LLM 的意图分类（7 种意图：产品查询、订单查询、行程查询、退款申请、投诉、闲聊、取消）
- `ai/slot/extractor.py` + `manager.py` — 槽位填充，支持多轮追问
- `ai/knowledge/handler.py` — 路由到 FAQ（内存字典）或业务数据库查询
- `ai/knowledge/business.py` — 异步数据库查询（酒店、机票、火车、订单）
- `ai/knowledge/refund.py` — 退款申请创建，支持多明细商品匹配
- `ai/knowledge/ticket.py` — 投诉工单创建
- `ai/llm/client.py` — httpx LLM 客户端，带重试机制（DeepSeek-V3.2，OpenAI 兼容 API）

### 数据库访问

`app/database.py` 提供同步和异步两套函数：
- 同步：`fetch_one`、`fetch_all`、`execute`、`executemany` — 供 `app/` 路由和 `ai/db_init.py` 使用
- 异步：`async_fetch_one`、`async_fetch_all`、`async_execute`、`async_executemany` — 通过 `asyncio.to_thread()` 包装同步调用，供 `ai/` 运行时代码使用

AI 表（启动时由 `ai/db_init.py` 自动创建）：`conversations`、`messages`、`dialogue_states`、`tickets`。

### 前端（`frontend/`）

Vue 3 + Vite。单文件应用（`App.vue`），支持 SSE 流式对话、会话管理和意图展示。Vite 将 `/api/*` 代理到端口 8001。

## 环境变量

在项目根目录 `.env` 中配置。主要分组：
- `DB_*` — MySQL 连接配置（两个服务共享）
- `APP_PORT` — 数据 API 端口（默认 8000）
- `AI_PORT` — AI 服务端口（默认 8001）
- `LLM_*` — LLM API 配置
- `CORS_ORIGINS` — AI 服务允许的来源（逗号分隔）
- `AI_API_KEY` — AI 服务 API 密钥（为空则禁用认证）

## 数据模型

业务表定义在 `sql/travel.sql` 中。34+ 张表，涵盖 7 个领域：维度表、用户、酒店、景区、交通（机票/火车/大巴/接送）、营销、交易。种子数据 CSV 文件在 `seeds/` 目录。详细字段定义见 `README.md`。

## 配置文件

- `pyrightconfig.json` — 类型检查包含 `ai`、`app`、`generate`
- `.python-version` — 3.12
- `ai/conf/config.py` — 类型化配置数据类（LLMConfig、DBConfig、AppConfig）
- `app/config.py` — 字典式数据库配置
