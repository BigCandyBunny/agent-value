<script setup lang="ts">
import { ref } from 'vue'

const props = defineProps<{
  refId: string
  frozen: string | null
  resolver?: (ref: string) => Promise<string>
}>()

const open = ref(false)
const liveText = ref<string | null>(null)
const liveError = ref<string | null>(null)
const checked = ref(false)

async function toggle(): Promise<void> {
  open.value = !open.value
  if (!open.value || checked.value || props.resolver === undefined) return
  checked.value = true
  try {
    liveText.value = await props.resolver(props.refId)
  } catch (e) {
    // A failed live check must be visible — never fall back silently to
    // the frozen text as if it had been verified.
    liveError.value = e instanceof Error ? e.message : String(e)
  }
}
</script>

<template>
  <span class="source-popover">
    <button class="ref-chip" type="button" @click="toggle">{{ refId }}</button>
    <span v-if="open" class="popover">
      <span class="frozen">{{ frozen ?? 'no frozen source stored' }}</span>
      <span v-if="liveText" class="live">live: {{ liveText }}</span>
      <span v-else-if="liveError" class="live-error">
        live check failed: {{ liveError }}
      </span>
    </span>
  </span>
</template>

<style scoped>
.source-popover {
  position: relative;
  display: inline-block;
}
.ref-chip {
  font-family: ui-monospace, monospace;
  font-size: 0.72rem;
  background: #f5f7f8;
  border: 1px solid #cfd8dc;
  border-radius: 4px;
  padding: 0 0.35rem;
  color: #1565c0;
  cursor: pointer;
  margin-right: 0.25rem;
}
.popover {
  position: absolute;
  left: 0;
  top: 1.5rem;
  z-index: 10;
  display: block;
  width: 26rem;
  max-width: 70vw;
  background: white;
  border: 1px solid #cfd8dc;
  border-radius: 6px;
  box-shadow: 0 4px 12px rgb(0 0 0 / 12%);
  padding: 0.6rem 0.75rem;
  font-size: 0.8rem;
  color: #37474f;
}
.frozen {
  display: block;
}
.live {
  display: block;
  margin-top: 0.4rem;
  color: #1e7e34;
}
.live-error {
  display: block;
  margin-top: 0.4rem;
  color: #b02a37;
}
</style>
