<script setup>
// The top of a page: a small line above (e.g. the dates), the title, chips next to it, actions on the right,
// and a short explanation below (default slot). On a phone the actions wrap under the title.
defineProps({
  title: { type: String, required: true },
  eyebrow: { type: String, default: '' },
})
</script>

<template>
  <header class="page-header mb-3">
    <p v-if="eyebrow" class="text-body-medium text-secondary font-weight-medium mb-1">{{ eyebrow }}</p>
    <div class="d-flex align-center flex-wrap ga-3">
      <h1 class="page-title font-weight-bold">{{ title }}</h1>
      <div v-if="$slots.meta" class="d-flex flex-wrap ga-2"><slot name="meta" /></div>
      <v-spacer />
      <div v-if="$slots.actions" class="d-flex flex-wrap ga-2"><slot name="actions" /></div>
    </div>
    <div v-if="$slots.default" class="text-body-medium text-secondary mt-1"><slot /></div>
  </header>
</template>

<style scoped>
.page-title {
  font-size: 1.25rem;
  line-height: 1.3;
}
</style>
