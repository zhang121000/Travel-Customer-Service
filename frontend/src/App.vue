<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'

const userId = ref(1)
const sessionId = ref('')
const draftMessage = ref('')
const isSending = ref(false)
const errorMessage = ref('')
const messages = ref([])
const messagesContainer = ref(null)

const sessions = ref([])
const isLoadingSessions = ref(false)
const sessionsError = ref('')

const API_BASE = '/api/v1'
const API_KEY = 'changeme-dev-key'

function headers() {
  const h = { 'Content-Type': 'application/json' }
  if (API_KEY) h['X-API-Key'] = API_KEY
  return h
}

function createBaseMessage(role) {
  return { id: crypto.randomUUID(), role }
}

function appendUserText(text) {
  messages.value.push({ ...createBaseMessage('user'), type: 'text', text })
}

function appendBotText(text, meta) {
  messages.value.push({ ...createBaseMessage('assistant'), type: 'text', text, meta })
}

function appendBotStreaming() {
  const msg = { ...createBaseMessage('assistant'), type: 'text', text: '', meta: null, streaming: true }
  messages.value.push(msg)
  return msg
}

async function scrollToBottom() {
  await nextTick()
  const c = messagesContainer.value
  if (c) c.scrollTop = c.scrollHeight
}

watch(() => messages.value.length, () => scrollToBottom())

function resetConversation() {
  messages.value = []
  errorMessage.value = ''
}

async function fetchSessions() {
  const uid = userId.value
  if (!uid || uid <= 0) { sessions.value = []; return }
  isLoadingSessions.value = true
  sessionsError.value = ''
  try {
    const resp = await fetch(`${API_BASE}/sessions?userId=${uid}&pageSize=50`, { headers: headers() })
    const data = await resp.json()
    if (!resp.ok) throw new Error(data.detail || '加载会话列表失败')
    sessions.value = Array.isArray(data.list) ? data.list : []
  } catch (e) {
    sessionsError.value = e.message || '加载会话列表失败'
  } finally {
    isLoadingSessions.value = false
  }
}

async function fetchMessages(sid) {
  if (!sid) { messages.value = []; return }
  try {
    const resp = await fetch(`${API_BASE}/sessions/${sid}/messages?userId=${userId.value}&pageSize=200`, { headers: headers() })
    const data = await resp.json()
    if (!resp.ok) throw new Error(data.detail || '加载消息失败')
    const list = Array.isArray(data.list) ? data.list : []
    messages.value = list.map(m => ({
      ...createBaseMessage(m.role),
      type: 'text',
      text: m.content,
      meta: m.metadata || null,
    }))
  } catch (e) {
    errorMessage.value = e.message || '加载消息失败'
  }
}

async function selectSession(sid) {
  sessionId.value = sid
  await fetchMessages(sid)
}

function newSession() {
  sessionId.value = ''
  messages.value = []
  errorMessage.value = ''
}

async function sendTextMessage() {
  const text = draftMessage.value.trim()
  if (!text || isSending.value) return
  if (!userId.value || userId.value <= 0) {
    errorMessage.value = '请先输入有效的用户ID'
    return
  }
  draftMessage.value = ''
  errorMessage.value = ''
  appendUserText(text)
  await scrollToBottom()

  isSending.value = true
  try {
    const resp = await fetch(`${API_BASE}/chat/stream`, {
      method: 'POST',
      headers: headers(),
      body: JSON.stringify({
        sessionId: sessionId.value || null,
        userId: userId.value,
        message: text,
      }),
    })
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}))
      throw new Error(err.detail || '请求失败')
    }

    const botMsg = appendBotStreaming()
    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        try {
          const chunk = JSON.parse(line.slice(6))
          if (chunk.sessionId && !sessionId.value) {
            sessionId.value = chunk.sessionId
          }
          if (chunk.content) {
            botMsg.text += chunk.content
            await scrollToBottom()
          }
          if (chunk.done) break
        } catch { /* skip malformed */ }
      }
    }
    botMsg.streaming = false
    await fetchSessions()
  } catch (e) {
    errorMessage.value = e.message || '发送失败'
  } finally {
    isSending.value = false
  }
}

function handleKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendTextMessage()
  }
}

function formatTime(dt) {
  if (!dt) return ''
  const s = String(dt)
  return s.length > 16 ? s.slice(0, 16) : s
}

function sessionTitle(s) {
  if (s.title && s.title.length > 0) return s.title
  return s.sessionId
}

onMounted(async () => {
  if (userId.value > 0) await fetchSessions()
})

watch(() => userId.value, async (v) => {
  if (v > 0) {
    sessionId.value = ''
    messages.value = []
    await fetchSessions()
  } else {
    sessions.value = []
    messages.value = []
  }
})
</script>

