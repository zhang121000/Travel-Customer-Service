# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Travel platform with business data API (hotels, flights, trains, scenic spots, orders, refunds) and an LLM-powered AI customer service. Python 3.12, MySQL, FastAPI.

## Common Commands

```bash
uv sync                                          # install dependencies
uv run init_db.py                                # init database (creates DB + tables)
uv run -m generate.main --profile full           # generate full test data
uv run -m generate.main --profile smoke          # generate small test data
uv run -m app.main                               # start data API (port 8000)
uv run uvicorn ai.api.app:app --port 8001        # start AI service (port 8001)
cd frontend && npm install && npm run dev         # start frontend (port 5173)
python -m py_compile <file>                      # syntax check a single file
uv run pytest tests/ -v                          # run all tests
uv run pytest tests/ai/ -v                       # run AI tests only
```

On Windows without `make`, run the commands directly.

## Architecture

Two separate FastAPI services sharing one MySQL database:

**Data API (`app/`)** — port 8000, synchronous pymysql via `app/database.py`. Serves CRUD for users, products, orders, refunds, marketing. Entry point: `app/main.py`. Auth: JWT Bearer token via `app/auth.py` (phone + password login, HS256). DB config imported from `ai/conf/config.py` (single source of truth).

**AI Service (`ai/`)** — port 8001, async FastAPI. LLM-powered customer service with flow-engine-based dialogue management. Entry point: `ai/api/app.py`. Auth: JWT Bearer token (validated via `AuthMiddleware` in `ai/api/app.py`, falls back to `X-API-Key` header for non-user endpoints).

### AI Service Pipeline

`user message → TurnPlanner (LLM) → TurnPlanParser → TurnPlanValidator → task/knowledge/chitchat dispatch → response`

