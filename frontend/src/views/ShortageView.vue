<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { ApiError, decide, fetchDrafts } from '@/api/client'
import {
  fetchSourcingDraft,
  sourceShortage,
  type Shortage,
  type SourcingDraft,
} from '@/api/procurement'
import type { DecisionAction } from '@/api/types'
import BidTable from '@/components/BidTable.vue'
import HitlGate from '@/components/HitlGate.vue'
import NegotiationTree from '@/components/NegotiationTree.vue'
import ProvenancePanel from '@/components/ProvenancePanel.vue'
import { formatNok } from '@/lib/format'

const props = defineProps<{ shortage: Shortage }>()
const emit = defineEmits<{ back: []; costsChanged: [] }>()

const draft = ref<SourcingDraft | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)

async function loadDraft(): Promise<void> {
  const drafts = await fetchDrafts()
  const latest = drafts.find((d) => d.subject_id === props.shortage.commodity)
  draft.value = latest ? await fetchSourcingDraft(latest.draft_id) : null
}

onMounted(async () => {
  try {
    await loadDraft()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})

async function runSourcing(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await sourceShortage(props.shortage.shortage_id)
    await loadDraft()
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  } finally {
    busy.value = false
    emit('costsChanged')
  }
}

async function onDecide(action: DecisionAction): Promise<void> {
  if (draft.value === null) return
  error.value = null
  try {
    await decide(draft.value.draft_id, action, 'purchasing-manager')
    draft.value = await fetchSourcingDraft(draft.value.draft_id)
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  }
}
</script>

<template>
  <section>
    <button class="back" @click="emit('back')">← shortages</button>
    <h2>
      {{ shortage.commodity }} — {{ shortage.quantity }} units within
      {{ shortage.needed_by_days }} days
    </h2>
    <p v-if="error" class="error">{{ error }}</p>
    <button class="source" :disabled="busy" @click="runSourcing">
      {{ busy ? 'Agent negotiating…' : 'Source suppliers' }}
    </button>
    <template v-if="draft">
      <h3>
        Bid comparison
        <span class="cost">model cost {{ formatNok(draft.cost_nok) }}</span>
      </h3>
      <BidTable
        :bids="draft.payload.bids"
        :selected-supplier-id="draft.payload.selected_supplier_id"
      />
      <div class="gate-row">
        <HitlGate :status="draft.status" @decide="onDecide" />
      </div>
      <h3>Negotiation threads</h3>
      <NegotiationTree
        :bids="draft.payload.bids"
        :selected-supplier-id="draft.payload.selected_supplier_id"
      />
      <ProvenancePanel :provenance="draft.provenance" />
    </template>
    <p v-else class="muted">No sourcing draft yet — run the agent.</p>
  </section>
</template>

<style scoped>
.back {
  background: none;
  border: none;
  color: #1565c0;
  cursor: pointer;
  padding: 0;
}
.source {
  margin: 0.5rem 0 1rem;
  padding: 0.5rem 1.1rem;
  border-radius: 6px;
  border: none;
  background: #1565c0;
  color: white;
  font-weight: 600;
  cursor: pointer;
}
.source:disabled {
  background: #90a4ae;
  cursor: wait;
}
.cost {
  font-size: 0.8rem;
  color: #78909c;
  font-weight: 400;
  margin-left: 0.6rem;
}
.gate-row {
  margin: 1rem 0;
}
h3 {
  margin-top: 1.25rem;
}
</style>
