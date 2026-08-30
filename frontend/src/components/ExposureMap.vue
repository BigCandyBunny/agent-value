<script setup lang="ts">
import { computed } from 'vue'

import type { SupplierRisk } from '@/api/transparency'

const props = defineProps<{ ranking: SupplierRisk[] }>()

// Single measure, single hue (validated categorical blue); scores are small
// integers, so bars carry direct labels in ink, never in series color.
const sorted = computed(() => [...props.ranking].sort((a, b) => b.score - a.score))

const maxScore = computed(() => Math.max(1, ...props.ranking.map((r) => r.score)))
</script>

<template>
  <div class="exposure-map">
    <p v-if="sorted.length === 0" class="empty">
      no risk signals detected in the portfolio
    </p>
    <div v-for="entry in sorted" :key="entry.supplier_id" class="exposure-row">
      <div class="bar-line">
        <span class="name">{{ entry.name }}</span>
        <span class="track">
          <span class="bar" :style="{ width: `${(entry.score / maxScore) * 100}%` }" />
        </span>
        <span class="score">{{ entry.score }}</span>
      </div>
      <ul class="signals">
        <li v-for="sig in entry.signals" :key="sig.code" class="signal">
          <span class="code">{{ sig.code }}</span>
          <span class="reason">{{ sig.reason }}</span>
          <span v-for="ref in sig.source_refs" :key="ref" class="ref">{{ ref }}</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.exposure-row {
  padding: 0.6rem 0;
  border-bottom: 1px solid #eceff1;
}
.bar-line {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}
.name {
  flex: 0 0 220px;
  font-size: 0.9rem;
  color: #37474f;
}
.track {
  flex: 1;
  height: 14px;
  background: #f5f7f8;
  border-radius: 4px;
  overflow: hidden;
}
.bar {
  display: block;
  height: 100%;
  background: #2a78d6;
  border-radius: 4px 0 0 4px;
}
.score {
  flex: 0 0 2rem;
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  color: #37474f;
}
.signals {
  list-style: none;
  margin: 0.35rem 0 0;
  padding: 0 0 0 220px;
}
.signal {
  font-size: 0.8rem;
  color: #546e7a;
  margin-bottom: 0.2rem;
}
.code {
  display: inline-block;
  background: #e3f2fd;
  color: #1565c0;
  border-radius: 4px;
  padding: 0 0.35rem;
  font-weight: 600;
  margin-right: 0.4rem;
}
.reason {
  margin-right: 0.4rem;
}
.ref {
  display: inline-block;
  font-family: ui-monospace, monospace;
  font-size: 0.72rem;
  background: #f5f7f8;
  border: 1px solid #eceff1;
  border-radius: 4px;
  padding: 0 0.3rem;
  margin-right: 0.25rem;
  color: #78909c;
}
.empty {
  color: #78909c;
  font-style: italic;
}
</style>
