<script setup lang="ts">
import { computed } from 'vue'

import type { Gap } from '@/api/knowledge'

const props = defineProps<{ gaps: Gap[] }>()

const grouped = computed(() => {
  const byAsset = new Map<string, Gap[]>()
  for (const gap of props.gaps) {
    const key = gap.asset_id ?? 'General'
    const list = byAsset.get(key) ?? []
    list.push(gap)
    byAsset.set(key, list)
  }
  return [...byAsset.entries()].sort(([a], [b]) => a.localeCompare(b))
})
</script>

<template>
  <div class="gap-agenda">
    <h3>Interview agenda — proposed for the next session</h3>
    <p v-if="gaps.length === 0" class="empty">
      no open gaps — everything asked so far was covered by the corpus
    </p>
    <section v-for="[asset, items] in grouped" :key="asset" class="agenda-group">
      <h4>{{ asset }}</h4>
      <ol>
        <li v-for="gap in items" :key="gap.gap_id">
          {{ gap.question }}
          <span class="asked">asked {{ gap.created_at.slice(0, 10) }}</span>
        </li>
      </ol>
    </section>
    <p v-if="gaps.length > 0" class="note">
      Every line is a question a technician actually asked and the captured
      knowledge could not answer.
    </p>
  </div>
</template>

<style scoped>
.gap-agenda {
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 1rem 1.25rem;
}
h3 {
  margin: 0 0 0.6rem;
  font-size: 1rem;
}
h4 {
  margin: 0.6rem 0 0.2rem;
  font-size: 0.9rem;
  color: #1565c0;
}
ol {
  margin: 0;
  padding-left: 1.4rem;
}
li {
  margin-bottom: 0.25rem;
}
.asked {
  font-size: 0.75rem;
  color: #90a4ae;
  margin-left: 0.5rem;
}
.empty {
  color: #78909c;
  font-style: italic;
}
.note {
  font-size: 0.8rem;
  color: #78909c;
  margin: 0.75rem 0 0;
}
</style>
