# QA Report — Travel Customer Service

**Date**: 2026-05-08  
**URLs**: http://localhost:5173 (Frontend), http://localhost:8000 (Data API), http://localhost:8001 (AI Service)  
**Tier**: Standard  
**Duration**: ~25 min  
**Pages visited**: Frontend SPA (chat interface), 12+ API endpoints tested  
**Framework**: Vue 3 + FastAPI + MySQL  
**Screenshots**: See network/DOM evidence below

---

## Health Score

| Category | Score | Weight | Weighted |
|----------|-------|--------|----------|
| Console | 100 | 15% | 15.0 |
| Links | 100 | 10% | 10.0 |
| Visual | 90 | 10% | 9.0 |
| Functional | 55 | 20% | 11.0 |
| UX | 60 | 15% | 9.0 |
| Performance | 80 | 10% | 8.0 |
| Content | 85 | 5% | 4.25 |
| Accessibility | 90 | 15% | 13.5 |
| **Overall** | | | **79.75** |

---

## Summary

| Severity | Count | Fixed |
|----------|-------|-------|
| Critical | 0 | 0 |
| High | 3 | 0 |
| Medium | 2 | 0 |
| Low | 1 | 0 |
| **Total** | **6** | **0** |

---

## Top 3 Things to Fix

1. **ISSUE-001 (HIGH)**: SSE streaming response not rendered in real-time — data is received but DOM doesn't update until session is reloaded
2. **ISSUE-002 (HIGH)**: Chitchat handler crashes — all casual conversation attempts return generic error
3. **ISSUE-003 (HIGH)**: Refund flow crashes — refund intent returns generic error

---

## What's Working

- **Data API**: Users, orders, member accounts, coupons, travelers, hotels, scenic spots, flights, trains — all core endpoints return valid data with proper auth
- **AI Service**: Chat endpoint, SSE stream endpoint, session CRUD, order_query flow, hotel_query flow, flight_query flow
- **Frontend**: Session list loading, session history (messages from server), quick action buttons, user message sending, session create/delete
- **AI Pipeline**: Turn planning, task dispatch, flow execution for order/hotel/flight queries
- **API Key Auth**: Working correctly (changeme-dev-key)
- **No console errors**: Frontend is clean — no JS errors in any tested scenario

---

## Issues

### ISSUE-001 — SSE streaming not rendered in real-time (HIGH)

**Category**: Functional  
**Severity**: HIGH  
**Repro**:
1. Open http://localhost:5173
2. Type a message or click a quick action button (e.g. "查询订单")
3. The user message appears in the chat
4. The AI response does NOT appear during streaming
5. Click on the session in the sidebar → AI response appears (loaded from server history)

**Evidence**:
- Network: `/api/v1/chat/stream` returns 634 bytes in ~4.8s — SSE data is received
- DOM: User message visible, bot message bubble exists but text = "|" (cursor only, no content)
- After session reload: Full AI response text appears in message history

**Root cause analysis**: 
- `useChat.js`: `appendBotStreaming()` pushes a streaming message, SSE loop updates `botMsg.text`
- Vue 3 reactivity should track mutations to array elements
- `scrollToBottom` in `ChatView.vue` watches `messages.length` — fires on new message add but not on text updates
- Possible cause: Vue reactivity proxy not triggering re-render on `botMsg.text += chunk.content` mutations within async loop

**Files**: `frontend/src/composables/useChat.js`, `frontend/src/components/MessageList.vue`

---

### ISSUE-002 — Chitchat handler crashes (HIGH)

**Category**: Functional  
**Severity**: HIGH  
**Repro**:
```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "X-API-Key: changeme-dev-key" \
  -d '{"userId":1,"message":"你好呀"}'
```
**Expected**: Friendly greeting from "小游"  
**Actual**: `"抱歉，系统处理遇到问题，请稍后重试。"`

**Evidence**: 4/4 attempts with casual chitchat messages ("你好呀", "嗨") all returned generic error. Meanwhile, knowledge/task queries (order_query, hotel_query, flight_query) work fine.

**Likely root cause**: Exception in `ChitchatResponder.respond()` — either LLM chain invoke failure or template rendering issue. Error is caught by `chat_router.py:128` generic exception handler.

**Files**: `ai/chitchat/responder.py`, `ai/chitchat/handler.py`, `ai/prompts/chitchat/response.jinja2`

---

### ISSUE-003 — Refund flow crashes (HIGH)

**Category**: Functional  
**Severity**: HIGH  
**Repro**:
```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "X-API-Key: changeme-dev-key" \
  -d '{"userId":1,"message":"我要退款"}'
```
**Expected**: Start refund_apply flow, ask for order number  
**Actual**: `"抱歉，系统处理遇到问题，请稍后重试。"`

**Evidence**: 4/4 attempts ("我要退款", "帮我申请退款") returned generic error. This is a high-severity issue — one of the 4 main quick action buttons leads to a crash.

**Likely root cause**: Exception in `TaskHandler.handle()` → `FlowExecutor` or `CommandProcessor` for the `refund_apply` flow. The flow config or action registration may have an issue.

**Files**: `ai/task/handler.py`, `ai/task/flow/executor.py`, `ai/flow_config/user_flows.yml` (refund_apply flow)

---

### ISSUE-004 — Beijing scenic search returns no results (MEDIUM)

**Category**: Content  
**Severity**: MEDIUM  
**Repro**:
```bash
curl -X POST http://localhost:8001/api/v1/chat \
  -H "X-API-Key: changeme-dev-key" \
  -d '{"userId":1,"message":"北京有什么好玩的"}'
```
**Expected**: List of Beijing scenic spots (故宫博物院, etc.)  
**Actual**: `"抱歉，目前暂时没有找到北京景区的具体信息。"`