<template>
  <div class="app-shell">
    <div class="workspace">
      <div class="chat-card">
        <header class="chat-header">
          <div>
            <h1>旅游智能客服</h1>
            <p>行程规划 / 订单查询 / 退款申请 / 投诉建议</p>
          </div>
        </header>

        <section class="controls">
          <label class="field">
            <span>用户 ID</span>
            <div class="field-row">
              <input v-model.number="userId" type="number" min="1" placeholder="1" />
              <button type="button" class="secondary-button" @click="newSession">
                新会话
              </button>
            </div>
          </label>
        </section>

        <section ref="messagesContainer" class="messages">
          <div v-if="messages.length === 0" class="empty-state">
            可以试试发送：<code>你好</code>、<code>查询订单</code>、<code>我要退款</code>、
            <code>北京有什么好玩的</code>、<code>帮我订机票</code>
          </div>

          <article
            v-for="msg in messages"
            :key="msg.id"
            class="message"
            :class="msg.role"
          >
            <div class="meta">
              {{ msg.role === 'user' ? '你' : '智能客服' }}
            </div>
            <div class="bubble" :class="{ streaming: msg.streaming }">
              <p>{{ msg.text }}<span v-if="msg.streaming" class="cursor">|</span></p>
              <div v-if="msg.meta && msg.meta.intent" class="meta-tags">
                <span class="tag">意图: {{ msg.meta.intent }}</span>
                <span v-if="msg.meta.sub_intent" class="tag">子意图: {{ msg.meta.sub_intent }}</span>
              </div>
            </div>
          </article>
        </section>

        <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>

        <form class="composer" @submit.prevent="sendTextMessage">
          <input
            v-model="draftMessage"
            type="text"
            placeholder="请输入您的问题..."
            :disabled="isSending"
            @keydown="handleKeydown"
          />
          <button type="submit" :disabled="isSending || !draftMessage.trim()">
            {{ isSending ? '发送中...' : '发送' }}
          </button>
        </form>
      </div>

      <aside class="sidebar">
        <div class="sidebar-header">
          <h2>会话列表</h2>
        </div>

        <p v-if="sessionsError" class="sidebar-error">{{ sessionsError }}</p>

        <div class="sidebar-list">
          <div v-if="isLoadingSessions" class="sidebar-empty">加载中...</div>
          <div v-else-if="sessions.length === 0" class="sidebar-empty">
            暂无会话，发送消息自动创建
          </div>

          <article
            v-for="s in sessions"
            :key="s.sessionId"
            class="sidebar-card"
            :class="{ active: s.sessionId === sessionId }"
            @click="selectSession(s.sessionId)"
          >
            <div class="card-top">
              <div class="card-title">{{ sessionTitle(s) }}</div>
            </div>
            <div class="card-meta">{{ formatTime(s.updatedAt) }}</div>
          </article>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
:global(*) {
  box-sizing: border-box;
}

:global(body) {
  margin: 0;
  font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  background: linear-gradient(180deg, #eef4ff 0%, #e6edf8 100%);
  color: #142033;
}

:global(button),
:global(input) {
  font: inherit;
}

#app {
  min-height: 100vh;
}

.app-shell {
  min-height: 100vh;
  padding: 24px;
  background:
    radial-gradient(circle at top left, rgba(28, 100, 242, 0.12), transparent 30%),
    radial-gradient(circle at bottom right, rgba(14, 165, 140, 0.12), transparent 28%),
    linear-gradient(180deg, #edf3fb 0%, #e7eef8 100%);
}

.workspace {
  width: min(1760px, 100%);
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 20px;
}

.chat-card,
.sidebar {
  min-height: calc(100vh - 48px);
  height: calc(100vh - 48px);
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(14px);
  border: 1px solid rgba(148, 163, 184, 0.28);
  border-radius: 24px;
  overflow: hidden;
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.08);
}

.chat-card {
  display: flex;
  flex-direction: column;
}

.chat-header,
.sidebar-header {
  padding: 24px 24px 16px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.2);
}

.chat-header {
  display: flex;
  justify-content: space-between;
  gap: 20px;
}

.chat-header h1,
.sidebar-header h2 {
  margin: 0;
  font-size: 28px;
  line-height: 1.2;
  letter-spacing: -0.02em;
}

.sidebar-header h2 {
  font-size: 22px;
}

.chat-header p {
  margin: 10px 0 0;
  color: #52627a;
  font-size: 14px;
}

.controls {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
  padding: 16px 24px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.18);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field span {
  color: #4f5f77;
  font-size: 14px;
}

