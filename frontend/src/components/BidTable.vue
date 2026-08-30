<script setup lang="ts">
import type { Bid } from '@/api/procurement'

defineProps<{ bids: Bid[]; selectedSupplierId: string | null }>()
</script>

<template>
  <div>
    <table class="bid-table">
      <thead>
        <tr>
          <th>rank</th>
          <th>supplier</th>
          <th>price</th>
          <th>lead</th>
          <th>gate</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="(bid, i) in bids"
          :key="bid.supplier_id"
          :class="{ selected: bid.supplier_id === selectedSupplierId }"
        >
          <td>{{ i + 1 }}</td>
          <td>
            {{ bid.supplier_id }}
            <span v-if="bid.supplier_id === selectedSupplierId" class="winner">✓ selected</span>
          </td>
          <td>{{ bid.offered_unit_price_nok }} NOK</td>
          <td>{{ bid.lead_time_days }} d</td>
          <td>
            <span v-if="bid.gate_verdict.passed" class="verdict-passed">passed</span>
            <span v-else class="verdict-failed" :title="bid.gate_verdict.reasons.join('; ')">
              blocked
            </span>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="selectedSupplierId === null" class="no-winner">
      no bid passed the gate — nothing can be approved
    </p>
  </div>
</template>

<style scoped>
.bid-table {
  width: 100%;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}
th,
td {
  text-align: left;
  padding: 0.4rem 0.6rem;
  border-bottom: 1px solid #eceff1;
}
th {
  font-size: 0.75rem;
  text-transform: uppercase;
  color: #78909c;
}
tr.selected {
  background: #e6f4ea;
}
.winner {
  color: #1e7e34;
  font-size: 0.8rem;
  margin-left: 0.4rem;
}
.verdict-passed {
  color: #1e7e34;
  font-weight: 600;
}
.verdict-failed {
  color: #b02a37;
  font-weight: 600;
}
.no-winner {
  color: #b02a37;
  font-style: italic;
}
</style>
