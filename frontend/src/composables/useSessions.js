import { ref } from 'vue'
import { authHeaders, parseBody } from '../utils/http.js'

const API_BASE = '/api/v1'

export function useSessions() {
  const sessions = ref([])
  const isLoading = ref(false)
  const error = ref('')

  async function fetchSessions(token) {
    isLoading.value = true
    error.value = ''
    try {
      const resp = await fetch(`${API_BASE}/sessions?pageSize=50`, { headers: authHeaders(token) })
      const data = await parseBody(resp)
      if (!resp.ok) throw new Error(data.detail || '加载会话列表失败')
      sessions.value = Array.isArray(data.list) ? data.list : []
    } catch (e) {
      error.value = e.message || '加载会话列表失败'
    } finally {
      isLoading.value = false
    }
  }

  async function createSession(token) {
    try {
      const resp = await fetch(`${API_BASE}/sessions`, {
        method: 'POST', headers: authHeaders(token),
      })
      const data = await parseBody(resp)
      if (!resp.ok) throw new Error(data.detail || '创建会话失败')
      sessions.value.unshift(data)
      return data
    } catch (e) {
      error.value = e.message || '创建会话失败'
      return null
    }
  }

  async function deleteSession(sessionId, token) {
    try {
      const resp = await fetch(`${API_BASE}/sessions/${sessionId}`, {
        method: 'DELETE', headers: authHeaders(token),
      })
      if (!resp.ok) {
        const data = await parseBody(resp)
        throw new Error(data.detail || '删除失败')
      }
      sessions.value = sessions.value.filter(s => s.sessionId !== sessionId)
      return true
    } catch (e) {
      error.value = e.message || '删除失败'
      return false
    }
  }

  async function renameSession(session, token, title) {
    try {
      const resp = await fetch(`${API_BASE}/sessions/${session.sessionId}`, {
        method: 'PATCH', headers: authHeaders(token),
        body: JSON.stringify({ title }),
      })
      const data = await parseBody(resp)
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
