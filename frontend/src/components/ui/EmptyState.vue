<script setup>
// What a page or card shows when there's nothing yet, with the next step in the actions slot.
defineProps({
  title: { type: String, required: true },
  icon: { type: String, default: 'mdi-sprout-outline' },
})
</script>

<template>
  <div class="empty-state text-center py-6 px-4">
    <div class="empty-state-icon mb-3"><v-icon :icon="icon" size="28" color="primary" aria-hidden="true" /></div>
    <p class="text-title-medium font-weight-semibold mb-1">{{ title }}</p>
    <div v-if="$slots.default" class="text-body-medium text-secondary mb-3"><slot /></div>
    <div v-if="$slots.actions" class="d-flex flex-wrap justify-center ga-2"><slot name="actions" /></div>
  </div>
</template>

<style scoped>
.empty-state-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: #e3e0f7;
}
</style>
