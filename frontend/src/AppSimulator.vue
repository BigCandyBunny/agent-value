<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { ApiError, fetchCosts } from '@/api/client'
import { fetchPlants, simulate, type Plant, type SimulateResponse } from '@/api/simulator'
import type { Costs } from '@/api/types'
import CostMeter from '@/components/CostMeter.vue'
import DistributionCompare from '@/components/DistributionCompare.vue'
import TornadoChart from '@/components/TornadoChart.vue'
import { formatMnok, formatNok } from '@/lib/format'

const query = ref('Simulate a 40% energy spot price increase for one quarter')
const busy = ref(false)
const error = ref<string | null>(null)
const outcome = ref<SimulateResponse | null>(null)
const plants = ref<Plant[]>([])
const costs = ref<Costs>({ calls: 0, total_nok: '0' })
const costsError = ref(false)

async function refreshCosts(): Promise<void> {
  try {
    costs.value = await fetchCosts()
    costsError.value = false
  } catch {
    // A broken meter must be visible, not a silent zero.
    costsError.value = true
  }
}

onMounted(async () => {
  await refreshCosts()
  try {
    plants.value = await fetchPlants()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})

async function run(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    outcome.value = await simulate(query.value)
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  } finally {
    busy.value = false
    await refreshCosts()
  }
}

const result = computed(() =>
  outcome.value?.kind === 'simulation' ? (outcome.value.result ?? null) : null,
)

function downloadSummary(): void {
  const r = result.value
  const o = outcome.value
  if (r === null || o === null) return
  const lines = [
    `# Simulation summary`,
    ``,
    `Query: ${query.value}`,
    ``,
    o.narration ?? '',
    ``,
    `| | baseline | shocked |`,
    `|---|---|---|`,
    `| mean | ${formatMnok(r.baseline.mean)} | ${formatMnok(r.shocked.mean)} |`,
    `| p5 | ${formatMnok(r.baseline.p5)} | ${formatMnok(r.shocked.p5)} |`,
    `| p95 | ${formatMnok(r.baseline.p95)} | ${formatMnok(r.shocked.p95)} |`,
    ``,
    `Δ mean: ${formatMnok(r.delta_mean)} · P(negative quarter): ${(r.prob_negative_shocked * 100).toFixed(1)}%`,
    `Engine: ${r.n_paths} Monte Carlo paths, seed ${r.seed} (reproducible).`,
  ]
  const blob = new Blob([lines.join('\n')], { type: 'text/markdown' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'simulation-summary.md'
  a.click()
  URL.revokeObjectURL(a.href)
}
</script>

<template>
  <header class="topbar">
    <h1>Strategy Simulator</h1>
    <span v-if="costsError" class="error">cost meter unavailable</span>
    <CostMeter v-else :calls="costs.calls" :total-nok="costs.total_nok" />
  </header>
  <main>
    <p class="plants muted">
      Company model:
      <span v-for="p in plants" :key="p.plant_id">
        {{ p.name }} ({{ Math.round(p.hedged_share * 100) }}% hedged) ·
      </span>
      all figures synthetic
    </p>
    <form class="query-row" @submit.prevent="run">
      <input
        v-model="query"
        type="text"
        aria-label="Simulation query"
        placeholder="e.g. What does a 25% demand drop at Skien do to Q margins?"
      />
      <button :disabled="busy" type="submit">
        {{ busy ? 'Simulating…' : 'Simulate' }}
      </button>
    </form>
    <p v-if="error" class="error">{{ error }}</p>

    <section v-if="outcome?.kind === 'clarification'" class="clarify">
      <h3>The agent needs one more detail</h3>
      <p>{{ outcome.clarification_question }}</p>
      <p class="muted">Refine the query above and run again — no guess was made.</p>
    </section>

    <section v-if="result && outcome" class="result">
      <article class="narration">
        <p>{{ outcome.narration }}</p>
        <p class="meta muted">
          {{ result.n_paths }} Monte Carlo paths · seed {{ result.seed }} (reproducible) · model
          cost {{ formatNok(outcome.total_cost_nok) }}
          <button class="download" type="button" @click="downloadSummary">download summary</button>
        </p>
      </article>
      <h3>Margin distribution, {{ result.horizon_quarters }} quarter(s)</h3>
      <DistributionCompare :baseline="result.baseline" :shocked="result.shocked" />
      <h3>Sensitivity</h3>
      <TornadoChart :tornado="result.tornado" />
      <h3>Per plant</h3>
      <ul class="per-plant">
        <li v-for="(delta, pid) in result.per_plant_delta_mean" :key="pid">
          {{ pid }}: Δ mean {{ formatMnok(delta) }}
        </li>
      </ul>
    </section>
  </main>
</template>

<style scoped>
.topbar {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  border-bottom: 1px solid #eceff1;
  padding: 0.75rem 1.5rem;
}
h1 {
  font-size: 1.1rem;
  margin: 0;
}
main {
  padding: 1.5rem;
  max-width: 760px;
}
.query-row {
  display: flex;
  gap: 0.5rem;
  margin: 0.75rem 0 1rem;
}
input {
  flex: 1;
  padding: 0.6rem 0.8rem;
  border: 1px solid #cfd8dc;
  border-radius: 6px;
  font-size: 0.95rem;
}
button[type='submit'] {
  padding: 0.6rem 1.2rem;
  border-radius: 6px;
  border: none;
  background: #1565c0;
  color: white;
  font-weight: 600;
  cursor: pointer;
}
button[type='submit']:disabled {
  background: #90a4ae;
  cursor: wait;
}
.clarify {
  background: #fff3e0;
  border: 1px solid #ffe0b2;
  border-radius: 8px;
  padding: 1rem;
}
.narration {
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 1rem;
  margin-bottom: 1rem;
}
.meta {
  font-size: 0.8rem;
}
.download {
  background: none;
  border: none;
  color: #1565c0;
  cursor: pointer;
  font-size: 0.8rem;
  padding: 0;
  margin-left: 0.6rem;
}
.per-plant {
  color: #37474f;
}
h3 {
  margin: 1.25rem 0 0.5rem;
}
</style>