.field-row {
  display: flex;
  gap: 12px;
}

.field input,
.composer input {
  width: 100%;
  min-width: 0;
  min-height: 46px;
  padding: 11px 14px;
  border: 1px solid rgba(148, 163, 184, 0.4);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.86);
  color: #142033;
  font-size: 15px;
  line-height: 1.4;
}

.messages {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.empty-state,
.sidebar-empty {
  margin: auto;
  max-width: 420px;
  color: #61718a;
  text-align: center;
  line-height: 1.7;
}

.message {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-width: min(78%, 720px);
}

.message.user {
  align-self: flex-end;
}

.message.assistant {
  align-self: flex-start;
}

.meta {
  font-size: 13px;
  color: #71829a;
}

.bubble {
  padding: 15px 17px;
  border-radius: 20px;
  border: 1px solid rgba(148, 163, 184, 0.2);
}

.message.user .bubble {
  background: linear-gradient(135deg, #1d4ed8, #2563eb);
  border-color: transparent;
  color: #eff6ff;
  box-shadow: 0 12px 30px rgba(37, 99, 235, 0.22);
}

.message.assistant .bubble {
  background: rgba(255, 255, 255, 0.94);
  color: #1b2a40;
}

.bubble.streaming {
  border-color: rgba(14, 165, 140, 0.3);
}

.bubble p {
  margin: 0;
  font-size: 15px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.cursor {
  animation: blink 0.8s step-end infinite;
  color: #0ea5a3;
  font-weight: 700;
}

@keyframes blink {
  50% { opacity: 0; }
}

.meta-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.tag {
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(14, 165, 140, 0.1);
  color: #0f766e;
  font-size: 12px;
  line-height: 1.4;
}

.secondary-button {
  min-height: 40px;
  padding: 9px 14px;
  border: 1px solid rgba(148, 163, 184, 0.36);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.88);
  color: #1b2a40;
  cursor: pointer;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.2;
  transition:
    transform 0.16s ease,
    box-shadow 0.16s ease,
    background 0.16s ease;
}

.secondary-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
}

.secondary-button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.error-message {
  margin: 0;
  padding: 0 24px 14px;
  color: #c2410c;
}

.composer {
  flex-shrink: 0;
  display: flex;
  align-items: stretch;
  gap: 12px;
  padding: 16px 24px 24px;
  border-top: 1px solid rgba(148, 163, 184, 0.18);
  background: rgba(255, 255, 255, 0.72);
}

.composer button {
  min-width: 96px;
  min-height: 46px;
  padding: 9px 18px;
  border: none;
  border-radius: 14px;
  background: linear-gradient(135deg, #0f766e, #0ea5a3);
  color: #f0fdfa;
  cursor: pointer;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.2;
  box-shadow: 0 14px 28px rgba(13, 148, 136, 0.2);
  transition:
    transform 0.16s ease,
    box-shadow 0.16s ease;
}

.composer button:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(13, 148, 136, 0.3);
}

.composer button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

.sidebar {
  display: flex;
  flex-direction: column;
}

.sidebar-error {
  margin: 0;
  padding: 0 24px 14px;
  color: #c2410c;
}

.sidebar-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 24px 24px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sidebar-card {
  padding: 14px 16px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.76);
  display: flex;
  flex-direction: column;
  gap: 6px;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background 0.16s ease,
    box-shadow 0.16s ease;
}

.sidebar-card:hover {
  border-color: rgba(28, 100, 242, 0.3);
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
}

.sidebar-card.active {
  border-color: rgba(28, 100, 242, 0.5);
  background: rgba(28, 100, 242, 0.06);
  box-shadow: 0 4px 16px rgba(37, 99, 235, 0.1);
}

.card-top {
  display: flex;
  gap: 12px;
  justify-content: space-between;
  align-items: flex-start;
}

.card-title {
  font-size: 14px;
  line-height: 1.5;
  color: #18283f;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-meta {
  font-size: 12px;
  color: #607189;
}

@media (max-width: 1180px) {
  .workspace {
    grid-template-columns: 1fr;
  }

  .chat-header {
    flex-direction: column;
  }

  .sidebar {
    min-height: auto;
    height: auto;
    max-height: 400px;
  }
}

@media (max-width: 720px) {
  .app-shell {
    padding: 0;
  }

  .workspace {
    gap: 0;
  }

  .chat-card,
  .sidebar {
    min-height: auto;
    height: auto;
    border-radius: 0;
    border-left: none;
    border-right: none;
  }

  .chat-card {
    min-height: 100vh;
  }

  .message {
    max-width: 100%;
  }

  .composer,
  .field-row {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
