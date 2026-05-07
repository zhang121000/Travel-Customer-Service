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
```

On Windows without `make`, run the commands directly. The Makefile targets are: `init_db`, `gen`, `smoke`, `run`, `ai`, `frontend`, `clean`.

## Architecture

Two separate FastAPI services sharing one MySQL database:

**Data API (`app/`)** — port 8000, synchronous pymysql via `app/database.py`. Serves CRUD for users, products, orders, refunds, marketing. Entry point: `app/main.py`. Auth: `X-User-Id` header (demo mode).

**AI Service (`ai/`)** — port 8001, async FastAPI. LLM-powered customer service with intent recognition, slot filling, knowledge retrieval, and dialogue state management. Entry point: `ai/api/app.py`. Auth: `X-API-Key` header (configurable via `AI_API_KEY` env var, empty = disabled).

### AI Service Pipeline

`user message → intent recognition → slot extraction → slot completeness check → knowledge retrieval → response generation`

Key modules:
- `ai/engine/dialogue_engine.py` — orchestrator, manages conversation state and task stack
- `ai/intent/recognizer.py` — LLM-based intent classification (7 intents: product_query, order_query, trip_query, refund_apply, complaint, chitchat, cancel)
- `ai/slot/extractor.py` + `manager.py` — slot filling with multi-turn prompts
- `ai/knowledge/handler.py` — routes to FAQ (in-memory) or business DB queries
- `ai/knowledge/business.py` — async DB queries for hotels, flights, trains, orders
- `ai/knowledge/refund.py` — refund request creation with item disambiguation
- `ai/knowledge/ticket.py` — complaint ticket creation
- `ai/llm/client.py` — httpx-based LLM client with retry (DeepSeek-V3.2 via OpenAI-compatible API)

### Database Access

`app/database.py` provides both sync and async functions:
- Sync: `fetch_one`, `fetch_all`, `execute`, `executemany` — used by `app/` routers and `ai/db_init.py`
- Async: `async_fetch_one`, `async_fetch_all`, `async_execute`, `async_executemany` — wraps sync via `asyncio.to_thread()`, used by all `ai/` runtime code

AI tables (auto-created at startup by `ai/db_init.py`): `conversations`, `messages`, `dialogue_states`, `tickets`.

### Frontend (`frontend/`)

Vue 3 + Vite. Single-file app (`App.vue`) with SSE streaming chat, session management, and intent display. Vite proxies `/api/*` to port 8001.

## Environment Variables

Configured in `.env` at project root. Key groups:
- `DB_*` — MySQL connection (shared by both services)
- `APP_PORT` — Data API port (default 8000)
- `AI_PORT` — AI service port (default 8001)
- `LLM_*` — LLM API configuration
- `CORS_ORIGINS` — comma-separated allowed origins for AI service
- `AI_API_KEY` — API key for AI service (empty = no auth)

## Data Model

Business tables defined in `sql/travel.sql`. 34+ tables across 7 domains: dimensions, users, hotels, scenic spots, transport (flights/trains/buses/transfers), marketing, transactions. Seed CSV files in `seeds/`. Detailed field definitions in `README.md`.

## Config Files

- `pyrightconfig.json` — type checking includes `ai`, `app`, `generate`
- `.python-version` — 3.12
- `ai/conf/config.py` — typed config dataclasses (LLMConfig, DBConfig, AppConfig)
- `app/config.py` — dict-based DB config