**Evidence**: The scenic_knowledge provider returns no results for Beijing ("市辖区" area). The test data has 40 scenic spots including 故宫博物院 (ID=1, 市辖区).

**Likely root cause**: `ScenicDBProvider` area matching fails for "市辖区" ↔ "北京" mapping. The scenic spot data stores area as "市辖区" but the query may use "北京".

**Files**: `ai/knowledge/provider.py` (ScenicDBProvider)

---

### ISSUE-005 — Knowledge "action_listen" appended to response text (MEDIUM)

**Category**: Content  
**Severity**: MEDIUM  
**Repro**: Order query flow response includes trailing " action_listen" in message text
**Expected**: Clean response text  
**Actual**: `"...请告诉我你的订单号。 action_listen"`

**Evidence**: DOM inspection shows AI response text ends with " action_listen" which is the internal intent label leaking into user-facing text.

**Likely root cause**: `DialogueState.latest_action_name` or `TaskHandler` appending intent to response text.

**Files**: `ai/task/handler.py`, `ai/engine/dialogue_engine.py`

---

### ISSUE-006 — `sendMessage` returns wrong type (LOW)

**Category**: Functional  
**Severity**: LOW  
**Repro**: N/A (no user impact currently)  
**Expected**: `sendMessage` should return session ID string  
**Actual**: Returns a function `chunk => chunk && chunk.sessionId ? chunk.sessionId : sessionId`

**Evidence**: `useChat.js:107` — `return chunk => chunk && chunk.sessionId ...` creates a closure returning a function. The `chunk` variable from the for-loop is out of scope.

**Files**: `frontend/src/composables/useChat.js:107`

---

## API Test Results

| Endpoint | Result | Notes |
|----------|--------|-------|
| `/health` (8000) | OK | `{"status":"ok"}` |
| `/api/v1/me` | OK | Returns user profile (nickname, phone, email) |
| `/api/v1/me/member-account` | OK | Returns gold membership, 5849 points |
| `/api/v1/me/travelers` | OK | Returns traveler list |
| `/api/v1/orders` | OK | Returns order list with status/amount |
| `/api/v1/coupons` | OK | Returns available coupons |
| `/api/v1/hotels` | OK* | Requires areaId + checkIn/Out params |
| `/api/v1/scenic-spots` | OK* | Requires areaId param |
| `/api/v1/flights/search` | OK* | Requires departure/arrival date params |
| `/api/v1/refund-requests` | OK* | Returns properly for valid user states |
| `/api/v1/coupon-templates/available` | OK | Returns templates |
| `/health` (8001) | OK | `{"status":"ok"}` |
| `/api/v1/chat` (order query) | OK | Returns order details correctly |
| `/api/v1/chat` (hotel query) | OK | Starts hotel flow, asks for star pref |
| `/api/v1/chat` (flight query) | OK | Starts flight flow, asks for departure city |
| `/api/v1/chat` (chitchat) | **FAIL** | Returns generic error |
| `/api/v1/chat` (refund) | **FAIL** | Returns generic error |
| `/api/v1/chat` (scenic search) | **DEGRADED** | No results for Beijing |
| `/api/v1/chat/stream` | OK | SSE streaming works (data received) |
| `/api/v1/sessions` | OK | Lists 12 sessions |
| `/api/v1/sessions/{id}` (DELETE) | OK | 204 No Content |

---

## Frontend Test Results

| Feature | Result | Notes |
|---------|--------|-------|
| Session list loading | OK | Shows all sessions with timestamps |
| Session creation | OK | New session created via "新建会话" |
| Session deletion | OK | Session removed from list |
| Session history loading | OK | Full message history loads on click |
| Quick action buttons | OK | Send correct message text |
| Message input | OK | Text input sends message |
| SSE streaming display | **FAIL** | See ISSUE-001 |
| Responsive layout | OK | CSS breakpoints present for mobile |
| Console errors | OK | No JS errors |
| Welcome/empty state | OK | Shows welcome with quick actions |

---

## Fix Status

| Issue | Severity | Status | Commit |
|-------|----------|--------|--------|
| ISSUE-001 | HIGH | Deferred — needs investigation | — |
| ISSUE-002 | HIGH | Deferred — needs investigation | — |
| ISSUE-003 | HIGH | Deferred — needs investigation | — |
| ISSUE-004 | MEDIUM | Deferred | — |
| ISSUE-005 | MEDIUM | Deferred | — |
| ISSUE-006 | LOW | Deferred | — |

---

## Console Health

No console errors observed across all frontend tests. Clean bill of health for client-side JavaScript.

---

## Baseline

```json
{
  "date": "2026-05-08",
  "url": "http://localhost:5173",
  "healthScore": 80,
  "issues": [
    { "id": "ISSUE-001", "title": "SSE streaming not rendered in real-time", "severity": "HIGH", "category": "Functional" },
    { "id": "ISSUE-002", "title": "Chitchat handler crashes", "severity": "HIGH", "category": "Functional" },
    { "id": "ISSUE-003", "title": "Refund flow crashes", "severity": "HIGH", "category": "Functional" },
    { "id": "ISSUE-004", "title": "Beijing scenic search returns no results", "severity": "MEDIUM", "category": "Content" },
    { "id": "ISSUE-005", "title": "action_listen leaks into response text", "severity": "MEDIUM", "category": "Content" },
    { "id": "ISSUE-006", "title": "sendMessage returns wrong type", "severity": "LOW", "category": "Functional" }
  ],
  "categoryScores": { "console": 100, "links": 100, "visual": 90, "functional": 55, "ux": 60, "performance": 80, "content": 85, "accessibility": 90 }
}
```
