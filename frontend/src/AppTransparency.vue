<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { ApiError, decide, fetchCosts, fetchDraft } from '@/api/client'
import {
  draftStatement,
  fetchPortfolio,
  fetchRisk,
  fetchStatement,
  resolveRef,
  type PortfolioSupplier,
  type StatementSection,
  type SupplierRisk,
} from '@/api/transparency'
import type { Costs, Provenance } from '@/api/types'
import CostMeter from '@/components/CostMeter.vue'
import ExposureMap from '@/components/ExposureMap.vue'
import ProvenancePanel from '@/components/ProvenancePanel.vue'
import StatementSectionCard from '@/components/StatementSectionCard.vue'

const portfolio = ref<PortfolioSupplier[]>([])
const ranking = ref<SupplierRisk[]>([])
const sections = ref<StatementSection[]>([])
const provenance = ref<Provenance | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const costs = ref<Costs>({ calls: 0, total_nok: '0' })
const costsError = ref(false)

const tier2Count = computed(() => portfolio.value.filter((s) => s.tier === 2).length)
const countryCount = computed(() => new Set(portfolio.value.map((s) => s.country)).size)

async function refreshCosts(): Promise<void> {
  try {
    costs.value = await fetchCosts()
    costsError.value = false
  } catch {
    // A broken meter must be visible, not a silent zero.
    costsError.value = true
  }
}

async function loadStatement(): Promise<void> {
  sections.value = (await fetchStatement()).sections
  if (sections.value.length > 0) {
    const head = sections.value[0]!
    provenance.value = (await fetchDraft(head.draft_id)).provenance
  }
}

onMounted(async () => {
  await refreshCosts()
  try {
    portfolio.value = await fetchPortfolio()
    ranking.value = await fetchRisk()
    await loadStatement()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})

async function runDraft(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await draftStatement()
    await loadStatement()
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  } finally {
    busy.value = false
    await refreshCosts()
  }
}

async function onDecide(draftId: string, action: 'approved' | 'rejected'): Promise<void> {
  error.value = null
  try {
    await decide(draftId, action, 'compliance-lead')
    await loadStatement()
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  }
}

function resolver(refId: string): Promise<string> {
  return resolveRef(refId).then((r) => r.resolved)
}
</script>

<template>
  <header class="topbar">
    <h1>Transparency Auditor</h1>
    <span v-if="costsError" class="error">cost meter unavailable</span>
    <CostMeter v-else :calls="costs.calls" :total-nok="costs.total_nok" />
  </header>
  <main>
    <p class="muted">
      Synthetic portfolio: {{ portfolio.length }} suppliers ({{ tier2Count }} tier-2) across
      {{ countryCount }} countries · Åpenhetsloven due-diligence demo
    </p>
    <p v-if="error" class="error">{{ error }}</p>

    <h2>Risk exposure</h2>
    <p class="muted small">
      Computed by rules over the portfolio tables — the agent never decides what is risky. Every
      signal cites the rows that prove it.
    </p>
    <ExposureMap :ranking="ranking" />

    <h2>Due-diligence statement</h2>
    <button class="draft-btn" :disabled="busy" @click="runDraft">
      {{ busy ? 'Agent drafting…' : sections.length > 0 ? 'Re-draft statement' : 'Draft statement' }}
    </button>
    <template v-if="sections.length > 0">
      <StatementSectionCard
        v-for="section in sections"
        :key="section.draft_id"
        :section="section"
        :resolver="resolver"
        @decide="onDecide"
      />
      <ProvenancePanel v-if="provenance" :provenance="provenance" />
    </template>
    <p v-else class="muted">No statement drafted yet — run the agent.</p>
    <p class="disclaimer">
      Work-product support for the client's own compliance process — not legal advice. A human
      signs off every section before anything is published.
    </p>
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
  max-width: 860px;
}
h2 {
  font-size: 1rem;
  margin: 1.5rem 0 0.4rem;
}
.small {
  font-size: 0.8rem;
}
.draft-btn {
  margin: 0.4rem 0 1rem;
  padding: 0.5rem 1.1rem;
  border-radius: 6px;
  border: none;
  background: #1565c0;
  color: white;
  font-weight: 600;
  cursor: pointer;
}
.draft-btn:disabled {
  background: #90a4ae;
  cursor: wait;
}
.disclaimer {
  margin-top: 1.5rem;
  font-size: 0.8rem;
  color: #78909c;
  border-top: 1px solid #eceff1;
  padding-top: 0.75rem;
}
</style>
