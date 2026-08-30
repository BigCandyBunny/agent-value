<script setup lang="ts">
import { computed } from 'vue'

import type { Stats } from '@/api/simulator'
import { formatMnok } from '@/lib/format'

const props = defineProps<{ baseline: Stats; shocked: Stats }>()

// Palette validated with the dataviz six-checks script (light surface):
// categorical slot 1 (blue) = baseline, slot 2 (orange) = shocked.
const SERIES = [
  { key: 'baseline', label: 'baseline', color: '#2a78d6' },
  { key: 'shocked', label: 'shocked', color: '#eb6834' },
] as const

const W = 640
const ROW_H = 56
const PAD_X = 24
const LABEL_W = 90

const domain = computed<[number, number]>(() => {
  const all = [props.baseline.p5, props.baseline.p95, props.shocked.p5, props.shocked.p95]
  const lo = Math.min(...all)
  const hi = Math.max(...all)
  const span = hi - lo || 1
  return [lo - 0.06 * span, hi + 0.06 * span]
})

function x(value: number): number {
  const [lo, hi] = domain.value
  return PAD_X + LABEL_W + ((value - lo) / (hi - lo)) * (W - 2 * PAD_X - LABEL_W)
}

const rows = computed(() =>
  SERIES.map((s, i) => {
    const stats = s.key === 'baseline' ? props.baseline : props.shocked
    return {
      ...s,
      stats,
      y: 28 + i * ROW_H,
      x5: x(stats.p5),
      x95: x(stats.p95),
      xMean: x(stats.mean),
    }
  }),
)
</script>

<template>
  <figure class="distribution-compare">
    <svg :viewBox="`0 0 ${W} ${28 + 2 * ROW_H + 8}`" role="img">
      <g v-for="row in rows" :key="row.key">
        <text class="row-label" :x="PAD_X" :y="row.y + 5">{{ row.label }}</text>
        <rect
          class="interval"
          :x="Math.min(row.x5, row.x95)"
          :y="row.y - 5"
          :width="Math.abs(row.x95 - row.x5)"
          height="10"
          rx="4"
          :fill="row.color"
          fill-opacity="0.35"
        >
          <title>
            {{ row.label }}: p5 {{ formatMnok(row.stats.p5) }}, mean
            {{ formatMnok(row.stats.mean) }}, p95 {{ formatMnok(row.stats.p95) }}
          </title>
        </rect>
        <line
          class="mean-marker"
          :x1="row.xMean"
          :x2="row.xMean"
          :y1="row.y - 11"
          :y2="row.y + 11"
          :stroke="row.color"
          stroke-width="3"
        />
        <text class="value end" :x="Math.min(row.x5, row.x95) - 6" :y="row.y + 4">
          {{ formatMnok(row.stats.p5) }}
        </text>
        <text class="value" :x="row.xMean" :y="row.y - 16" text-anchor="middle">
          {{ formatMnok(row.stats.mean) }}
        </text>
        <text class="value" :x="Math.max(row.x5, row.x95) + 6" :y="row.y + 4">
          {{ formatMnok(row.stats.p95) }}
        </text>
      </g>
    </svg>
    <figcaption class="legend">
      <span v-for="s in SERIES" :key="s.key" class="legend-item">
        <span class="swatch" :style="{ background: s.color }" />
        {{ s.label }}
      </span>
      <span class="note">bands span p5–p95; the tick marks the mean</span>
    </figcaption>
  </figure>
</template>

<style scoped>
.distribution-compare {
  margin: 0;
}
svg {
  width: 100%;
  height: auto;
  background: #fcfcfb;
  border: 1px solid #eceff1;
  border-radius: 6px;
}
.row-label {
  font-size: 12px;
  fill: #37474f;
  font-weight: 600;
}
.value {
  font-size: 11px;
  fill: #546e7a;
  font-variant-numeric: tabular-nums;
}
.value.end {
  text-anchor: end;
}
.legend {
  display: flex;
  gap: 1rem;
  align-items: center;
  font-size: 0.8rem;
  color: #546e7a;
  margin-top: 0.4rem;
}
.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.swatch {
  width: 10px;
  height: 10px;
  border-radius: 2px;
  display: inline-block;
}
.note {
  color: #90a4ae;
}
</style>
