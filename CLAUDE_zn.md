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
uv run pytest tests/ -v                          # 运行所有测试
uv run pytest tests/ai/ -v                       # 仅运行 AI 测试
```

Windows 下没有 `make`，直接运行上述命令。

## 架构

两个独立的 FastAPI 服务共享一个 MySQL 数据库：

**数据 API（`app/`）** — 端口 8000，同步 pymysql（`app/database.py`）。提供用户、产品、订单、退款、营销的 CRUD 接口。入口：`app/main.py`。认证：JWT Bearer token（通过 `app/auth.py` 实现手机号 + 密码登录，HS256 签名）。DB 配置统一从 `ai/conf/config.py` 导入。

**AI 服务（`ai/`）** — 端口 8001，异步 FastAPI。LLM 驱动的智能客服，基于流引擎（flow engine）的对话管理。入口：`ai/api/app.py`。认证：JWT Bearer token（通过 `ai/api/app.py` 中的 `AuthMiddleware` 验证，非用户端点回退到 `X-API-Key` 请求头）。

### AI 服务处理流程

`用户消息 → TurnPlanner (LLM) → TurnPlanParser → TurnPlanValidator → task/knowledge/chitchat 分发 → 响应`

**Turn Planning（回合规划）** — 每轮决定走哪个轨道：
- `ai/planning/planner.py` — 基于 LLM 的回合规划器，使用 `ai/prompts/planning/turn_plan_v1.jinja2` 模板
- `ai/planning/parser.py` — 去除 LLM 输出的 ```json 标记，解析为 TurnPlan JSON
- `ai/planning/validator.py` — 验证回合规划结构（只能一个轨道非空，校验命令/intent 合法性）
- `ai/planning/clarify.py` — 意图不明确时改写澄清消息

**Task Track（任务轨道）** — 基于 DAG 的流引擎，处理多步业务操作：
- `ai/task/handler.py` — 任务编排：命令 → 流执行器 → 动作
- `ai/task/flow/executor.py` — 基于 DAG 的流状态机（步骤推进、条件求值）
- `ai/task/flow/loader.py` — YAML 流配置加载器（`ai/flow_config/*.yml`）
- `ai/task/commands/processor.py` — 执行 start/cancel/resume/set_slots 等命令
- `ai/task/commands/models.py` — 类型化命令数据类（`StartFlowCommand`、`SetSlotsCommand` 等）
- `ai/task/actions/` — 内置（listen、response）和自定义（lookup_order、create_refund 等）动作
- `ai/task/actions/custom/registry.py` — 通过 `pkgutil.iter_modules` 自动发现 Action 子类

**Knowledge Track（知识轨道）** — 查询业务数据或 FAQ 答案：
- `ai/knowledge/intents.py` — 声明 `KnowledgeIntent` 条目，关联 provider ID 列表
- `ai/knowledge/planner.py` — `KnowledgePlanner` 将 intent + 聚焦对象映射到 provider 列表
- `ai/knowledge/provider.py` — 9 个 Provider：OrderDB、HotelDB、ScenicDB、FlightDB、TrainDB、BusDB、TransferDB、UserScheduleDB、FAQ
- `ai/knowledge/context_builder.py` — 构建 `KnowledgeContext`（用户消息、intent、聚焦对象、user_id）
- `ai/knowledge/responder.py` — `KnowledgeResponder` (LLM) 将 Provider 结果合成自然语言回复
- `ai/knowledge/handler.py` — 编排：上下文 → 规划器 → Provider → 回复器
- `ai/knowledge/faq.py` — FAQ 检索：关键词匹配 + LLM 模糊匹配（基于数据库）

**Chitchat Track（闲聊轨道）** — 闲聊兜底：
- `ai/chitchat/handler.py` + `responder.py` — "小游"人设的闲聊回复

**LLM 层：**
- `ai/llm/client.py` — 基于 httpx 的 LLM 客户端，带重试机制，支持流式 + JSON 模式
- `ai/infrastructure/llm.py` — 兼容 LangChain BaseChatModel 的包装器

### 领域层

