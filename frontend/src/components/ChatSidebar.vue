<script setup>
import { ref } from 'vue'

const props = defineProps({
  sessions: { type: Array, default: () => [] },
  activeSessionId: { type: String, default: '' },
  userId: { type: Number, default: 1 },
  isLoading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  isDeleting: { type: Boolean, default: false },
})

const emit = defineEmits([
  'select-session', 'new-session', 'delete-session',
  'rename-session', 'update:userId',
])

const renamingId = ref(null)
const renameValue = ref('')

function startRename(session) {
  renamingId.value = session.sessionId
  renameValue.value = session.title || ''
}

async function commitRename(session) {
  const title = renameValue.value.trim()
  renamingId.value = null
  if (!title || title === session.title) return
  emit('rename-session', session, title)
}

function relativeTime(dt) {
  if (!dt) return ''
  const now = Date.now()
  const d = new Date(String(dt).replace(' ', 'T')).getTime()
  if (isNaN(d)) return String(dt).slice(0, 16)
  const diff = now - d
  if (diff < 60 * 1000) return '刚刚'
  if (diff < 60 * 60 * 1000) return `${Math.floor(diff / 60000)}分钟前`
  if (diff < 24 * 60 * 60 * 1000) return `${Math.floor(diff / 3600000)}小时前`
  if (diff < 7 * 24 * 60 * 60 * 1000) return `${Math.floor(diff / 86400000)}天前`
  return String(dt).slice(0, 10)
}

function sessionTitle(s) {
  if (s.title && s.title.length > 0) return s.title
  return '会话 ' + s.sessionId.slice(0, 8)
}
</script>

<template>
  <aside class="sidebar" role="complementary" aria-label="会话列表">
    <div class="sidebar-header">
      <div class="sidebar-brand">
        <svg class="brand-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10" />
          <path d="M2 12h20M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z" />
        </svg>
        <h2>会话列表</h2>
      </div>
      <button class="icon-btn" title="新会话" aria-label="新建会话" @click="emit('new-session')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" /></svg>
      </button>
    </div>

    <div class="sidebar-user">
      <label class="user-label">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>
        <span>用户</span>
      </label>
      <input
        :value="userId"
        type="number"
        min="1"
        placeholder="ID"
        class="user-input"
        aria-label="用户ID"
        @input="emit('update:userId', Number(($event.target).value))"
      />
    </div>

    <p v-if="error" class="sidebar-error" role="alert">{{ error }}</p>

    <div class="sidebar-list" role="list">
      <div v-if="isLoading" class="sidebar-empty">
        <div class="loading-dots"><span /><span /><span /></div>
        <span>加载中</span>
      </div>
      <div v-else-if="sessions.length === 0" class="sidebar-empty">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" /></svg>
        <span>暂无会话</span>
        <span class="sidebar-empty-hint">发送消息自动创建</span>
      </div>

      <article
        v-for="s in sessions"
        :key="s.sessionId"
        class="session-card"
        :class="{ active: s.sessionId === activeSessionId }"
        role="listitem"
        tabindex="0"
        :aria-selected="s.sessionId === activeSessionId"
        @click="emit('select-session', s.sessionId)"
        @keydown.enter="emit('select-session', s.sessionId)"
        @dblclick="startRename(s)"
      >
        <div class="session-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" /></svg>
        </div>
        <div class="session-info">
          <div v-if="renamingId === s.sessionId" class="session-title">
            <input
              v-model="renameValue"
              class="rename-input"
              @keydown.enter="commitRename(s)"
              @keydown.escape="renamingId = null"
              @blur="commitRename(s)"
              @click.stop
              autofocus
            />
          </div>
          <div v-else class="session-title">{{ sessionTitle(s) }}</div>
          <div class="session-time">{{ relativeTime(s.updatedAt) }}</div>
        </div>
        <button
          class="session-delete-btn"
          title="删除会话"
          aria-label="删除会话"
          :disabled="isDeleting"
          @click.stop="emit('delete-session', s.sessionId)"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>
        </button>
      </article>
    </div>
  </aside>
</template>

