<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { ApiError, decide, diagnose, fetchDraft, fetchDrafts, fetchTelemetry } from '@/api/client'
import type { DecisionAction, DraftDetail, Telemetry } from '@/api/types'
import HitlGate from '@/components/HitlGate.vue'
import LineChart from '@/components/LineChart.vue'
import ProvenancePanel from '@/components/ProvenancePanel.vue'
import { formatNok } from '@/lib/format'

// Matches DEFAULT_VIB_THRESHOLD in the backend (synthetic manual §4.1).
const VIB_THRESHOLD = 2.5

const props = defineProps<{ assetId: string }>()
const emit = defineEmits<{ back: []; costsChanged: [] }>()

const telemetry = ref<Telemetry | null>(null)
const draft = ref<DraftDetail | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)

async function loadDraft(): Promise<void> {
  const drafts = await fetchDrafts()
  const latest = drafts.find((d) => d.subject_id === props.assetId)
  draft.value = latest ? await fetchDraft(latest.draft_id) : null
}

onMounted(async () => {
  try {
    telemetry.value = await fetchTelemetry(props.assetId)
    await loadDraft()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})

async function runDiagnosis(): Promise<void> {
  busy.value = true
  error.value = null
  try {
    await diagnose(props.assetId)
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
    await decide(draft.value.draft_id, action, 'engineer')
    draft.value = await fetchDraft(draft.value.draft_id)
  } catch (e) {
    error.value = e instanceof ApiError ? e.detail : String(e)
  }
}
</script>

<template>
  <section>
    <button class="back" @click="emit('back')">← fleet</button>
    <h2>{{ assetId }}</h2>
    <p v-if="error" class="error">{{ error }}</p>
    <div class="split">
      <div class="pane">
        <h3>Telemetry</h3>
        <template v-if="telemetry">
          <LineChart
            :hours="telemetry.hours"
            :values="telemetry.vib_rms"
            :threshold="VIB_THRESHOLD"
            unit="vibration RMS, mm/s"
          />
          <LineChart :hours="telemetry.hours" :values="telemetry.temp_c" unit="temperature, °C" />
        </template>
        <p v-else class="muted">Loading…</p>
        <button class="diagnose" :disabled="busy" @click="runDiagnosis">
          {{ busy ? 'Agent investigating…' : 'Run diagnosis' }}
        </button>
      </div>
      <div class="pane">
        <h3>Work-order draft</h3>
        <p v-if="draft === null" class="muted">
          No draft yet — run a diagnosis when the asset breaches its vibration limit.
        </p>
        <article v-else class="draft">
          <p class="hypothesis">{{ draft.payload.root_cause_hypothesis }}</p>
          <p class="confidence">
            confidence {{ (draft.payload.confidence * 100).toFixed(0) }}% · model cost
            {{ formatNok(draft.cost_nok) }}
          </p>
          <h4>Repair steps</h4>
          <ol>
            <li v-for="(step, i) in draft.payload.repair_steps" :key="i">
              {{ step.step }}
              <span class="ref">[{{ step.manual_ref.doc_id }} §{{ step.manual_ref.section }}]</span>
            </li>
          </ol>
          <h4>Parts</h4>
          <ul>
            <li v-for="part in draft.payload.parts" :key="part.part_no">
              {{ part.quantity }} × {{ part.part_no }}
            </li>
          </ul>
          <HitlGate :status="draft.status" @decide="onDecide" />
          <ProvenancePanel :provenance="draft.provenance" />
        </article>
      </div>
    </div>
  </section>
</template>

<style scoped>
.split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.5rem;
}
.pane {
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 1rem;
}
.back {
  background: none;
  border: none;
  color: #1565c0;
  cursor: pointer;
  padding: 0;
}
.diagnose {
  margin-top: 0.75rem;
  padding: 0.5rem 1.1rem;
  border-radius: 6px;
  border: none;
  background: #1565c0;
  color: white;
  font-weight: 600;
  cursor: pointer;
}
.diagnose:disabled {
  background: #90a4ae;
  cursor: wait;
}
.hypothesis {
  font-weight: 600;
}
.confidence {
  color: #78909c;
  font-size: 0.85rem;
}
.ref {
  color: #1565c0;
  font-size: 0.8rem;
}
h4 {
  margin: 0.75rem 0 0.25rem;
  font-size: 0.8rem;
  text-transform: uppercase;
  color: #78909c;
}
</style>
