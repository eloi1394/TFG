<script setup>
// One figure with its label, e.g. "Tasks done · 15 of 18". `tone="primary"` is the indigo highlight card.
defineProps({
  label: { type: String, required: true },
  value: { type: String, required: true },
  hint: { type: String, default: '' },
  tone: { type: String, default: 'default', validator: (v) => ['default', 'primary'].includes(v) },
})
</script>

<template>
  <v-card :color="tone === 'primary' ? 'primary' : 'surface'" class="pa-5 h-100">
    <p class="text-body-medium font-weight-medium" :class="tone === 'primary' ? 'stat-muted' : 'text-secondary'">
      {{ label }}
    </p>
    <p class="text-headline-small font-weight-bold my-1 stat-value">{{ value }}</p>
    <p v-if="hint" class="text-body-small" :class="tone === 'primary' ? 'stat-muted' : 'text-secondary'">{{ hint }}</p>
    <slot />
  </v-card>
</template>

<style scoped>
.stat-value {
  font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
}
.stat-muted {
  color: #d6d3f5; /* 9.4:1 on the indigo card */
}
</style>
