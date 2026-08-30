<script setup lang="ts">
import type { DraftStatus } from '@/api/types'

import StatusPill from './StatusPill.vue'

defineProps<{ status: DraftStatus }>()
defineEmits<{ decide: [action: 'approved' | 'rejected'] }>()
</script>

<template>
  <div class="hitl-gate">
    <template v-if="status === 'pending'">
      <p class="hint">The agent proposes — you dispatch.</p>
      <button class="approve" @click="$emit('decide', 'approved')">Approve &amp; dispatch</button>
      <button class="reject" @click="$emit('decide', 'rejected')">Reject</button>
    </template>
    <template v-else>
      <StatusPill :status="status" />
    </template>
  </div>
</template>

<style scoped>
.hitl-gate {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.hint {
  color: #78909c;
  margin: 0;
  font-size: 0.85rem;
}
button {
  padding: 0.5rem 1.1rem;
  border-radius: 6px;
  border: 1px solid transparent;
  font-weight: 600;
  cursor: pointer;
}
.approve {
  background: #1e7e34;
  color: white;
}
.reject {
  background: white;
  color: #b02a37;
  border-color: #b02a37;
}
</style>
