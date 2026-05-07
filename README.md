# 旅游平台智能客服系统

一站式旅游平台，包含业务数据 API 和 LLM 驱动的 AI 智能客服。覆盖酒店、景区、机票、火车、大巴、接送等出行产品，支持搜索比价、下单支付、行程管理和售后退款。

## 快速开始

### 环境要求

- Python >= 3.12
- MySQL 8.x
- Node.js >= 18（前端）

### 安装与启动

```bash
# 1. 安装依赖
uv sync

# 2. 配置环境变量（复制并编辑 .env）
#    填写 DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
#    填写 LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

# 3. 初始化数据库（创建库 + 建表）
uv run init_db.py

# 4. 生成测试数据
uv run -m generate.main --profile full      # 全量数据
uv run -m generate.main --profile smoke     # 小规模数据（快速验证）

# 5. 启动服务
uv run -m app.main                          # 数据 API（端口 8000）
uv run uvicorn ai.api.app:app --port 8001   # AI 客服服务（端口 8001）
cd frontend && npm install && npm run dev   # 前端（端口 5173）
```

启动后访问：
- 前端页面：http://localhost:5173
- 数据 API 文档：http://localhost:8000/docs
- AI 服务健康检查：http://localhost:8001/health

## 项目架构

```
Think_Tank_travel/
├── app/                 # 数据 API 服务（端口 8000）
│   ├── main.py          # FastAPI 入口
│   ├── database.py      # 数据库访问层（同步 + 异步）
│   ├── config.py        # 配置加载
│   └── routers/         # API 路由（users, products, orders, refunds, marketing）
│
├── ai/                  # AI 智能客服服务（端口 8001）
│   ├── api/             # FastAPI 入口 + 路由 + Schema
│   ├── engine/          # 对话引擎（意图识别 → 槽位填充 → 知识检索 → 响应生成）
│   ├── intent/          # 意图识别（LLM 分类，7 种意图）
│   ├── slot/            # 槽位提取与管理（多轮追问）
│   ├── knowledge/       # 知识检索（FAQ + 业务数据查询）
│   ├── llm/             # LLM 客户端（httpx，带重试）
│   ├── chitchat/        # 闲聊兜底
│   ├── clarify/         # 澄清追问
│   └── conf/            # 配置
│
├── frontend/            # Vue 3 前端
│   ├── src/App.vue      # 单文件应用（SSE 流式对话 + 会话管理）
│   └── vite.config.js   # Vite 配置（代理 /api → 8001）
│
├── generate/            # 测试数据生成器（6 层数据）
├── seeds/               # 种子数据 CSV
├── sql/                 # 建表 SQL（travel.sql + ai_tables.sql）
├── tests/               # 测试
└── .env                 # 环境变量
```

### 双服务架构

两个独立的 FastAPI 服务共享一个 MySQL 数据库：

| 服务 | 端口 | 技术栈 | 认证方式 |
|------|------|--------|----------|
| 数据 API | 8000 | FastAPI + pymysql（同步） | `X-User-Id` 请求头 |
| AI 客服 | 8001 | FastAPI + httpx（异步） | `X-API-Key` 请求头 |

### AI 客服处理流程

```
用户消息
  ↓
意图识别（7 种意图：产品查询 / 订单查询 / 行程查询 / 退款申请 / 投诉 / 闲聊 / 取消）
  ↓
槽位提取（LLM 从用户消息中抽取结构化信息）
  ↓
槽位完整性检查（缺失则追问，已收集则继续）
  ↓
知识检索（FAQ 关键词匹配 / 业务数据库查询）
  ↓
响应生成（FAQ 直接返回 / 业务数据用 LLM 生成自然语言）
```

对话状态持久化在 `dialogue_states` 表中，支持多轮上下文、任务中断/恢复（任务栈）。

## API 接口

### AI 客服服务（端口 8001）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/chat` | 发送消息，返回完整回复 |
| POST | `/api/v1/chat/stream` | 发送消息，SSE 流式返回 |
| GET | `/api/v1/sessions` | 获取用户会话列表 |
| GET | `/api/v1/sessions/{sessionId}` | 获取会话详情 |
| GET | `/api/v1/sessions/{sessionId}/messages` | 获取会话消息 |

**请求示例：**

```bash
# 非流式对话
curl -X POST http://localhost:8001/api/v1/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: changeme-dev-key" \
  -d '{"userId": 1, "message": "你好"}'

# 流式对话
curl -X POST http://localhost:8001/api/v1/chat/stream \
  -H "Content-Type: application/json" \
  -H "X-API-Key: changeme-dev-key" \
  -d '{"userId": 1, "message": "查询订单"}'
```

### 数据 API 服务（端口 8000）

共 36 个接口，分为 5 组：

| 分组 | 接口数 | 说明 |
|------|--------|------|
| 产品查询 | 15 | 酒店、景区、机票、火车、大巴、接送 |
| 订单管理 | 8 | 创建、查询、取消、支付 |
| 退款 | 4 | 退款申请、退款记录 |
| 用户 | 7 | 个人资料、出行人、会员积分 |
| 营销 | 3 | 优惠券模板、领取、查询 |

完整接口文档：启动服务后访问 http://localhost:8000/docs

## 数据模型

34+ 张业务表，涵盖 7 个领域：

| 领域 | 核心表 |
|------|--------|
| 维度 | areas, currencies, channels, transport_hubs, suppliers |
| 用户 | users, user_profiles, travelers, member_accounts, member_point_ledger |
| 酒店 | hotels, hotel_room_types, hotel_booking_rules, hotel_room_daily |
| 景区 | scenic_spots, scenic_ticket_types, scenic_booking_rules, scenic_ticket_daily |
| 交通 | flight_routes, flight_departures, flight_cabin_inventory, train_*, bus_*, transfer_* |
| 营销 | coupon_templates, user_coupons, promotions, promotion_rules |
| 交易 | orders, order_items, payments, refund_requests, refund_records |

AI 客服专用表（自动创建）：`conversations`, `messages`, `dialogue_states`, `tickets`

详细表结构见 `sql/travel.sql` 和 `README.md` 中的数据字典。

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DB_HOST` | 数据库地址 | 127.0.0.1 |
| `DB_PORT` | 数据库端口 | 3307 |
| `DB_USER` | 数据库用户名 | root |
| `DB_PASSWORD` | 数据库密码 | - |
| `DB_NAME` | 数据库名 | travel |
| `APP_PORT` | 数据 API 端口 | 8000 |
| `AI_PORT` | AI 服务端口 | 8001 |
| `LLM_API_KEY` | LLM API 密钥 | - |
| `LLM_BASE_URL` | LLM API 地址 | - |
| `LLM_MODEL` | 模型名称 | DeepSeek-V3.2 |
| `CORS_ORIGINS` | 允许的前端来源 | http://localhost:5173 |
| `AI_API_KEY` | AI 服务 API 密钥 | changeme-dev-key |

## 技术栈

- **后端**：Python 3.12, FastAPI, Pydantic, pymysql/asyncmy, httpx
- **AI**：LLM（DeepSeek-V3.2, OpenAI 兼容接口）, 意图识别, 槽位填充, 知识检索
- **前端**：Vue 3, Vite
- **数据库**：MySQL 8.x
- **工具**：uv（包管理）, Pyright（类型检查）, pytest（测试）

## 许可证

本项目仅供学习和演示使用。
