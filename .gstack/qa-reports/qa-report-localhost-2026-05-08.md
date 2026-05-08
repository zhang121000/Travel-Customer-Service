# QA Report: Travel Customer Service

| Field | Value |
|-------|-------|
| **Date** | 2026-05-08 |
| **URL** | http://localhost:5173 |
| **Branch** | master |
| **Framework** | Vue 3 + Vite SPA |
| **Services** | AI (8001) + Data API (8000) + Frontend (5173) |
| **Health Score** | 72/100 |

## Summary

| Total | Fixed | Deferred |
|-------|-------|----------|
| 3 | 0 | 0 |

All 3 issues are pre-existing and not introduced by this branch's changes.

## Issues

### ISSUE-001 — TurnPlanner LLM never routes to knowledge track

- **Severity:** High
- **Category:** Functional
- **Status:** Pre-existing (not introduced by this branch)
- **Description:** The TurnPlanner LLM (DeepSeek-V3.2) classifies all Chinese queries as either task flow or chitchat. Knowledge intents (hotel_info, scenic_info, flight_info, train_info, transport_info) are never selected. This means providers like HotelDBProvider, ScenicDBProvider, FlightDBProvider never fire through the knowledge track path.

### ISSUE-002 — Dialogue state persistence broken

- **Severity:** High
- **Category:** Functional
- **Status:** Pre-existing
- **Description:** `dialogue_states_v2` table has 0 rows. Multi-turn task flows reset each turn because state can't be restored. This breaks step-by-step flows (hotel_query: area → star → results; flight_query: departure → date → results). Every turn starts a fresh flow.

### ISSUE-003 — Transport query routed to flight_query only

- **Severity:** Low
- **Category:** UX
- **Status:** Pre-existing (LLM routing choice)
- **Description:** "从北京到三亚怎么去" triggers flight_query flow (single-mode), not the combined transport_info knowledge intent that would query both flights and trains. The transport_info intent exists but is unreachable due to ISSUE-001.

## What Works

| Feature | Status | Evidence |
|---------|--------|----------|
| Frontend loads | ✅ | http://localhost:5173 returns 200, renders correctly |
| Chat UI | ✅ | Text input, send button, quick actions functional |
| SSE streaming | ✅ | Bot messages appear incrementally |
| Console errors | ✅ | None detected |
| Quick actions | ✅ | Buttons visible and clickable |

## Code Changes Verified

| File | Change | Verified |
|------|--------|----------|
| `ai/knowledge/provider.py` | `_parse_area_query()` extraction | ✅ Unit tests: 8/8 correct |
| `ai/knowledge/provider.py` | `_ROUTE_RE` greedy regex fix | ✅ "怎么去" excluded from arrival |
| `ai/task/actions/custom/shared.py` | `area_full_name` LIKE search | ✅ Handles "市辖区" hierarchy |
| `ai/task/actions/custom/shared.py` | `name` param on fetch_hotels | ✅ SQL match confirmed |
| `ai/knowledge/intents.py` | `transport_info` intent | ✅ Syntax OK, loaded by engine |
| `seeds/2_product/flight_routes.csv` | CA1371/CA1372 routes | ✅ Verified in DB |
| `seeds/2_product/train_routes.csv` | Z201 route | ✅ Verified in DB |

## Screenshots

- `screenshots/initial.png` — Homepage welcome screen
- `screenshots/final-state.png` — After hotel/transport query interactions