- `ai/domain/state.py` — `DialogueState` 门面，组合 SessionManager、TaskManager、TurnManager
- `ai/domain/state_primitives.py` — `Turn`、`Session`、`FocusedObject` 数据类
- `ai/domain/session_manager.py` — 会话生命周期（创建、关闭、确保活跃）
- `ai/domain/task_manager.py` — 任务生命周期 + 槽位管理 + 系统流
- `ai/domain/turn_manager.py` — 回合开始/提交
- `ai/domain/contexts.py` — `TaskContext`、`SystemContext` 及 7 种系统上下文子类型
- `ai/domain/message.py` — `Message`、`BotMessage`、`ProcessResult` 数据结构

### 服务层

- `ai/service/session_service.py` — 会话/消息的 CRUD（供聊天路由使用）
- `ai/service/dialogue_service.py` — 加载状态 → 处理 → 保存模式
- `ai/repository/dialogue_repository.py` — 状态持久化（保存失败不抛出异常）
- `ai/repository/faq_repository.py` — 基于数据库的 FAQ 条目存储

### 基础设施

- `ai/infrastructure/database.py` — 异步 SQLAlchemy 引擎 + 会话工厂
- `ai/infrastructure/logger.py` — 基于 loguru 的结构化日志
- `ai/infrastructure/trace.py` — 基于 contextvars 的追踪上下文 + `@traced` 装饰器
- `ai/infrastructure/timeout.py` — `with_timeout()` 协程包装器
- `ai/conf/config.py` — 类型化配置数据类（LLMConfig、DBConfig、AppConfig）

### 数据库访问

`app/database.py` 提供同步和异步两套函数：
- 同步：`fetch_one`、`fetch_all`、`execute`、`executemany` — 供 `app/` 路由和 `ai/db_init.py` 使用
- 异步：`async_fetch_one`、`async_fetch_all`、`async_execute`、`async_executemany` — 通过 `asyncio.to_thread()` 包装同步调用，供 `ai/` 运行时代码使用

AI 表（启动时由 `ai/db_init.py` 自动创建）：`conversations`、`messages`、`dialogue_states`、`dialogue_states_v2`、`tickets`、`faq_entries`。

### 流配置

- `ai/flow_config/user_flows.yml` — 10 个用户流：onboarding、order_query、trip_query、hotel_query、scenic_query、flight_query、refund_apply、complaint_ticket、product_query、human_handoff
- `ai/flow_config/system_flows.yml` — 7 个系统流：task_started、task_resumed、completed、cannot_handle、collect_information、task_interrupted、task_canceled

流文件格式：YAML，`flows: {flow_id: {description, steps: [{id, type, ...}]}}`。步骤类型：`action`、`listen`、`condition`、`response`、`system`。参见已有流作为参考。

### 数据生成器（`generate/`）

6 层管道用于生成测试数据：
- `generate/layers/layer1.py` — 维度与基础主数据（批次编码、退款状态、种子 CSV 导入）
- `generate/layers/layer2.py` — 商品主数据（酒店、景区、机票、火车、大巴、接送）
- `generate/layers/layer3.py` — 价格库存与班期（821 天每日数据）
- `generate/layers/layer4.py` — 用户与会员（用户档案、出行人、会员账户，bcrypt 生成 password_hash，默认密码 "123456"）
- `generate/layers/layer5.py` — 营销（活动 + 优惠券）
- `generate/layers/layer6.py` — 交易与资金（订单、订单明细、退款、支付）
- `generate/layers/seed_importer.py` — 从 `seeds/` 加载 CSV 种子数据
- `generate/layers/validations.py` — 生成后的数据质量检查
- `generate.main` — CLI 入口，支持 `--profile`（full/smoke）和 `--since` 参数

### 前端（`frontend/`）

