# Fix All Non-Security Issues Plan

## RALPLAN-DR Summary

### Principles
1. **最小变更原则** — 每个修复只改动必要的代码，不引入额外重构
2. **向后兼容** — 修复不应改变现有 API 行为或数据格式
3. **渐进修复** — 优先修复 BUG，再处理架构问题，最后清理代码质量
4. **一致性** — 统一 import 风格、错误处理模式、生命周期管理

### Decision Drivers
1. **功能正确性** — 3 个 BUG 直接影响用户体验（订单号映射、退款流程、工单创建）
2. **资源管理** — LLM 客户端泄漏、Engine 每次请求重建浪费资源
3. **可维护性** — 死代码、不一致的 import 风格增加维护负担

### Viable Options

**Option A: 一次性全部修复**
- Pros: 一次完成，无遗漏
- Cons: 变更范围大，review 难度高，回归风险大

**Option B: 分阶段修复（推荐）**
- Pros: 每阶段可独立验证，降低回归风险，便于 code review
- Cons: 需要多次提交

**Option C: 只修 BUG，架构问题留后续**
- Pros: 最小变更，快速解决用户可感知的问题
- Cons: 架构问题持续积累

**Invalidation**: Option C 被排除，因为 LLM 客户端泄漏和 Engine 重建问题是生产级资源管理缺陷，不应推迟。

---

## Requirements Summary

修复项目审查中发现的所有非安全问题，涵盖：
- 3 个关键 BUG（slot 映射、退款流程、工单"无"值处理）
- 4 个架构问题（Engine 单例、LLM 生命周期、假流式、错误处理）
- 代码质量问题（死代码、import 一致性、弃用 API、日志缺失）
- 2 个功能缺口（过期订单清理、RAG Provider 标注）
- 无用依赖清理

## Acceptance Criteria

1. `executor.py` 中 `_FOCUSED_OBJECT_SLOT_MAP` 键为 `("order", "order_no")`，自动填充生效
2. `refund_apply` 流程调用 `create_refund_request` action 并正确写入数据库
3. `complaint_ticket` 流程中用户回复"无"/"none"时 `order_no` 被设为 None 而非字符串
4. `chat_router.py` 中 `LegacyDialogueEngine` 为模块级单例，不在每次请求时重建
5. `app.py` shutdown 时调用 `get_llm_client().close()`
6. `legacy.py` 的 `handle_message_stream` 使用真正的 LLM 流式输出
7. `dialogue_service.py` 的 `handle_message` 包含 try/except 并返回兜底响应
8. 所有死导入（`uuid`, `json`, `quote`, `asynccontextmanager`）已移除
9. `create_ticket.py`, `refund.py`, `ticket.py`, `business.py`, `db_init.py` 统一使用相对导入
10. `app.py` 使用 lifespan 替代 `@app.on_event`
11. `parser.py` JSON 解析失败时记录 warning 日志
12. `pyproject.toml` 移除 `aiomysql`, `pydantic-settings`, `rich`
13. `orders.py` 中 `close_expired_pending_orders` 挂载为 startup 事件或后台任务
14. `RagKnowledgeProvider` 添加 TODO 注释标注为未实现

## Implementation Steps

### Phase 1: Critical BUG Fixes (3 files)

#### Step 1.1 — Fix slot mapping in executor.py
- **File**: `ai/task/flow/executor.py` line 168
- **Change**: `("order", "order_number")` → `("order", "order_no")`
- **Verify**: `grep -n "order_number" ai/task/flow/executor.py` 返回 0 结果

#### Step 1.2 — Fix refund_apply flow
- **File**: `ai/flow_config/user_flows.yml`
- **Change**: 在 `refund_apply` 流程的 `refund_submitted` 步骤前添加 `action_refund` custom action 步骤
- **New action**: 创建 `ai/task/actions/custom/create_refund.py`，调用 `ai.knowledge.refund.create_refund_request`
- **Verify**: 用户发起退款请求后，数据库 `refund_requests` 表有新记录

