<script setup>
import { useWeekStore } from '@/stores/week'

// Decision 5: a warning before an edit discards the generated plan of a draft week.
const week = useWeekStore()
</script>

<template>
  <v-alert v-if="week.hasDraftPlan" type="warning" variant="tonal" class="mb-4" role="status">
    A plan has already been generated for this week. Saving a change here discards it, and an admin has to
    generate it again.
  </v-alert>
</template>
