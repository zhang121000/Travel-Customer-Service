<script setup>
defineProps({
  messages: { type: Array, default: () => [] },
})

const emit = defineEmits(['quick-action'])

const quickActions = [
  { icon: 'M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2', text: '查询订单' },
  { icon: 'M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z', text: '我要退款' },
  { icon: 'M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z M15 11a3 3 0 11-6 0 3 3 0 016 0z', text: '北京有什么好玩的' },
  { icon: 'M12 19l9 2-9-18-9 18 9-2zm0 0v-8', text: '帮我订机票' },
]
</script>

<template>
  <section class="messages" role="log" aria-live="polite">
    <!-- Welcome / Empty State -->
    <div v-if="messages.length === 0" class="welcome">
      <div class="welcome-icon">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10" />
          <path d="M2 12h20M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z" />
        </svg>
      </div>
      <h3>欢迎使用旅游智能客服</h3>
      <p>我是您的AI旅行助手，可以帮您查询订单、规划行程、处理退款等。</p>
      <div class="quick-actions">
        <button
          v-for="action in quickActions"
          :key="action.text"
          class="quick-chip"
          @click="emit('quick-action', action.text)"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="action.icon" /></svg>
          <span>{{ action.text }}</span>
        </button>
      </div>
    </div>

    <!-- Messages -->
    <article
      v-for="msg in messages"
      :key="msg.id"
      class="message"
      :class="[msg.role, { 'message-enter': true }]"
    >
      <div v-if="msg.role === 'assistant'" class="avatar bot-avatar">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
        </svg>
      </div>
      <div class="message-body">
        <div class="bubble" :class="{ streaming: msg.streaming }">
          <p>{{ msg.text }}<span v-if="msg.streaming" class="cursor" aria-label="正在输入">|</span></p>
        </div>
        <div v-if="msg.meta && msg.meta.intent" class="meta-tags">
          <span class="tag tag-intent">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="3" /><path d="M12 1v4M12 19v4M4.22 4.22l2.83 2.83M16.95 16.95l2.83 2.83M1 12h4M19 12h4M4.22 19.78l2.83-2.83M16.95 7.05l2.83-2.83" /></svg>
            {{ msg.meta.intent }}
          </span>
        </div>
      </div>
      <div v-if="msg.role === 'user'" class="avatar user-avatar">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" /><circle cx="12" cy="7" r="4" /></svg>
      </div>
    </article>
  </section>
</template>

<style scoped>
.messages {
  flex: 1; min-height: 0; overflow-y: auto;
  padding: var(--space-lg); display: flex; flex-direction: column; gap: var(--space-md);
  scroll-behavior: smooth;
}
.messages::-webkit-scrollbar { width: 5px; }
.messages::-webkit-scrollbar-thumb { background: var(--color-hairline); border-radius: 5px; }
.welcome {
  margin: auto; max-width: 460px; display: flex; flex-direction: column;
  align-items: center; text-align: center; gap: var(--space-base); animation: fadeIn 0.4s ease;
}
.welcome-icon {
  width: 64px; height: 64px; display: flex; align-items: center; justify-content: center;
  border-radius: 50%; background: linear-gradient(135deg, rgba(245, 78, 0, 0.08), rgba(38, 37, 30, 0.04));
  color: var(--color-primary);
}
.welcome-icon svg { width: 32px; height: 32px; }
.welcome h3 { font-size: var(--text-display-md); font-weight: var(--weight-normal); color: var(--color-ink); margin-top: var(--space-xxs); letter-spacing: -0.01em; }
.welcome p { font-size: var(--text-body-sm); color: var(--color-body); line-height: var(--leading-relaxed); }
.quick-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: var(--space-xs); margin-top: var(--space-xs); }
.quick-chip {
  display: inline-flex; align-items: center; gap: 6px; padding: var(--space-xs) var(--space-base);
  border: 1px solid var(--color-hairline); border-radius: var(--radius-pill);
  background: var(--color-surface-card); color: var(--color-body);
  font-size: var(--text-caption); cursor: pointer;
  transition: border-color 0.15s, background 0.15s, color 0.15s, transform 0.12s;
}
.quick-chip:hover { border-color: var(--color-primary); color: var(--color-primary); background: rgba(245, 78, 0, 0.04); transform: translateY(-1px); }
.quick-chip:active { transform: translateY(0); }
.quick-chip svg { width: 15px; height: 15px; flex-shrink: 0; }
.message { display: flex; gap: var(--space-sm); max-width: min(80%, 680px); animation: messageIn 0.25s ease; }
.message.user { align-self: flex-end; flex-direction: row; }
.message.assistant { align-self: flex-start; }
.avatar {
  width: 34px; height: 34px; display: flex; align-items: center; justify-content: center;
  border-radius: 50%; flex-shrink: 0; margin-top: 2px;
}
.avatar svg { width: 18px; height: 18px; }
.bot-avatar { background: linear-gradient(135deg, rgba(245, 78, 0, 0.1), rgba(38, 37, 30, 0.05)); color: var(--color-primary); }
.user-avatar { background: var(--color-primary); color: var(--color-on-primary); }
.message-body { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.bubble {
  padding: 14px 18px; border-radius: var(--radius-xl);
  border: 1px solid var(--color-hairline); position: relative;
}
.message.user .bubble { background: var(--color-primary); border-color: transparent; color: var(--color-on-primary); }
.message.assistant .bubble { background: var(--color-surface-card); color: var(--color-ink); }
.bubble.streaming { border-color: rgba(245, 78, 0, 0.3); }
.bubble p { margin: 0; font-size: 15px; line-height: 1.65; white-space: pre-wrap; word-break: break-word; }
.cursor { animation: blink 0.8s step-end infinite; color: var(--color-primary); font-weight: var(--weight-semibold); }
@keyframes blink { 50% { opacity: 0; } }
.meta-tags { display: flex; flex-wrap: wrap; gap: 6px; padding-left: 2px; }
.tag {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 3px 10px; border-radius: var(--radius-pill);
  font-size: var(--text-caption-sm); font-weight: var(--weight-medium);
  line-height: var(--leading-normal); letter-spacing: 0.02em;
}
.tag svg { width: 12px; height: 12px; }
.tag-intent { background: var(--color-surface-strong); color: var(--color-ink); text-transform: uppercase; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
@keyframes messageIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
</style>
