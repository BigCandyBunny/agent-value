<script setup lang="ts">
import type { Bid } from '@/api/procurement'

defineProps<{ bids: Bid[]; selectedSupplierId: string | null }>()
</script>

<template>
  <div class="negotiation-tree">
    <article
      v-for="(bid, i) in bids"
      :key="bid.supplier_id"
      class="thread"
      :class="{
        selected: bid.supplier_id === selectedSupplierId,
        blocked: !bid.gate_verdict.passed,
      }"
    >
      <header>
        <strong>#{{ i + 1 }} {{ bid.supplier_id }}</strong>
        <span v-if="bid.supplier_id === selectedSupplierId" class="badge"> selected by gate </span>
        <span v-else-if="!bid.gate_verdict.passed" class="badge badge-blocked">
          blocked by gate
        </span>
      </header>
      <p class="rationale">{{ bid.rationale }}</p>
      <div class="email">
        <p class="email-flag">draft — not sent</p>
        <p class="subject">{{ bid.outreach_email.subject }}</p>
        <pre>{{ bid.outreach_email.body }}</pre>
      </div>
      <ul v-if="bid.gate_verdict.reasons.length" class="reasons">
        <li v-for="reason in bid.gate_verdict.reasons" :key="reason">{{ reason }}</li>
      </ul>
    </article>
  </div>
</template>

<style scoped>
.negotiation-tree {
  display: grid;
  gap: 0.75rem;
}
.thread {
  border: 1px solid #eceff1;
  border-left-width: 4px;
  border-radius: 6px;
  padding: 0.75rem;
  background: white;
}
.thread.selected {
  border-left-color: #1e7e34;
}
.thread.blocked {
  border-left-color: #b02a37;
}
header {
  display: flex;
  gap: 0.6rem;
  align-items: baseline;
}
.badge {
  font-size: 0.7rem;
  font-weight: 700;
  text-transform: uppercase;
  color: #1e7e34;
}
.badge-blocked {
  color: #b02a37;
}
.rationale {
  color: #37474f;
  margin: 0.4rem 0;
}
.email {
  background: #fafafa;
  border-radius: 4px;
  padding: 0.5rem;
}
.email-flag {
  font-size: 0.7rem;
  text-transform: uppercase;
  color: #b26a00;
  margin: 0 0 0.3rem;
  font-weight: 700;
}
.subject {
  font-weight: 600;
  margin: 0 0 0.3rem;
}
pre {
  white-space: pre-wrap;
  margin: 0;
  font-size: 0.85rem;
}
.reasons {
  color: #b02a37;
  font-size: 0.85rem;
  margin: 0.5rem 0 0;
}
</style>
