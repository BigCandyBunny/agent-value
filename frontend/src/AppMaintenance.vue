<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchCosts } from '@/api/client'
import type { Costs } from '@/api/types'
import CostMeter from '@/components/CostMeter.vue'
import AssetView from '@/views/AssetView.vue'
import FleetView from '@/views/FleetView.vue'

const selectedAsset = ref<string | null>(null)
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
    <h1>Shadow Maintenance Planner</h1>
    <span v-if="costsError" class="error">cost meter unavailable</span>
    <CostMeter v-else :calls="costs.calls" :total-nok="costs.total_nok" />
  </header>
  <main>
    <FleetView v-if="selectedAsset === null" @select="(id) => (selectedAsset = id)" />
    <AssetView
      v-else
      :asset-id="selectedAsset"
      @back="selectedAsset = null"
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
