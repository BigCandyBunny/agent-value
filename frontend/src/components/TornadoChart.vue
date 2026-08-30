<script setup lang="ts">
import { computed } from 'vue'

import { formatMnok } from '@/lib/format'

const props = defineProps<{ tornado: Record<string, number> }>()

// Diverging pair from the validated palette: blue positive, red negative.
const POSITIVE = '#2a78d6'
const NEGATIVE = '#e34948'

const W = 640
const ROW_H = 34
const PAD_X = 24
const LABEL_W = 170

const entries = computed(() =>
  Object.entries(props.tornado).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])),
)

const maxAbs = computed(() => Math.max(1, ...entries.value.map(([, v]) => Math.abs(v))))

const zeroX = computed(() => PAD_X + LABEL_W + (W - 2 * PAD_X - LABEL_W) / 2)

function halfWidth(value: number): number {
  return (Math.abs(value) / maxAbs.value) * ((W - 2 * PAD_X - LABEL_W) / 2 - 8)
}
</script>

<template>
  <figure class="tornado-chart">
    <p v-if="entries.length === 0" class="empty">no sensitivity data</p>
    <svg v-else :viewBox="`0 0 ${W} ${entries.length * ROW_H + 16}`" role="img">
      <line class="zero-line" :x1="zeroX" :x2="zeroX" :y1="4" :y2="entries.length * ROW_H + 8" />
      <g
        v-for="([name, value], i) in entries"
        :key="name"
        class="tornado-row"
        :transform="`translate(0, ${i * ROW_H + 12})`"
      >
        <text class="row-label" :x="PAD_X" :y="12">{{ name }}</text>
        <rect
          :class="value < 0 ? 'bar-negative' : 'bar-positive'"
          :x="value < 0 ? zeroX - halfWidth(value) : zeroX"
          :y="2"
          :width="Math.max(halfWidth(value), 1)"
          height="14"
          rx="4"
          :fill="value < 0 ? NEGATIVE : POSITIVE"
        >
          <title>{{ name }}: {{ formatMnok(value) }}</title>
        </rect>
        <text
          class="value"
          :x="value < 0 ? zeroX - halfWidth(value) - 6 : zeroX + halfWidth(value) + 6"
          :y="13"
          :text-anchor="value < 0 ? 'end' : 'start'"
        >
          {{ formatMnok(value) }}
        </text>
      </g>
    </svg>
    <figcaption class="note">
      isolated mean impact per variable, other variables held at plan
    </figcaption>
  </figure>
</template>

<style scoped>
.tornado-chart {
  margin: 0;
}
svg {
  width: 100%;
  height: auto;
  background: #fcfcfb;
  border: 1px solid #eceff1;
  border-radius: 6px;
}
.zero-line {
  stroke: #cfd8dc;
  stroke-width: 1;
}
.row-label {
  font-size: 12px;
  fill: #37474f;
}
.value {
  font-size: 11px;
  fill: #546e7a;
  font-variant-numeric: tabular-nums;
}
.empty {
  color: #78909c;
  font-style: italic;
}
.note {
  font-size: 0.8rem;
  color: #90a4ae;
  margin-top: 0.4rem;
}
</style>
