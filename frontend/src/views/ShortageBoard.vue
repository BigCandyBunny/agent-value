<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchShortages, type Shortage } from '@/api/procurement'
import StatusPill from '@/components/StatusPill.vue'

defineEmits<{ select: [shortage: Shortage] }>()

const shortages = ref<Shortage[] | null>(null)
const error = ref<string | null>(null)

onMounted(async () => {
  try {
    shortages.value = await fetchShortages()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})
</script>

<template>
  <section>
    <h2>Shortages</h2>
    <p v-if="error" class="error">Failed to load shortages: {{ error }}</p>
    <p v-else-if="shortages === null" class="muted">Loading…</p>
    <p v-else-if="shortages.length === 0" class="muted">No shortages seeded.</p>
    <div v-else class="grid">
      <button
        v-for="s in shortages"
        :key="s.shortage_id"
        class="card"
        :class="{ open: s.status === 'open' }"
        @click="$emit('select', s)"
      >
        <header>
          <strong>{{ s.commodity }}</strong>
          <StatusPill :status="s.status" />
        </header>
        <p>{{ s.quantity }} units · needed within {{ s.needed_by_days }} days</p>
        <p class="muted">{{ s.shortage_id }}</p>
      </button>
    </div>
  </section>
</template>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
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
.card.open {
  border-color: #b26a00;
  box-shadow: 0 0 0 1px #b26a00;
}
.card header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.5rem;
}
p {
  margin: 0.2rem 0;
}
</style>
