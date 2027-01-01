<script setup>
// What a page or card shows while its data loads (U10): grey shapes in the layout's place instead of a bar, so the
// page doesn't jump when the data arrives. The label is read out by screen readers.
defineProps({
  label: { type: String, required: true },
  type: { type: String, default: 'heading, paragraph, paragraph' },
})
</script>

<template>
  <v-skeleton-loader :type="type" :loading-text="label" class="loading-block" color="transparent" />
</template>

<style scoped>
.loading-block {
  border-radius: 20px;
}
</style>
