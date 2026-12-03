<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api, errorMessage } from '@/api'
import { DAYS, formatDate, hours, pct } from '@/format'

// S13 Week results (US25, UC3 step 5): per member completion %, minutes planned vs done and drift from the
// agreed split; the missed tasks; the overloaded mark. Calculated by the server, never stored.
const route = useRoute()
const week = ref(null)
const results = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    const id = Number(route.params.id)
    ;[week.value, results.value] = await Promise.all([api.week(id), api.results(id)])
  } catch (e) {
    error.value = errorMessage(e)
  }
})

const closed = computed(() => results.value?.status === 'closed')

function driftText(m) {
  if (m.done_pct === null) return 'Nothing done, so no share to compare'
  return `Did ${pct(m.done_pct)} of the minutes done, agreed ${m.share_pct} % ± ${results.value.tolerance_pct}`
}
function driftNote(m) {
  if (m.drift_pct === null) return ''
  if (m.within_tolerance) return 'within the agreed range'
  return m.drift_pct > 0 ? `${m.drift_pct} points more than agreed` : `${-m.drift_pct} points less than agreed`
}
</script>

<template>
  <v-alert v-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>
  <v-progress-linear v-else-if="!results" indeterminate aria-label="Loading the results" />

  <template v-else>
    <v-card class="pa-5 mb-4" elevation="1">
      <div class="d-flex align-center flex-wrap ga-2 mb-2">
        <h1 class="text-title-large">Results of the week of {{ formatDate(week.start_date) }}</h1>
        <v-chip size="small" color="primary" variant="tonal">{{ closed ? 'Closed' : 'Still running' }}</v-chip>
        <v-chip v-if="results.overloaded" size="small" color="warning" variant="tonal" prepend-icon="mdi-alert-outline">
          Overloaded
        </v-chip>
      </div>
      <p class="text-body-large">
        {{ results.tasks_done }} of {{ results.tasks_planned }} tasks done
        <span v-if="results.completion_pct !== null">({{ pct(results.completion_pct) }})</span>
        · {{ hours(results.done_min) }} of {{ hours(results.planned_min) }}
      </p>
      <p v-if="results.overloaded" class="text-body-small text-medium-emphasis mt-1">
        The plan of this week was confirmed although the tasks didn't fit everyone's free time.
      </p>
    </v-card>

    <v-row>
      <v-col v-for="m in results.members" :key="m.user_id" cols="12" sm="6">
        <v-card class="pa-5 h-100" elevation="1">
          <h2 class="text-title-medium mb-2">{{ m.display_name }}</h2>
          <p class="mb-1">
            <span class="text-headline-small">{{ m.completion_pct === null ? '–' : pct(m.completion_pct) }}</span>
            <span class="text-body-medium text-medium-emphasis"> done · {{ m.tasks_done }} of {{ m.tasks_planned }} tasks</span>
          </p>
          <p class="text-body-medium mb-3">{{ m.done_min }} of {{ m.planned_min }} min planned</p>
          <p class="text-body-medium">{{ driftText(m) }}</p>
          <p v-if="driftNote(m)" class="text-body-small" :class="m.within_tolerance ? 'ok-text' : 'warn-text'">
            <v-icon :icon="m.within_tolerance ? 'mdi-check-circle-outline' : 'mdi-alert-outline'" size="small"
                    aria-hidden="true" />
            {{ driftNote(m) }}
          </p>
        </v-card>
      </v-col>
    </v-row>

    <v-card class="pa-5 mt-4" elevation="1">
      <h2 class="text-title-medium mb-2">{{ closed ? 'Missed tasks' : 'Not done yet' }}</h2>
      <p v-if="!results.missed.length" class="text-body-medium">None: every task was done.</p>
      <v-list v-else density="compact" class="pa-0">
        <v-list-item v-for="t in results.missed" :key="t.assignment_id" class="px-0">
          <v-list-item-title>{{ t.task_name }} · {{ t.duration_min }} min</v-list-item-title>
          <v-list-item-subtitle>{{ t.display_name }}, {{ DAYS[t.weekday] }}</v-list-item-subtitle>
        </v-list-item>
      </v-list>
    </v-card>

    <v-btn :to="{ name: 'week' }" variant="tonal" class="mt-4">Back to this week</v-btn>
  </template>
</template>

<style scoped>
/* 4.5:1 contrast on white (NF4) */
.ok-text {
  color: #2e7d32;
}
.warn-text {
  color: #9a4a00;
}
</style>
