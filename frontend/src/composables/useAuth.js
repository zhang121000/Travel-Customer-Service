import { ref, computed } from 'vue'

const API_BASE = '/api/v1/auth'

const token = ref('')
const user = ref(null)

async function parseBody(resp) {
  const text = await resp.text()
  try { return JSON.parse(text) }
  catch { return { detail: text.substring(0, 200) || `服务器错误 (${resp.status})` } }
}

export function useAuth() {
  const isLoggedIn = computed(() => !!token.value)

  function authHeaders() {
    const h = { 'Content-Type': 'application/json' }
    if (token.value) h['Authorization'] = `Bearer ${token.value}`
    return h
  }

  async function login(phone, password) {
    const resp = await fetch(`${API_BASE}/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone, password }),
    })
    const data = await parseBody(resp)
    if (!resp.ok) throw new Error(data.detail || '登录失败')
    token.value = data.token
    user.value = { userId: data.userId, phone: data.phone, nickname: data.nickname }
    localStorage.setItem('auth_token', data.token)
    localStorage.setItem('auth_user', JSON.stringify(user.value))
    return data
  }

  async function register(phone, password, nickname) {
    const resp = await fetch(`${API_BASE}/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone, password, nickname: nickname || undefined }),
    })
    const data = await parseBody(resp)
    if (!resp.ok) throw new Error(data.detail || '注册失败')
    token.value = data.token
    user.value = { userId: data.userId, phone: data.phone, nickname: data.nickname }
    localStorage.setItem('auth_token', data.token)
    localStorage.setItem('auth_user', JSON.stringify(user.value))
    return data
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('auth_token')
    localStorage.removeItem('auth_user')
  }

  function restoreSession() {
    const saved = localStorage.getItem('auth_token')
    const savedUser = localStorage.getItem('auth_user')
    if (saved && savedUser) {
      token.value = saved
      user.value = JSON.parse(savedUser)
    }
  }

  return { token, user, isLoggedIn, authHeaders, login, register, logout, restoreSession }
}
