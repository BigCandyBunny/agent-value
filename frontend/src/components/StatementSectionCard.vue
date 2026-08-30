<script setup lang="ts">
import type { StatementSection } from '@/api/transparency'
import HitlGate from '@/components/HitlGate.vue'
import SourcePopover from '@/components/SourcePopover.vue'

const props = defineProps<{
  section: StatementSection
  resolver?: (ref: string) => Promise<string>
}>()
const emit = defineEmits<{ decide: [draftId: string, action: 'approved' | 'rejected'] }>()

function onDecide(action: 'approved' | 'rejected'): void {
  emit('decide', props.section.draft_id, action)
}
</script>

<template>
  <article class="section-card" :class="{ unsigned: section.status !== 'approved' }">
    <span v-if="section.status !== 'approved'" class="watermark">DRAFT</span>
    <h3>{{ section.title }}</h3>
    <ol class="claims">
      <li v-for="(claim, i) in section.claims" :key="i" class="claim">
        <span class="claim-text">{{ claim.text }}</span>
        <span class="claim-sources">
          <SourcePopover
            v-for="src in claim.sources"
            :key="src.ref"
            :ref-id="src.ref"
            :frozen="src.resolved"
            :resolver="resolver"
          />
        </span>
      </li>
    </ol>
    <div class="gate-row">
      <HitlGate :status="section.status" @decide="onDecide" />
    </div>
  </article>
</template>

<style scoped>
.section-card {
  position: relative;
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 1rem 1.25rem;
  margin-bottom: 1rem;
  overflow: hidden;
}
.section-card.unsigned {
  border-style: dashed;
}
.watermark {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%) rotate(-24deg);
  font-size: 4.5rem;
  font-weight: 800;
  letter-spacing: 0.3em;
  color: rgb(176 42 55 / 9%);
  pointer-events: none;
  user-select: none;
}
h3 {
  margin: 0 0 0.6rem;
}
.claims {
  margin: 0;
  padding-left: 1.25rem;
}
.claim {
  margin-bottom: 0.5rem;
}
.claim-text {
  margin-right: 0.4rem;
}
.gate-row {
  margin-top: 0.9rem;
}
</style>
