<script setup lang="ts">
import type { QAResponse } from '@/api/knowledge'
import SourcePopover from '@/components/SourcePopover.vue'
import { formatNok } from '@/lib/format'

defineProps<{
  outcome: QAResponse
  resolver?: (ref: string) => Promise<string>
}>()
</script>

<template>
  <article class="answer-card">
    <template v-if="outcome.kind === 'answered'">
      <p class="answer">{{ outcome.answer }}</p>
      <p class="sources">
        From the interviews:
        <SourcePopover
          v-for="src in outcome.sources"
          :key="src.ref"
          :ref-id="src.ref"
          :frozen="src.resolved"
          :resolver="resolver"
        />
      </p>
    </template>
    <p v-else class="gap-notice">
      <strong>Not captured.</strong> This is not in the interviews yet, so no
      procedure is invented — the question has been added to the interview
      agenda for the next session.
    </p>
    <p class="meta">
      {{ outcome.calls }} model calls · {{ formatNok(outcome.total_cost_nok) }}
    </p>
  </article>
</template>

<style scoped>
.answer-card {
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 1rem 1.25rem;
}
.answer {
  margin: 0 0 0.6rem;
}
.sources {
  margin: 0;
  font-size: 0.85rem;
  color: #546e7a;
}
.gap-notice {
  margin: 0;
  background: #fff3e0;
  border: 1px solid #ffe0b2;
  border-radius: 6px;
  padding: 0.7rem 0.9rem;
  color: #7a4f01;
}
.meta {
  margin: 0.6rem 0 0;
  font-size: 0.75rem;
  color: #90a4ae;
}
</style>
