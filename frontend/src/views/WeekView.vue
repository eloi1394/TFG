<script setup>
import { computed, onMounted } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { errorMessage } from '@/api'

// "This week": the entry point of the weekly flow (planning-flow-outline.md). For now it shows where the
// week is; the screens behind each step are added block by block (CA3 coding plan).
const session = useSessionStore()
const week = useWeekStore()

onMounted(() => week.refresh())

const startDate = computed(() =>
  week.current
    ? new Date(`${week.current.start_date}T00:00:00`).toLocaleDateString(undefined,
      { weekday: 'long', day: 'numeric', month: 'long' })
    : '')

const nextStep = computed(() => {
  if (!week.current) {
    return session.isAdmin
      ? 'Start the week to set up its tasks and plan.'
      : 'An admin of the household will start the week.'
  }
  if (week.current.status === 'draft') {
    return 'The week is being prepared: free time, tasks and the plan.'
  }
  return 'The plan is confirmed. Tick your tasks as you do them.'
})
</script>

<template>
  <v-card class="pa-5" elevation="1">
    <h1 class="text-title-large mb-3">This week</h1>

    <v-progress-linear v-if="!week.loaded" indeterminate aria-label="Loading the week" />

    <v-alert v-else-if="week.error" type="error" variant="tonal">{{ errorMessage(week.error) }}</v-alert>

    <template v-else>
      <p class="mb-2">
        <v-chip :color="week.current ? 'primary' : undefined" variant="tonal" size="small" class="mr-2">
          {{ week.statusLabel }}
        </v-chip>
        <span v-if="week.current">Week of {{ startDate }}</span>
        <span v-else>No week has been started yet.</span>
      </p>
      <p class="text-body-medium text-medium-emphasis">{{ nextStep }}</p>
    </template>
  </v-card>
</template>
