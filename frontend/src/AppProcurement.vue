<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchCosts } from '@/api/client'
import type { Shortage } from '@/api/procurement'
import type { Costs } from '@/api/types'
import CostMeter from '@/components/CostMeter.vue'
import ShortageBoard from '@/views/ShortageBoard.vue'
import ShortageView from '@/views/ShortageView.vue'

const selected = ref<Shortage | null>(null)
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

onMounted(refreshCosts)
</script>

<template>
  <header class="topbar">
    <h1>Procurement Negotiator</h1>
    <span v-if="costsError" class="error">cost meter unavailable</span>
    <CostMeter v-else :calls="costs.calls" :total-nok="costs.total_nok" />
  </header>
  <main>
    <ShortageBoard v-if="selected === null" @select="(s) => (selected = s)" />
    <ShortageView
      v-else
      :shortage="selected"
      @back="selected = null"
      @costs-changed="refreshCosts"
    />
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
}
</style>
