<script setup>
import { ref, watch, nextTick } from 'vue'
import MessageList from './MessageList.vue'
import ErrorBanner from './ErrorBanner.vue'
import MessageInput from './MessageInput.vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  isSending: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['send', 'quick-action'])

const messagesContainer = ref(null)

async function scrollToBottom() {
  await nextTick()
  const c = messagesContainer.value
  if (c) c.scrollTop = c.scrollHeight
}

watch(() => props.messages.length, () => scrollToBottom())
</script>

<template>
  <main class="chat-card" role="main" aria-label="智能客服对话">
    <header class="chat-header">
      <div class="header-left">
        <svg class="header-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
        </svg>
        <div>
          <h1>旅游智能客服</h1>
          <p>行程规划 &middot; 订单查询 &middot; 退款申请 &middot; 投诉建议</p>
        </div>
      </div>
    </header>

    <div ref="messagesContainer" style="flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden">
      <MessageList :messages="messages" @quick-action="emit('quick-action', $event)" />
    </div>

    <ErrorBanner :message="error" />
    <MessageInput :is-sending="isSending" @send="emit('send', $event)" />
  </main>
</template>

<style scoped>
.chat-card {
  display: flex; flex-direction: column;
  background: var(--color-surface-card);
  border: 1px solid var(--color-hairline);
  border-radius: var(--radius-lg);
  overflow: hidden;
}
.chat-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: var(--space-md) var(--space-lg); border-bottom: 1px solid var(--color-hairline); flex-shrink: 0;
}
.header-left { display: flex; align-items: center; gap: 14px; }
.header-icon { width: 28px; height: 28px; color: var(--color-primary); flex-shrink: 0; }
.chat-header h1 {
  font-size: var(--text-title-md); font-weight: var(--weight-semibold);
  color: var(--color-ink); letter-spacing: -0.01em; line-height: 1.3;
}
.chat-header p { margin: 3px 0 0; font-size: var(--text-caption); color: var(--color-muted); letter-spacing: 0.02em; }
</style>