<style scoped>
.sidebar {
  display: flex; flex-direction: column;
  background: var(--color-surface-card);
  border: 1px solid var(--color-hairline);
  border-radius: var(--radius-lg);
  overflow: hidden;
}
.sidebar-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: var(--space-md) var(--space-md) var(--space-base);
  border-bottom: 1px solid var(--color-hairline);
}
.sidebar-brand { display: flex; align-items: center; gap: 10px; }
.brand-icon { width: 22px; height: 22px; color: var(--color-primary); }
.sidebar-header h2 {
  font-size: var(--text-title-sm); font-weight: var(--weight-semibold);
  color: var(--color-ink); letter-spacing: -0.01em;
}
.icon-btn {
  width: 34px; height: 34px; display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius-sm); background: transparent; color: var(--color-muted);
  cursor: pointer; transition: background 0.15s, color 0.15s;
}
.icon-btn:hover { background: var(--color-canvas-soft); color: var(--color-ink); }
.icon-btn svg { width: 18px; height: 18px; }
.sidebar-user {
  display: flex; align-items: center; gap: 10px;
  padding: 14px var(--space-md); border-bottom: 1px solid var(--color-hairline);
}
.user-label { display: flex; align-items: center; gap: 6px; color: var(--color-muted); font-size: var(--text-caption); flex-shrink: 0; }
.user-label svg { width: 16px; height: 16px; }
.user-input {
  width: 100%; min-width: 0; height: 34px; padding: 0 var(--space-sm);
  border: 1px solid var(--color-hairline); border-radius: var(--radius-sm);
  background: var(--color-canvas-soft); color: var(--color-ink);
  font-size: var(--text-body-sm); transition: border-color 0.15s;
}
.user-input:focus { border-color: var(--color-primary); }
.sidebar-list {
  flex: 1; min-height: 0; overflow-y: auto; padding: var(--space-sm);
  display: flex; flex-direction: column; gap: 4px;
}
.sidebar-list::-webkit-scrollbar { width: 4px; }
.sidebar-list::-webkit-scrollbar-thumb { background: var(--color-hairline); border-radius: 4px; }
.sidebar-empty {
  margin: auto; display: flex; flex-direction: column; align-items: center;
  gap: var(--space-xs); color: var(--color-muted); text-align: center; padding: var(--space-xl) var(--space-base);
}
.sidebar-empty svg { width: 32px; height: 32px; opacity: 0.4; }
.sidebar-empty-hint { font-size: 12px; opacity: 0.7; }
.sidebar-error { margin: 0; padding: 10px var(--space-md); color: var(--color-error); font-size: var(--text-caption); }
.session-card {
  display: flex; align-items: center; gap: var(--space-sm); padding: var(--space-sm) 14px;
  border-radius: var(--radius-lg); cursor: pointer; transition: background 0.12s;
  border: 1px solid transparent; position: relative;
}
.session-card:hover { background: var(--color-canvas-soft); }
.session-card:focus-visible { outline: 2px solid var(--color-primary); outline-offset: -2px; }
.session-card.active { background: rgba(245, 78, 0, 0.06); border-color: rgba(245, 78, 0, 0.12); }
.session-icon {
  width: 36px; height: 36px; display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius-sm); background: var(--color-canvas-soft); color: var(--color-muted); flex-shrink: 0;
}
.session-card.active .session-icon { background: rgba(245, 78, 0, 0.1); color: var(--color-primary); }
.session-icon svg { width: 18px; height: 18px; }
.session-info { flex: 1; min-width: 0; }
.session-title {
  font-size: var(--text-body-sm); font-weight: var(--weight-medium);
  color: var(--color-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: var(--leading-normal);
}
.session-time { font-size: 12px; color: var(--color-muted); margin-top: 2px; }
.session-delete-btn {
  position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
  width: 24px; height: 24px; display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius-xs); background: transparent; color: var(--color-muted);
  cursor: pointer; opacity: 0; transition: opacity 0.12s, background 0.12s, color 0.12s;
}
.session-card:hover .session-delete-btn { opacity: 1; }
.session-delete-btn:hover { background: rgba(207, 45, 86, 0.1); color: var(--color-error); }
.session-delete-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.session-delete-btn svg { width: 14px; height: 14px; pointer-events: none; }
.rename-input {
  width: 100%; padding: 2px 6px; border: 1px solid var(--color-primary);
  border-radius: var(--radius-xs); background: var(--color-surface-card);
  color: var(--color-ink); font-size: var(--text-body-sm); font-weight: var(--weight-medium); outline: none;
}
.loading-dots { display: flex; gap: 4px; }
.loading-dots span {
  width: 5px; height: 5px; border-radius: 50%; background: var(--color-muted);
  animation: dotPulse 1.2s infinite;
}
.loading-dots span:nth-child(2) { animation-delay: 0.2s; }
.loading-dots span:nth-child(3) { animation-delay: 0.4s; }
@keyframes dotPulse {
  0%, 80%, 100% { opacity: 0.3; transform: scale(0.8); }
  40% { opacity: 1; transform: scale(1); }
}
</style>