#### Step 1.3 — Fix complaint_ticket "none" handling
- **File**: `ai/task/actions/custom/create_ticket.py`
- **Change**: 在调用 `create_ticket` 前检查 `order_no` 是否为 "无"/"none"/"没有" 等跳过值，若是则传 `None`
- **Verify**: 用户回复"无"时，`tickets.order_no` 为 NULL 而非 "无"

### Phase 2: Architecture Fixes (4 files)

#### Step 2.1 — Singleton LegacyDialogueEngine
- **File**: `ai/api/routers/chat_router.py`
- **Change**: 在模块顶部创建 `_engine: LegacyDialogueEngine | None = None`，添加 `get_engine()` 工厂函数，在每个 endpoint 中调用 `get_engine()` 而非 `LegacyDialogueEngine()`
- **Verify**: 启动后发送 2 次请求，日志中 `build_dialogue_engine` 只出现 1 次

#### Step 2.2 — LLM client cleanup on shutdown
- **File**: `ai/api/app.py`
- **Change**: 在 `on_shutdown()` 中添加 `from ..llm.client import get_llm_client; await get_llm_client().close()`
- **Verify**: 关闭服务时无 httpx 连接泄漏警告

#### Step 2.3 — Fix fake streaming
- **File**: `ai/engine/legacy.py`
- **Change**: `handle_message_stream` 中，先检查 `self._engine` 是否支持流式 LLM 调用；若不支持，保持当前行为但将 chunk_size 从 4 改为按完整句子/段落分割
- **Note**: 真正的流式需要 DialogueEngine 支持流式 LLM 调用，这超出本次修复范围。当前改为按自然断句分割，改善用户体验
- **Verify**: 流式响应不再每 4 字符出现一次闪烁

#### Step 2.4 — Add error handling to dialogue_service.py
- **File**: `ai/service/dialogue_service.py`
- **Change**: 包装 `handle_message` 方法，添加 try/except，异常时返回 `ProcessResult` 带错误消息
- **Verify**: 模拟 DB 异常时返回友好错误消息而非 500

### Phase 3: Code Quality (7 files)

#### Step 3.1 — Remove dead imports
| File | Remove |
|------|--------|
| `ai/api/app.py` | `from contextlib import asynccontextmanager` |
| `ai/engine/dialogue_engine.py` | `import uuid` |
| `ai/api/routers/chat_router.py` | `import json` (inside generate()) |
| `ai/task/actions/custom/shared.py` | `from urllib.parse import quote`, `import json` |

#### Step 3.2 — Unify import style to relative imports
| File | Change |
|------|--------|
| `ai/task/actions/custom/create_ticket.py` | `from ai.knowledge.ticket import create_ticket` → `from ....knowledge.ticket import create_ticket` |
| `ai/knowledge/refund.py` | `from app.database import ...` → 保持（跨包依赖，相对导入不适用） |
| `ai/knowledge/ticket.py` | 同上 |
| `ai/knowledge/business.py` | 同上 |
| `ai/db_init.py` | 同上 |

**Note**: `ai/knowledge/` 和 `ai/db_init.py` 对 `app.database` 的导入是跨包依赖（`ai` → `app`），使用相对导入 `from ...app.database` 在包结构上不正确。保持绝对导入但确认 `sys.path` 配置正确。

#### Step 3.3 — Migrate to lifespan API
- **File**: `ai/api/app.py`
- **Change**: 将 `@app.on_event("startup")` 和 `@app.on_event("shutdown")` 替换为 `@asynccontextmanager` 的 `lifespan` 函数，传入 `FastAPI(lifespan=lifespan)`
- **Verify**: 启动和关闭时日志输出不变

#### Step 3.4 — Add logging for JSON parse failure
- **File**: `ai/planning/parser.py`
- **Change**: 在 `except json.JSONDecodeError` 中添加 `logger.warning("Failed to parse LLM output as JSON: %s", llm_output[:200])`
- **Verify**: 故意传入非法 JSON 时日志有 warning 输出

