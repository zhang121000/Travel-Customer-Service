import { ref } from 'vue'

const API_BASE = '/api/v1'
const API_KEY = 'changeme-dev-key'

function headers() {
  const h = { 'Content-Type': 'application/json' }
  if (API_KEY) h['X-API-Key'] = API_KEY
  return h
}

export function useSessions() {
  const sessions = ref([])
  const isLoading = ref(false)
  const error = ref('')

  async function fetchSessions(userId) {
    if (!userId || userId <= 0) { sessions.value = []; return }
    isLoading.value = true
    error.value = ''
    try {
      const resp = await fetch(`${API_BASE}/sessions?userId=${userId}&pageSize=50`, { headers: headers() })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.detail || '加载会话列表失败')
      sessions.value = Array.isArray(data.list) ? data.list : []
    } catch (e) {
      error.value = e.message || '加载会话列表失败'
    } finally {
      isLoading.value = false
    }
  }

  async function createSession(userId) {
    try {
      const resp = await fetch(`${API_BASE}/sessions?userId=${userId}`, {
        method: 'POST', headers: headers(),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.detail || '创建会话失败')
      sessions.value.unshift(data)
      return data
    } catch (e) {
      error.value = e.message || '创建会话失败'
      return null
    }
  }

  async function deleteSession(sessionId, userId) {
    try {
      const resp = await fetch(`${API_BASE}/sessions/${sessionId}?userId=${userId}`, {
        method: 'DELETE', headers: headers(),
      })
      if (!resp.ok) {
        const data = await resp.json().catch(() => ({}))
        throw new Error(data.detail || '删除失败')
      }
      sessions.value = sessions.value.filter(s => s.sessionId !== sessionId)
      return true
    } catch (e) {
      error.value = e.message || '删除失败'
      return false
    }
  }

  async function renameSession(session, userId, title) {
    try {
      const resp = await fetch(`${API_BASE}/sessions/${session.sessionId}?userId=${userId}`, {
        method: 'PATCH', headers: headers(),
        body: JSON.stringify({ title }),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.detail || '重命名失败')
      session.title = data.title
      session.updatedAt = data.updatedAt
      return true
    } catch (e) {
      error.value = e.message || '重命名失败'
      return false
    }
  }

  return { sessions, isLoading, error, fetchSessions, createSession, deleteSession, renameSession }
}
