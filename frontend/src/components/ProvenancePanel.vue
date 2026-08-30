<script setup lang="ts">
import { ref } from 'vue'

import type { Provenance } from '@/api/types'

defineProps<{ provenance: Provenance }>()

const expanded = ref(false)
</script>

<template>
  <div class="provenance">
    <button class="toggle" @click="expanded = !expanded">
      {{ expanded ? '▾' : '▸' }} Provenance ({{ provenance.tool_events.length }}
      tool calls)
    </button>
    <div v-if="expanded" class="detail">
      <h4>System prompt</h4>
      <pre>{{ provenance.system_prompt }}</pre>
      <h4>Task</h4>
      <pre>{{ provenance.user_prompt }}</pre>
      <h4>Tool traffic</h4>
      <div v-for="(event, i) in provenance.tool_events" :key="i" class="event">
        <code>{{ event.name }}</code>
        <pre class="io">→ {{ JSON.stringify(event.tool_input) }}</pre>
        <pre class="io">← {{ event.output }}</pre>
      </div>
    </div>
  </div>
</template>

<style scoped>
.toggle {
  background: none;
  border: none;
  color: #1565c0;
  cursor: pointer;
  padding: 0;
  font-size: 0.85rem;
}
.detail {
  border-left: 3px solid #eceff1;
  padding-left: 0.75rem;
  margin-top: 0.5rem;
}
h4 {
  margin: 0.6rem 0 0.2rem;
  font-size: 0.75rem;
  text-transform: uppercase;
  color: #78909c;
}
pre {
  white-space: pre-wrap;
  font-size: 0.8rem;
  margin: 0.2rem 0;
  background: #fafafa;
  padding: 0.4rem;
  border-radius: 4px;
}
.event {
  margin-bottom: 0.5rem;
}
.io {
  color: #37474f;
}
</style>
