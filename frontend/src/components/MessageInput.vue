<script setup>
import { ref } from 'vue'

defineProps({
  isSending: { type: Boolean, default: false },
})

const emit = defineEmits(['send'])

const draft = ref('')

function handleKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}

function send() {
  const text = draft.value.trim()
  if (!text) return
  draft.value = ''
  emit('send', text)
}
</script>

<template>
  <form class="composer" @submit.prevent="send">
    <input
      v-model="draft"
      type="text"
      placeholder="请输入您的问题..."
      :disabled="isSending"
      aria-label="输入消息"
      @keydown="handleKeydown"
    />
    <button type="submit" :disabled="isSending || !draft.trim()" aria-label="发送消息">
      <svg v-if="!isSending" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13" /><polygon points="22 2 15 22 11 13 2 9 22 2" /></svg>
      <div v-else class="sending-spinner" />
    </button>
  </form>
</template>

<style scoped>
.composer {
  flex-shrink: 0; display: flex; align-items: center; gap: var(--space-sm);
  padding: var(--space-base) var(--space-lg) var(--space-md);
  border-top: 1px solid var(--color-hairline);
  background: var(--color-surface-card);
}
.composer input {
  flex: 1; min-width: 0; height: 44px; padding: 0 18px;
  border: 1px solid var(--color-hairline); border-radius: var(--radius-md);
  background: var(--color-canvas-soft); color: var(--color-ink);
  font-size: 15px; transition: border-color 0.15s;
}
.composer input::placeholder { color: var(--color-muted); }
.composer input:focus { border-color: var(--color-primary); }
.composer input:disabled { opacity: 0.6; cursor: not-allowed; }
.composer button {
  width: 44px; height: 44px; display: flex; align-items: center; justify-content: center;
  border-radius: var(--radius-md); background: var(--color-primary); color: var(--color-on-primary);
  cursor: pointer; flex-shrink: 0; transition: background 0.15s, transform 0.12s, opacity 0.15s;
}
.composer button:hover { background: var(--color-primary-active); }
.composer button:active { transform: scale(0.95); }
.composer button:disabled { opacity: 0.4; cursor: not-allowed; transform: none; }
.composer button svg { width: 20px; height: 20px; }
.sending-spinner {
  width: 20px; height: 20px; border: 2px solid rgba(255,255,255,0.3);
  border-top-color: var(--color-on-primary); border-radius: 50%;
  animation: spin 0.6s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