Vue 3 + Vite。基于组件的应用，DESIGN.md 设计系统：
- `App.vue` — 编排器（~130 行），组合 ChatSidebar + ChatView，条件渲染登录/工作区
- `components/LoginPage.vue` — 手机号 + 密码 登录/注册表单（JWT 认证）
- `components/UserProfile.vue` — 用户信息栏（昵称、脱敏手机号、退出登录）
- `components/ChatSidebar.vue` — 会话列表、UserProfile、CRUD
- `components/ChatView.vue` — 头部 + 消息列表 + 错误横幅 + 输入框
- `components/MessageList.vue` — 消息 + 欢迎/空状态 + 快捷操作
- `components/MessageInput.vue` — 文本输入 + 发送按钮
- `components/ErrorBanner.vue` — 错误显示
- `composables/useAuth.js` — JWT token 管理（登录、注册、退出、恢复会话、localStorage 持久化）
- `composables/useChat.js` — SSE 流式通信、消息状态、Authorization 请求头
- `composables/useSessions.js` — 会话 CRUD 操作，带 Authorization 请求头
- `styles/tokens.css` — 设计令牌（温暖米色画布、Cursor 橙色强调色、Inter 字体）

Vite 将 `/api/v1/auth` 代理到端口 8000，`/api/*` 代理到端口 8001。

### Bot 扩展指南（新增功能的注册点）

| 组件 | 注册文件 |
|-----------|----------|
| Knowledge intent | `ai/knowledge/intents.py` — 在 `KNOWLEDGE_INTENTS` 列表中添加 `KnowledgeIntent` |
| Knowledge provider | `ai/knowledge/provider.py` — 继承 `KnowledgeProvider`，设置 `provider_id` |
| 注册 provider | `ai/engine/dialogue_engine_builder.py` — 在 `KnowledgeHandler(providers=[])` 中添加实例 |
| 任务流 | `ai/flow_config/user_flows.yml` — 添加新的 YAML 流定义块 |
| 自定义动作 | `ai/task/actions/custom/` — 新建文件包含 `Action` 子类（自动发现） |
| 回合规划示例 | `ai/prompts/planning/turn_plan_v1.jinja2` — 为新 intent 添加 few-shot 示例 |

## 环境变量

在项目根目录 `.env` 中配置。主要分组：
- `DB_*` — MySQL 连接配置（两个服务共享）
- `APP_PORT` — 数据 API 端口（默认 8000）
- `AI_PORT` — AI 服务端口（默认 8001）
- `JWT_SECRET_KEY` — JWT 签名密钥（默认 `dev-secret-change-me`）
- `JWT_EXPIRE_HOURS` — JWT token 过期时间（小时，默认 24）
- `LLM_*` — LLM API 配置
- `CORS_ORIGINS` — AI 服务允许的来源（逗号分隔）
- `AI_API_KEY` — AI 服务 API 密钥（为空则禁用认证）

## 数据模型

业务表定义在 `sql/travel.sql` 中。34+ 张表，涵盖 7 个领域：维度表、用户、酒店、景区、交通（机票/火车/大巴/接送）、营销、交易。种子数据 CSV 文件在 `seeds/` 目录。详细字段定义见 `README.md`。

## 配置文件

- `pyproject.toml` — 依赖（使用 langchain-core，非完整 langchain）
- `pyrightconfig.json` — 类型检查包含 `ai`、`app`、`generate`
- `.python-version` — 3.12
- `ai/conf/config.py` — 类型化配置数据类（LLMConfig、DBConfig、AppConfig）
- `app/config.py` — 字典式数据库配置，从 ai/conf/config.py 导入 DBConfig
- `DESIGN.md` — Cursor 风格设计系统规范（见下文）
- `migrations/` — 数据库迁移脚本

## 设计系统（DESIGN.md）

Cursor 风格的编辑式设计系统。核心令牌：
- **画布**：温暖米色 `#f7f7f4`（非纯白），墨色 `#26251e`（暖黑）
- **主色**：Cursor Orange `#f54e00` — 仅用于 CTA 和品牌
- **字体**：CursorGothic display 权重 400（杂志风格），Inter 替代，JetBrains Mono 用于代码
- **深度**：仅使用发丝线（1px 边框），无阴影
- **间距**：4px 基础单位，80px 节奏
- **圆角**：CTA 按钮 8px，卡片 12px，胶囊 9999px
- **语义色**：错误 `#cf2d56`，成功 `#1f8a65`

前端 CSS 令牌位于 `frontend/src/styles/tokens.css`，将 DESIGN.md 值映射为 CSS 自定义属性。所有新 UI 组件必须使用这些令牌 — 禁止使用原始 hex 值。
