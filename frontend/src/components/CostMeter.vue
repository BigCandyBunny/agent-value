<script setup lang="ts">
import { computed } from 'vue'

import { formatNok } from '@/lib/format'

const props = defineProps<{ calls: number; totalNok: string }>()

const total = computed(() => formatNok(props.totalNok))
</script>

<template>
  <span class="cost-meter" title="Model cost this session (Claude API, list prices)">
    <strong>{{ total }}</strong>
    <span class="calls">· {{ calls }} calls</span>
  </span>
</template>

<style scoped>
.cost-meter {
  font-variant-numeric: tabular-nums;
  color: #37474f;
}
.calls {
  color: #78909c;
  margin-left: 0.3rem;
}
</style>
