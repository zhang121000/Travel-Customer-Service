<script setup>
import { ref, watch, onMounted } from 'vue'
import { useAuth } from './composables/useAuth.js'
import { useChat } from './composables/useChat.js'
import { useSessions } from './composables/useSessions.js'
import ChatSidebar from './components/ChatSidebar.vue'
import ChatView from './components/ChatView.vue'
import LoginPage from './components/LoginPage.vue'

const { token, user, isLoggedIn, restoreSession, logout: authLogout } = useAuth()

const sessionId = ref('')
const isDeleting = ref(false)

const { messages, isSending, error: chatError, clearMessages, fetchMessages, sendMessage } = useChat()
const { sessions, isLoading: sessionsLoading, error: sessionsError, fetchSessions, createSession, deleteSession, renameSession } = useSessions()

const errorMessage = ref('')

async function selectSession(sid) {
  sessionId.value = sid
  await fetchMessages(sid, token.value)
  errorMessage.value = chatError.value || ''
}

async function handleNewSession() {
  errorMessage.value = ''
  const created = await createSession(token.value)
  if (created) {
    sessionId.value = created.sessionId
    clearMessages()
  }
}

async function handleDeleteSession(sid) {
  if (!window.confirm('确定要删除此会话吗？')) return
  isDeleting.value = true
  const ok = await deleteSession(sid, token.value)
  isDeleting.value = false
  if (ok && sessionId.value === sid) {
    sessionId.value = ''
    clearMessages()
  }
  errorMessage.value = sessionsError.value || ''
}

async function handleRenameSession(session, title) {
  await renameSession(session, token.value, title)
  errorMessage.value = sessionsError.value || ''
}

async function handleSend(text) {
  errorMessage.value = ''
  const newSid = await sendMessage(text, token.value, sessionId.value)
  errorMessage.value = chatError.value || ''
  if (newSid && newSid !== sessionId.value) {
    sessionId.value = newSid
  }
  if (!sessionId.value) {
    await fetchSessions(token.value)
  }
}

function handleQuickAction(text) {
  handleSend(text)
}

function handleLogout() {
  authLogout()
  sessionId.value = ''
  clearMessages()
  sessions.value = []
}

function handleLoginSuccess() {
  fetchSessions(token.value)
}

watch(sessionsError, (v) => { if (v) errorMessage.value = v })
watch(chatError, (v) => { if (v) errorMessage.value = v })

onMounted(() => {
  restoreSession()
  if (isLoggedIn.value) {
    fetchSessions(token.value)
  }
})
</script>

<template>
  <div class="app-shell">
    <LoginPage v-if="!isLoggedIn" @login-success="handleLoginSuccess" />
    <div v-else class="workspace">
      <ChatSidebar
        :sessions="sessions"
        :active-session-id="sessionId"
        :user="user"
        :is-loading="sessionsLoading"
        :error="sessionsError"
        :is-deleting="isDeleting"
        @select-session="selectSession"
        @new-session="handleNewSession"
        @delete-session="handleDeleteSession"
        @rename-session="handleRenameSession"
        @logout="handleLogout"
      />
      <ChatView
        :messages="messages"
        :is-sending="isSending"
        :error="errorMessage"
        @send="handleSend"
        @quick-action="handleQuickAction"
      />
    </div>
  </div>
</template>

<style>
@import './styles/tokens.css';

* { box-sizing: border-box; margin: 0; }

body {
  font-family: var(--font-sans);
  font-weight: var(--weight-normal);
  background: var(--color-canvas);
  color: var(--color-ink);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

button, input {
  font: inherit;
  border: none;
  outline: none;
}

#app { min-height: 100vh; }

.app-shell {
  min-height: 100vh;
  padding: var(--space-base);
  background: var(--color-canvas);
}

.workspace {
  width: min(1440px, 100%);
  margin: 0 auto;
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: var(--space-base);
  height: calc(100vh - 32px);
}

/* Responsive */
@media (max-width: 1024px) {
  .workspace { grid-template-columns: 260px minmax(0, 1fr); }
}

@media (max-width: 768px) {
  .app-shell { padding: 0; }
  .workspace {
    grid-template-columns: 1fr;
    grid-template-rows: auto 1fr;
    height: 100vh;
    gap: 0;
  }
  .chat-card { border-radius: 0; border: none; }
  .sidebar { border-radius: 0; border: none; max-height: 200px; }
  .sidebar-list { flex-direction: row; overflow-x: auto; overflow-y: hidden; padding: var(--space-xs) var(--space-sm); gap: var(--space-xs); }
  .session-card { flex-shrink: 0; min-width: 160px; }
  .message { max-width: 90%; }
  .quick-actions { flex-direction: column; align-items: stretch; }
}

@media (max-width: 480px) {
  .chat-header { padding: var(--space-base) 18px; }
  .chat-header h1 { font-size: 18px; }
}

/* Accessibility */
:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
</style>
