<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { ApiError, decide, fetchCosts, fetchDrafts } from '@/api/client'
import {
  askQuestion,
  fetchEntries,
  fetchGaps,
  fetchTranscripts,
  ingestTranscript,
  resolveRef,
  type Gap,
  type KnowledgeEntry,
  type QAResponse,
  type Transcript,
} from '@/api/knowledge'
import type { Costs, DecisionAction, DraftSummary } from '@/api/types'
import AnswerCard from '@/components/AnswerCard.vue'
import CostMeter from '@/components/CostMeter.vue'
import GapAgenda from '@/components/GapAgenda.vue'
import HitlGate from '@/components/HitlGate.vue'
import KnowledgeBrowser from '@/components/KnowledgeBrowser.vue'

const transcripts = ref<Transcript[]>([])
const draftsBySubject = ref<Record<string, DraftSummary>>({})
const entries = ref<KnowledgeEntry[]>([])
const gaps = ref<Gap[]>([])
const question = ref('The discharge valve on P-100 will not open in the cold')
const outcome = ref<QAResponse | null>(null)
const busyAsk = ref(false)
const busyIngest = ref<string | null>(null)
const error = ref<string | null>(null)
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

async function refresh(): Promise<void> {
  transcripts.value = await fetchTranscripts()
  entries.value = await fetchEntries()
  gaps.value = await fetchGaps()
  const drafts = await fetchDrafts()
  const bySubject: Record<string, DraftSummary> = {}
  for (const draft of drafts) {
    // Drafts arrive newest first; keep the latest per transcript.
    bySubject[draft.subject_id] ??= draft
  }
  draftsBySubject.value = bySubject
}

onMounted(async () => {
  await refreshCosts()
  try {
    await refresh()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})

async function runIngest(transcriptId: string): Promise<void> {
  busyIngest.value = transcriptId
  error.value = null
  try {
    await ingestTranscript(transcriptId)
    await refresh()
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  } finally {
    busyIngest.value = null
    await refreshCosts()
  }
}

async function onDecide(draftId: string, action: DecisionAction): Promise<void> {
  error.value = null
  try {
    await decide(draftId, action, 'plant-manager')
    await refresh()
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  }
}

async function ask(): Promise<void> {
  busyAsk.value = true
  error.value = null
  try {
    outcome.value = await askQuestion(question.value)
    gaps.value = await fetchGaps()
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  } finally {
    busyAsk.value = false
    await refreshCosts()
  }
}

function resolver(refId: string): Promise<string> {
  return resolveRef(refId).then((r) => r.resolved)
}
</script>

<template>
  <header class="topbar">
    <h1>Knowledge Capture</h1>
    <span v-if="costsError" class="error">cost meter unavailable</span>
    <CostMeter v-else :calls="costs.calls" :total-nok="costs.total_nok" />
  </header>
  <main>
    <p class="muted">
      Interviews with a retiring senior operator, structured into cited, searchable knowledge
      about the fleet — knowledge about assets, never metrics about people. All content synthetic.
    </p>
    <p v-if="error" class="error">{{ error }}</p>

    <h2>Ask the corpus</h2>
    <form class="query-row" @submit.prevent="ask">
      <input
        v-model="question"
        type="text"
        aria-label="Technician question"
        placeholder="e.g. Vibration went up right after greasing P-101"
      />
      <button :disabled="busyAsk" type="submit">
        {{ busyAsk ? 'Searching…' : 'Ask' }}
      </button>
    </form>
    <AnswerCard v-if="outcome" :outcome="outcome" :resolver="resolver" />

    <h2>Interviews</h2>
    <ul class="transcripts">
      <li v-for="t in transcripts" :key="t.transcript_id" class="transcript">
        <span class="t-meta">
          <strong>{{ t.title }}</strong> — {{ t.operator }}, {{ t.interview_date }} ({{
            t.spans
          }} passages)
        </span>
        <template v-if="draftsBySubject[t.transcript_id]">
          <HitlGate
            :status="draftsBySubject[t.transcript_id]!.status"
            @decide="(action) => onDecide(draftsBySubject[t.transcript_id]!.draft_id, action)"
          />
        </template>
        <button
          v-else
          class="ingest"
          :disabled="busyIngest !== null"
          @click="runIngest(t.transcript_id)"
        >
          {{ busyIngest === t.transcript_id ? 'Agent structuring…' : 'Ingest' }}
        </button>
      </li>
    </ul>

    <h2>Knowledge browser</h2>
    <KnowledgeBrowser :entries="entries" :resolver="resolver" />

    <h2>Gap report</h2>
    <GapAgenda :gaps="gaps" />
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
  margin: 1.5rem 0 0.5rem;
}
.query-row {
  display: flex;
  gap: 0.5rem;
  margin: 0.5rem 0 0.75rem;
}
input {
  flex: 1;
  padding: 0.6rem 0.8rem;
  border: 1px solid #cfd8dc;
  border-radius: 6px;
  font-size: 0.95rem;
}
button[type='submit'],
.ingest {
  padding: 0.5rem 1.1rem;
  border-radius: 6px;
  border: none;
  background: #1565c0;
  color: white;
  font-weight: 600;
  cursor: pointer;
}
button[type='submit']:disabled,
.ingest:disabled {
  background: #90a4ae;
  cursor: wait;
}
.transcripts {
  list-style: none;
  margin: 0;
  padding: 0;
}
.transcript {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 0.6rem 0.9rem;
  margin-bottom: 0.5rem;
}
.t-meta {
  font-size: 0.9rem;
  color: #37474f;
}
</style>
