<script setup>
import { ref } from 'vue'

const emit = defineEmits(['login-success'])

const mode = ref('login')
const phone = ref('')
const password = ref('')
const nickname = ref('')
const error = ref('')
const isLoading = ref(false)

const API_BASE = '/api/v1/auth'

async function handleSubmit() {
  error.value = ''
  if (!phone.value || !password.value) {
    error.value = '请填写手机号和密码'
    return
  }
  isLoading.value = true
  try {
    const url = mode.value === 'login' ? `${API_BASE}/login` : `${API_BASE}/register`
    const body = { phone: phone.value, password: password.value }
    if (mode.value === 'register' && nickname.value) body.nickname = nickname.value
    const resp = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const data = await resp.json()
    if (!resp.ok) throw new Error(data.detail || '操作失败')
    localStorage.setItem('auth_token', data.token)
    localStorage.setItem('auth_user', JSON.stringify({
      userId: data.userId, phone: data.phone, nickname: data.nickname,
    }))
    emit('login-success', data)
  } catch (e) {
    error.value = e.message
  } finally {
    isLoading.value = false
  }
}

function switchMode(m) {
  mode.value = m
  error.value = ''
}
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <svg class="brand-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10" />
          <path d="M2 12h20M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z" />
        </svg>
        <h1>旅行客服</h1>
      </div>

      <div class="login-tabs">
        <button :class="{ active: mode === 'login' }" @click="switchMode('login')">登录</button>
        <button :class="{ active: mode === 'register' }" @click="switchMode('register')">注册</button>
      </div>

      <form class="login-form" @submit.prevent="handleSubmit">
        <div class="form-field">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2" ry="2" /><line x1="12" y1="18" x2="12.01" y2="18" /></svg>
          <input v-model="phone" type="tel" placeholder="手机号" maxlength="11" autocomplete="tel" />
        </div>

        <div class="form-field">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2" /><path d="M7 11V7a5 5 0 0110 0v4" /></svg>
          <input v-model="password" type="password" placeholder="密码（至少6位）" minlength="6" autocomplete="current-password" />
        </div>

        <div v-if="mode === 'register'" class="form-field">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>
          <input v-model="nickname" type="text" placeholder="昵称（选填）" maxlength="100" />
        </div>

        <p v-if="error" class="login-error" role="alert">{{ error }}</p>

        <button type="submit" class="login-btn" :disabled="isLoading">
          <span v-if="isLoading" class="spinner" />
          <span v-else>{{ mode === 'login' ? '登录' : '注册' }}</span>
        </button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-canvas);
  padding: var(--space-base);
}
.login-card {
  width: 100%;
  max-width: 400px;
  background: var(--color-surface-card);
  border: 1px solid var(--color-hairline);
  border-radius: var(--radius-lg);
  padding: var(--space-xl) var(--space-lg);
}
.login-brand {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-bottom: var(--space-lg);
}
.brand-icon { width: 28px; height: 28px; color: var(--color-primary); }
.login-brand h1 {
  font-size: var(--text-title-md);
  font-weight: var(--weight-semibold);
  color: var(--color-ink);
}
.login-tabs {
  display: flex;
  background: var(--color-canvas-soft);
  border-radius: var(--radius-sm);
  padding: 3px;
  margin-bottom: var(--space-lg);
}
.login-tabs button {
  flex: 1;
  height: 36px;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--color-muted);
  font-size: var(--text-body-sm);
  font-weight: var(--weight-medium);
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
.login-tabs button.active {
  background: var(--color-surface-card);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(0,0,0,0.06);
}
.login-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}
.form-field {
  display: flex;
  align-items: center;
  gap: var(--space-xs);
  height: 44px;
  padding: 0 var(--space-sm);
  border: 1px solid var(--color-hairline);
  border-radius: var(--radius-sm);
  background: var(--color-canvas-soft);
  transition: border-color 0.15s;
}
.form-field:focus-within { border-color: var(--color-primary); }
.form-field svg { width: 18px; height: 18px; color: var(--color-muted); flex-shrink: 0; }
.form-field input {
  flex: 1;
  min-width: 0;
  height: 100%;
  background: transparent;
  color: var(--color-ink);
  font-size: var(--text-body-sm);
}
.form-field input::placeholder { color: var(--color-muted-soft); }
.login-error {
  margin: 0;
  color: var(--color-error);
  font-size: var(--text-caption);
  text-align: center;
}
.login-btn {
  height: 44px;
  border-radius: var(--radius-sm);
  background: var(--color-primary);
  color: var(--color-on-primary);
  font-size: var(--text-body-sm);
  font-weight: var(--weight-medium);
  cursor: pointer;
  transition: background 0.15s;
  display: flex;
  align-items: center;
  justify-content: center;
}
.login-btn:hover { background: var(--color-primary-active); }
.login-btn:disabled { opacity: 0.6; cursor: not-allowed; }
.spinner {
  width: 18px; height: 18px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
