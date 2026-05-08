import { ref, nextTick } from 'vue'

const API_BASE = '/api/v1'
const API_KEY = 'changeme-dev-key'

function headers(token) {
  const h = { 'Content-Type': 'application/json' }
  if (API_KEY) h['X-API-Key'] = API_KEY
  if (token) h['Authorization'] = `Bearer ${token}`
  return h
}

async function parseBody(resp) {
  const text = await resp.text()
  try { return JSON.parse(text) }
  catch { return { detail: text.substring(0, 200) || `服务器错误 (${resp.status})` } }
}

export function useChat() {
  const messages = ref([])
  const isSending = ref(false)
  const error = ref('')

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

  function clearMessages() {
    messages.value = []
    error.value = ''
  }

  async function fetchMessages(sessionId, token) {
    if (!sessionId) { messages.value = []; return }
    try {
      const resp = await fetch(
        `${API_BASE}/sessions/${sessionId}/messages?pageSize=200`,
        { headers: headers(token) },
      )
      const data = await parseBody(resp)
      if (!resp.ok) throw new Error(data.detail || '加载消息失败')
      const list = Array.isArray(data.list) ? data.list : []
      messages.value = list.map(m => ({
        ...createBaseMessage(m.role),
        type: 'text',
        text: m.content,
        meta: m.metadata || null,
      }))
    } catch (e) {
      error.value = e.message || '加载消息失败'
    }
  }

  async function sendMessage(text, token, sessionId) {
    if (!text || isSending.value) return
    error.value = ''
    appendUserText(text)
    isSending.value = true

    try {
      const resp = await fetch(`${API_BASE}/chat/stream`, {
        method: 'POST',
        headers: headers(token),
        body: JSON.stringify({
          sessionId: sessionId || null,
          message: text,
        }),
      })
      if (!resp.ok) {
        const err = await parseBody(resp)
        throw new Error(err.detail || `请求失败 (${resp.status})`)
      }

      const botMsg = appendBotStreaming()
      const msgId = botMsg.id
      let newSessionId = sessionId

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
            if (chunk.sessionId) newSessionId = chunk.sessionId
            if (chunk.content) {
              const msg = messages.value.find(m => m.id === msgId)
              if (msg) msg.text += chunk.content
            }
            if (chunk.done) break
          } catch { /* skip malformed */ }
        }
      }

      const msg = messages.value.find(m => m.id === msgId)
      if (msg) {
        msg.streaming = false
        if (newSessionId) msg.meta = { sessionId: newSessionId }
      }

      return newSessionId || sessionId
    } catch (e) {
      error.value = e.message || '发送失败'
      return null
    } finally {
      isSending.value = false
    }
  }

  return {
    messages, isSending, error,
    clearMessages, fetchMessages, sendMessage,
  }
}
