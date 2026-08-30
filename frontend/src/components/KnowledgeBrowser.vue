<script setup lang="ts">
import { computed } from 'vue'

import type { KnowledgeEntry } from '@/api/knowledge'
import SourcePopover from '@/components/SourcePopover.vue'

const props = defineProps<{
  entries: KnowledgeEntry[]
  resolver?: (ref: string) => Promise<string>
}>()

const grouped = computed(() => {
  const byAsset = new Map<string, KnowledgeEntry[]>()
  for (const entry of props.entries) {
    const list = byAsset.get(entry.asset_id) ?? []
    list.push(entry)
    byAsset.set(entry.asset_id, list)
  }
  return [...byAsset.entries()].sort(([a], [b]) => a.localeCompare(b))
})
</script>

<template>
  <div class="knowledge-browser">
    <p v-if="entries.length === 0" class="empty">
      no approved knowledge yet — ingest a transcript and approve the entries
    </p>
    <section v-for="[asset, items] in grouped" :key="asset" class="asset-group">
      <h4>{{ asset }}</h4>
      <article v-for="entry in items" :key="entry.entry_id" class="entry">
        <strong>{{ entry.title }}</strong>
        <p class="summary">{{ entry.summary }}</p>
        <span class="sources">
          <SourcePopover
            v-for="ref in entry.span_refs"
            :key="ref"
            :ref-id="ref"
            :frozen="null"
            :resolver="resolver"
          />
        </span>
      </article>
    </section>
  </div>
</template>

<style scoped>
.asset-group {
  margin-bottom: 1rem;
}
h4 {
  margin: 0 0 0.4rem;
  font-size: 0.9rem;
  color: #1565c0;
}
.entry {
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 0.7rem 0.9rem;
  margin-bottom: 0.5rem;
}
.summary {
  margin: 0.25rem 0 0.4rem;
  color: #546e7a;
  font-size: 0.9rem;
}
.empty {
  color: #78909c;
  font-style: italic;
}
</style>