#### Step 3.5 — Remove unused DialogueConfig field
- **File**: `ai/engine/dialogue_engine.py`
- **Change**: 删除 `max_flow_steps: int = 1000` 字段
- **Verify**: 无代码引用 `max_flow_steps`

#### Step 3.6 — Move lazy HTTPException imports to top level
- **File**: `ai/api/routers/chat_router.py`
- **Change**: 将 `from fastapi import HTTPException` 移到文件顶部的 fastapi import 行
- **Verify**: 功能不变

### Phase 4: Dependency Cleanup (1 file)

#### Step 4.1 — Remove unused dependencies from pyproject.toml
- **File**: `pyproject.toml`
- **Remove**: `aiomysql`, `pydantic-settings`, `rich`
- **Keep**: `asyncmy`, `sqlacodegen`, `loguru` (used by `init_db.py` 开发工具)
- **Verify**: `uv sync` 成功，`python -c "import fastapi; import pymysql; import httpx"` 正常

### Phase 5: Functional Gaps (2 files)

#### Step 5.1 — Schedule expired order cleanup
- **File**: `app/main.py`
- **Change**: 添加 startup 事件，使用 `asyncio.create_task` 启动后台定时任务，每 10 分钟调用 `close_expired_pending_orders()`
- **Alternative**: 如果不想引入后台任务复杂度，挂载为 `POST /api/v1/admin/cleanup-expired-orders` 端点由外部 cron 调用
- **Verify**: 创建一个过期 pending 订单，等待清理后状态变为 cancelled

#### Step 5.2 — Annotate RAG provider as unimplemented
- **File**: `ai/knowledge/provider.py`
- **Change**: 在 `RagKnowledgeProvider` 类中添加注释 `# TODO: implement RAG retrieval — currently returns empty results`，并在 `retrieve` 方法中添加 `import logging; logging.getLogger(__name__).debug("RAG provider not implemented, returning empty")`
- **Verify**: 代码审查可见 TODO 标注

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| Step 1.2 新建 refund action 可能引入新 BUG | 复用 `ai/knowledge/refund.py` 中已有的 `create_refund_request` 函数 |
| Step 2.1 单例化可能导致状态污染 | `LegacyDialogueEngine` 本身无状态（每次调用独立），单例安全 |
| Step 2.3 流式改为按句分割可能截断中文 | 使用正则按标点符号分割，不截断多字节字符 |
| Step 5.1 后台任务可能在多 worker 下重复执行 | 仅在单 worker 模式下启动，或使用文件锁 |

## Verification Steps

1. `python -m py_compile` 检查所有修改文件语法
2. 运行 `uv run -m pytest tests/` 确保现有测试通过
3. 启动 AI 服务，发送测试消息验证：
   - 订单查询后查看订单详情，确认 order_no 自动填充
   - 发起退款请求，确认数据库有记录
   - 创建工单时回复"无"，确认 order_no 为 NULL
4. 检查日志中 `build_dialogue_engine` 只出现一次（单例生效）
5. 关闭服务确认无连接泄漏警告

## Architecture Decision Record (ADR)

**Decision**: 分 5 阶段修复所有非安全问题，按优先级从 BUG 到功能缺口递进

**Drivers**: 功能正确性 > 资源管理 > 可维护性

**Alternatives considered**:
- 一次性全部修复：变更范围过大，review 难度高
- 只修 BUG：架构问题不应推迟

**Why chosen**: 分阶段修复兼顾修复速度和质量保证，每阶段可独立验证

**Consequences**: 需要 5 次提交，但每次提交范围可控

**Follow-ups**:
- 真正的 LLM 流式输出需要 DialogueEngine 架构调整，建议作为后续专项
- RAG 知识检索需要集成向量数据库，建议作为独立功能开发
- `app.database` 的连接池改造建议在项目稳定后统一进行
