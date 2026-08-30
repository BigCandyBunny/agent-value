<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  hours: number[]
  values: number[]
  threshold?: number
  unit?: string
}>()

const W = 600
const H = 200
const PAD = 24

const empty = computed(() => props.values.length === 0)

const yDomain = computed<[number, number]>(() => {
  const all = [...props.values]
  if (props.threshold !== undefined) all.push(props.threshold)
  const lo = Math.min(...all)
  const hi = Math.max(...all)
  const span = hi - lo || 1
  return [lo - 0.1 * span, hi + 0.1 * span]
})

function x(i: number): number {
  const n = props.hours.length
  return n <= 1 ? PAD : PAD + (i / (n - 1)) * (W - 2 * PAD)
}

function y(v: number): number {
  const [lo, hi] = yDomain.value
  return H - PAD - ((v - lo) / (hi - lo)) * (H - 2 * PAD)
}

const points = computed(() =>
  props.values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' '),
)

const thresholdY = computed(() => (props.threshold === undefined ? null : y(props.threshold)))
</script>

<template>
  <div class="chart-wrap">
    <p v-if="empty" class="empty">no data</p>
    <svg v-else class="line-chart" :viewBox="`0 0 ${W} ${H}`" role="img">
      <line
        v-if="thresholdY !== null"
        class="threshold"
        :x1="PAD"
        :x2="W - PAD"
        :y1="thresholdY"
        :y2="thresholdY"
      />
      <polyline class="series" :points="points" fill="none" />
      <text v-if="unit" class="unit" :x="PAD" :y="14">{{ unit }}</text>
    </svg>
  </div>
</template>

<style scoped>
.line-chart {
  width: 100%;
  height: auto;
  background: #fafafa;
  border: 1px solid #eceff1;
  border-radius: 6px;
}
.series {
  stroke: #1565c0;
  stroke-width: 1.5;
}
.threshold {
  stroke: #b02a37;
  stroke-width: 1;
  stroke-dasharray: 6 4;
}
.unit {
  font-size: 10px;
  fill: #78909c;
}
.empty {
  color: #78909c;
  font-style: italic;
}
</style>
