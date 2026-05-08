<script setup>
const props = defineProps({
  user: { type: Object, default: null },
})
const emit = defineEmits(['logout'])

function maskedPhone(phone) {
  if (!phone || phone.length < 7) return phone || ''
  return phone.slice(0, 3) + '****' + phone.slice(-4)
}
</script>

<template>
  <div class="user-profile">
    <div class="user-info">
      <svg class="user-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" />
        <circle cx="12" cy="7" r="4" />
      </svg>
      <div class="user-detail">
        <span class="user-name">{{ user?.nickname || '用户' }}</span>
        <span class="user-phone">{{ maskedPhone(user?.phone) }}</span>
      </div>
    </div>
    <button class="logout-btn" title="退出登录" aria-label="退出登录" @click="emit('logout')">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4" />
        <polyline points="16 17 21 12 16 7" />
        <line x1="21" y1="12" x2="9" y2="12" />
      </svg>
    </button>
  </div>
</template>

<style scoped>
.user-profile {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px var(--space-md);
  border-bottom: 1px solid var(--color-hairline);
}
.user-info { display: flex; align-items: center; gap: 10px; min-width: 0; }
.user-icon { width: 20px; height: 20px; color: var(--color-muted); flex-shrink: 0; }
.user-detail { display: flex; flex-direction: column; min-width: 0; }
.user-name {
  font-size: var(--text-body-sm);
  font-weight: var(--weight-medium);
  color: var(--color-ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-phone { font-size: 12px; color: var(--color-muted); }
.logout-btn {
  width: 30px; height: 30px;
  display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--color-muted);
  cursor: pointer;
  transition: background 0.12s, color 0.12s;
}
.logout-btn:hover { background: rgba(207, 45, 86, 0.1); color: var(--color-error); }
.logout-btn svg { width: 16px; height: 16px; }
</style>
