<script setup lang="ts">
defineProps<{ status: string }>()
</script>

<template>
  <span class="pill" :class="`pill-${status}`">{{ status }}</span>
</template>

<style scoped>
.pill {
  display: inline-block;
  padding: 0.15rem 0.6rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.pill-ok {
  background: #e6f4ea;
  color: #1e7e34;
}
.pill-alert {
  background: #fdecea;
  color: #b02a37;
}
.pill-no-data {
  background: #eceff1;
  color: #546e7a;
  border: 1px dashed #90a4ae;
}
.pill-pending {
  background: #fff3e0;
  color: #b26a00;
}
.pill-approved {
  background: #e6f4ea;
  color: #1e7e34;
}
.pill-rejected {
  background: #fdecea;
  color: #b02a37;
}
.pill-open {
  background: #fff3e0;
  color: #b26a00;
}
.pill-sourcing {
  background: #e3f2fd;
  color: #1565c0;
}
.pill-resolved {
  background: #e6f4ea;
  color: #1e7e34;
}
</style>