**Turn Planning** — decides which track to follow each turn:
- `ai/planning/planner.py` — LLM-based turn planner using Jinja2 prompt template at `ai/prompts/planning/turn_plan_v1.jinja2`
- `ai/planning/parser.py` — strips ```json fences from LLM output then parses as TurnPlan JSON
- `ai/planning/validator.py` — validates turn plan structure (only one track non-null, valid commands/intents)
- `ai/planning/clarify.py` — rewrites clarification messages when intent is ambiguous

**Task Track** — DAG-based flow engine for multi-step business operations:
- `ai/task/handler.py` — task orchestration: commands → flow executor → actions
- `ai/task/flow/executor.py` — DAG-based flow state machine (step advancement, condition eval)
- `ai/task/flow/loader.py` — YAML flow config loader (`ai/flow_config/*.yml`)
- `ai/task/commands/processor.py` — applies start/cancel/resume/set_slots commands to state
- `ai/task/commands/models.py` — typed command dataclasses (`StartFlowCommand`, `SetSlotsCommand`, etc.)
- `ai/task/actions/` — builtin (listen, response) and custom (lookup_order, create_refund, etc.) actions
- `ai/task/actions/custom/registry.py` — auto-discovers Action subclasses via `pkgutil.iter_modules`

**Knowledge Track** — retrieves business data or FAQ answers:
- `ai/knowledge/intents.py` — declares `KnowledgeIntent` entries with associated provider IDs
- `ai/knowledge/planner.py` — `KnowledgePlanner` maps intent + focused object to provider list
- `ai/knowledge/provider.py` — 9 providers: OrderDB, HotelDB, ScenicDB, FlightDB, TrainDB, BusDB, TransferDB, UserScheduleDB, FAQ
- `ai/knowledge/context_builder.py` — builds `KnowledgeContext` (user message, intent, focused object, user_id)
- `ai/knowledge/responder.py` — `KnowledgeResponder` (LLM) synthesizes provider results into natural language response
- `ai/knowledge/handler.py` — orchestrates: context → planner → providers → responder
- `ai/knowledge/faq.py` — FAQ retrieval: keyword matching + LLM fuzzy matching (DB-backed)

**Chitchat Track** — fallback small-talk:
- `ai/chitchat/handler.py` + `responder.py` — chitchat with "小游" persona

**LLM Layer:**
- `ai/llm/client.py` — httpx-based LLM client with retry (HttpLLMClient), supports streaming + JSON mode
- `ai/infrastructure/llm.py` — LangChain-compatible BaseChatModel wrapper around HttpLLMClient

### Domain Layer

- `ai/domain/state.py` — `DialogueState` facade composing SessionManager, TaskManager, TurnManager
- `ai/domain/state_primitives.py` — `Turn`, `Session`, `FocusedObject` data classes
- `ai/domain/session_manager.py` — session lifecycle (create, close, ensure active)
- `ai/domain/task_manager.py` — task lifecycle + slot management + system flows
- `ai/domain/turn_manager.py` — turn begin/commit
- `ai/domain/contexts.py` — `TaskContext`, `SystemContext` and 7 system context subtypes
- `ai/domain/message.py` — `Message`, `BotMessage`, `ProcessResult` data structures

### Service Layer

- `ai/service/session_service.py` — conversation/message CRUD (used by chat router)
- `ai/service/dialogue_service.py` — load state → process → save pattern
- `ai/repository/dialogue_repository.py` — state persistence (soft-fail on save)
- `ai/repository/faq_repository.py` — DB-backed FAQ entry storage

### Infrastructure

- `ai/infrastructure/database.py` — async SQLAlchemy engine + session factory
- `ai/infrastructure/logger.py` — structured logging via loguru
- `ai/infrastructure/trace.py` — trace context with contextvars + `@traced` decorator
- `ai/infrastructure/timeout.py` — `with_timeout()` coroutine wrapper
- `ai/conf/config.py` — typed config dataclasses (LLMConfig, DBConfig, AppConfig)

### Flow Configuration

- `ai/flow_config/user_flows.yml` — 10 user flows: onboarding, order_query, trip_query, hotel_query, scenic_query, flight_query, refund_apply, complaint_ticket, product_query, human_handoff
- `ai/flow_config/system_flows.yml` — 7 system flows: task_started, task_resumed, completed, cannot_handle, collect_information, task_interrupted, task_canceled

Flow file format: YAML with `flows: {flow_id: {description, steps: [{id, type, ...}]}}`. Step types: `action`, `listen`, `condition`, `response`, `system`. See existing flows for reference.

### Data Generator (`generate/`)

6-layer pipeline for generating test data:
- `generate/layers/layer1.py` — dimensions & base data (batch codes, refund statuses, seed CSV import)
- `generate/layers/layer2.py` — product master data (hotels, scenic spots, flights, trains, buses, transfers)
- `generate/layers/layer3.py` — price, inventory & schedules (821 days of daily data)
- `generate/layers/layer4.py` — users & membership (user profiles, travelers, member accounts, password_hash via bcrypt, default password "123456")
- `generate/layers/layer5.py` — marketing (campaigns + coupons)
- `generate/layers/layer6.py` — transactions & finance (orders, order items, refunds, payments)
- `generate/layers/seed_importer.py` — loads seed CSV files from `seeds/`
- `generate/layers/validations.py` — post-generation data quality checks
- `generate.main` — CLI entry point with `--profile` (full/smoke) and `--since` options

### Bot Wiring (adding new features)

Registration points for extending the AI service:

| Component | Registration file |
|-----------|------------------|
| Knowledge intent | `ai/knowledge/intents.py` — add `KnowledgeIntent` to `KNOWLEDGE_INTENTS` list |
| Knowledge provider | `ai/knowledge/provider.py` — subclass `KnowledgeProvider`, set `provider_id` |
| Wiring provider | `ai/engine/dialogue_engine_builder.py` — add instance to `KnowledgeHandler(providers=[])` |
| Task flow | `ai/flow_config/user_flows.yml` — add new flow YAML block |
| Custom action | `ai/task/actions/custom/` — create new file with `Action` subclass (auto-discovered) |
| Turn plan examples | `ai/prompts/planning/turn_plan_v1.jinja2` — add few-shot examples for new intents |

### Database Access

`app/database.py` provides both sync and async functions:
- Sync: `fetch_one`, `fetch_all`, `execute`, `executemany` — used by `app/` routers and `ai/db_init.py`
- Async: `async_fetch_one`, `async_fetch_all`, `async_execute`, `async_executemany` — wraps sync via `asyncio.to_thread()`, used by all `ai/` runtime code

AI tables (auto-created at startup by `ai/db_init.py`): `conversations`, `messages`, `dialogue_states`, `dialogue_states_v2`, `tickets`, `faq_entries`.

### Frontend (`frontend/`)

Vue 3 + Vite. Component-based app with DESIGN.md design system:
- `App.vue` — orchestrator (~130 lines), composes ChatSidebar + ChatView, conditional login/workspace rendering
- `components/LoginPage.vue` — phone + password login/register form (JWT auth)
- `components/UserProfile.vue` — user info bar (nickname, masked phone, logout)
- `components/ChatSidebar.vue` — session list, UserProfile, CRUD
- `components/ChatView.vue` — header + message list + error banner + composer
- `components/MessageList.vue` — messages + welcome/empty state with quick actions
- `components/MessageInput.vue` — text input + send button
- `components/ErrorBanner.vue` — error display
- `composables/useAuth.js` — JWT token management (login, register, logout, restoreSession, localStorage persistence)
- `composables/useChat.js` — SSE streaming, message state, Authorization header
- `composables/useSessions.js` — session CRUD operations with Authorization header
- `styles/tokens.css` — DESIGN.md design tokens (Cursor-inspired: warm cream canvas, Cursor Orange accent, Inter font)

Vite proxies `/api/v1/auth` to port 8000, `/api/*` to port 8001.

## Environment Variables

Configured in `.env` at project root. Key groups:
- `DB_*` — MySQL connection (shared by both services)
- `APP_PORT` — Data API port (default 8000)
- `AI_PORT` — AI service port (default 8001)
- `JWT_SECRET_KEY` — JWT signing key (default `dev-secret-change-me`)
- `JWT_EXPIRE_HOURS` — JWT token expiry in hours (default 24)
- `LLM_*` — LLM API configuration
- `CORS_ORIGINS` — comma-separated allowed origins for AI service
- `AI_API_KEY` — API key for AI service (empty = no auth)

## Data Model

Business tables defined in `sql/travel.sql`. 34+ tables across 7 domains: dimensions, users, hotels, scenic spots, transport (flights/trains/buses/transfers), marketing, transactions. Seed CSV files in `seeds/`. Detailed field definitions in `README.md`.

## Config Files

- `pyproject.toml` — dependencies (langchain-core, not full langchain)
- `pyrightconfig.json` — type checking includes `ai`, `app`, `generate`
- `.python-version` — 3.12
- `ai/conf/config.py` — typed config dataclasses (LLMConfig, DBConfig, AppConfig)
- `app/config.py` — dict-based DB config, imports DBConfig from ai/conf/config.py
- `DESIGN.md` — Cursor-inspired design system specification (see below)
- `migrations/` — database migration scripts

## Design System (DESIGN.md)

Cursor-inspired editorial design system. Key tokens:
- **Canvas**: warm cream `#f7f7f4` (not white), ink `#26251e` (warm near-black)
- **Primary**: Cursor Orange `#f54e00` — reserved for CTAs and brand
- **Typography**: CursorGothic display at weight 400 (magazine voice), Inter substitute, JetBrains Mono for code
- **Depth**: hairline-only (1px borders), no drop shadows
- **Spacing**: 4px base unit, 80px section rhythm
- **Radius**: CTA buttons 8px, cards 12px, pills 9999px
- **Semantic**: error `#cf2d56`, success `#1f8a65`

Frontend CSS tokens live in `frontend/src/styles/tokens.css` mapping DESIGN.md values to CSS custom properties. All new UI components must use these tokens — never raw hex values.

## Skill routing

When the user's request matches an available skill, invoke it via the Skill tool. When in doubt, invoke the skill.

Key routing rules:
- Product ideas/brainstorming → invoke /office-hours
- Strategy/scope → invoke /plan-ceo-review
- Architecture → invoke /plan-eng-review
- Design system/plan review → invoke /design-consultation or /plan-design-review
- Full review pipeline → invoke /autoplan
- Bugs/errors → invoke /investigate
- QA/testing site behavior → invoke /qa or /qa-only
- Code review/diff check → invoke /review
- Visual polish → invoke /design-review
- Ship/deploy/PR → invoke /ship or /land-and-deploy
- Save progress → invoke /context-save
- Resume context → invoke /context-restore
