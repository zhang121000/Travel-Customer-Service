<script setup>
defineProps({
  message: { type: String, default: '' },
})
</script>

<template>
  <p v-if="message" class="error-banner" role="alert">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></svg>
    {{ message }}
  </p>
</template>

<style scoped>
.error-banner {
  display: flex; align-items: center; gap: var(--space-xs); margin: 0;
  padding: 10px var(--space-lg); color: var(--color-error);
  font-size: var(--text-caption); flex-shrink: 0;
}
.error-banner svg { width: 16px; height: 16px; flex-shrink: 0; }
</style>
