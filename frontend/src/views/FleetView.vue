<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchAssets } from '@/api/client'
import type { Asset } from '@/api/types'
import StatusPill from '@/components/StatusPill.vue'

defineEmits<{ select: [assetId: string] }>()

const assets = ref<Asset[] | null>(null)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    assets.value = await fetchAssets()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})
</script>

<template>
  <section>
    <h2>Fleet</h2>
    <p v-if="error" class="error">Failed to load fleet: {{ error }}</p>
    <p v-else-if="assets === null" class="muted">Loading…</p>
    <p v-else-if="assets.length === 0" class="muted">No assets seeded.</p>
    <div v-else class="grid">
      <button
        v-for="asset in assets"
        :key="asset.asset_id"
        class="card"
        :class="{ alert: asset.status === 'alert' }"
        @click="$emit('select', asset.asset_id)"
      >
        <header>
          <strong>{{ asset.asset_id }}</strong>
          <StatusPill :status="asset.status" />
        </header>
        <dl>
          <div>
            <dt>vibration</dt>
            <dd>
              {{ asset.latest_vib_rms === null ? '—' : asset.latest_vib_rms.toFixed(2) }}
              mm/s
            </dd>
          </div>
          <div>
            <dt>temperature</dt>
            <dd>
              {{ asset.latest_temp_c === null ? '—' : asset.latest_temp_c.toFixed(1) }}
              °C
            </dd>
          </div>
        </dl>
      </button>
    </div>
  </section>
</template>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 1rem;
}
.card {
  text-align: left;
  background: white;
  border: 1px solid #eceff1;
  border-radius: 8px;
  padding: 1rem;
  cursor: pointer;
}
.card.alert {
  border-color: #b02a37;
  box-shadow: 0 0 0 1px #b02a37;
}
.card header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.5rem;
}
dl {
  margin: 0;
}
dl div {
  display: flex;
  justify-content: space-between;
}
dt {
  color: #78909c;
}
dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
}
</style>
