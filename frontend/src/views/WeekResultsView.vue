<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, errorMessage } from '@/api'
import { DAYS, formatDate, hours, pct } from '@/format'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import ProgressRing from '@/components/ui/ProgressRing.vue'
import StatCard from '@/components/ui/StatCard.vue'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// S13 Week results (US25, UC3 step 5): per member completion %, minutes planned vs done and drift from the
// agreed split; the missed tasks; the overloaded mark. Calculated by the server, never stored.
// /results/:weekId. The list of every closed week is /results (HistoryView, U7).
const route = useRoute()
const week = ref(null)
const results = ref(null)
const error = ref('')
const colorOf = useMemberColors()

async function load(weekId) {
  week.value = null
  results.value = null
  error.value = ''
  try {
    const id = Number(weekId)
    ;[week.value, results.value] = await Promise.all([api.week(id), api.results(id)])
  } catch (e) {
    error.value = errorMessage(e)
  }
}
// the page is reused when going from one week's results to another's, so follow the address
watch(() => route.params.weekId, load, { immediate: true })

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

  <LoadingBlock v-else-if="!results" label="Loading the results" type="heading, image, list-item-two-line" />

  <template v-else>
    <PageHeader :title="`Results of the week of ${formatDate(week.start_date)}`">
      <template #meta>
        <v-chip size="small" color="primary" variant="tonal">{{ closed ? 'Closed' : 'Still running' }}</v-chip>
        <v-chip v-if="results.overloaded" size="small" color="warning" variant="tonal" prepend-icon="mdi-alert-outline">
          A busy week
        </v-chip>
      </template>
      <p v-if="results.overloaded">
        The plan of this week was confirmed although the tasks didn't fit everyone's free time.
      </p>
    </PageHeader>

    <v-row class="mb-2">
      <v-col cols="12" sm="6">
        <StatCard tone="primary" label="Tasks done" :value="`${results.tasks_done} of ${results.tasks_planned}`"
                  :hint="results.completion_pct !== null ? `${pct(results.completion_pct)} of the week's tasks` : ''" />
      </v-col>
      <v-col cols="12" sm="6">
        <StatCard label="Time done" :value="`${hours(results.done_min)} of ${hours(results.planned_min)}`" />
      </v-col>
    </v-row>

    <v-row>
      <v-col v-for="m in results.members" :key="m.user_id" cols="12" sm="6">
        <v-card class="pa-5 h-100">
          <div class="d-flex align-center ga-3 mb-4">
            <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="36" />
            <h2 class="text-title-large">{{ m.display_name }}</h2>
          </div>
          <div class="d-flex align-center ga-4 mb-3">
            <ProgressRing :value="m.completion_pct ?? 0" :size="80" :color="colorOf(m.user_id).solid"
                          :label="m.completion_pct === null ? `${m.display_name}: no tasks planned`
                            : `${m.display_name}: ${pct(m.completion_pct)} done`">
              {{ m.completion_pct === null ? '–' : `${Math.round(m.completion_pct)}%` }}
            </ProgressRing>
            <div>
              <p class="text-body-medium">{{ m.tasks_done }} of {{ m.tasks_planned }} tasks done</p>
              <p class="text-body-medium text-secondary">{{ m.done_min }} of {{ m.planned_min }} min planned</p>
            </div>
          </div>
          <p class="text-body-medium">{{ driftText(m) }}</p>
          <p v-if="driftNote(m)" class="text-body-small" :class="m.within_tolerance ? 'text-success' : 'text-warning'">
            <v-icon :icon="m.within_tolerance ? 'mdi-check-circle-outline' : 'mdi-alert-outline'" size="small"
                    aria-hidden="true" />
            {{ driftNote(m) }}
          </p>
        </v-card>
      </v-col>
    </v-row>

    <v-card class="pa-5 mt-4">
      <h2 class="text-title-large mb-2">{{ closed ? 'Missed tasks' : 'Not done yet' }}</h2>
      <p v-if="!results.missed.length" class="text-body-medium">None: every task was done.</p>
      <v-list v-else density="compact" class="pa-0">
        <v-list-item v-for="t in results.missed" :key="t.assignment_id" class="px-0">
          <v-list-item-title>{{ t.task_name }} · {{ t.duration_min }} min</v-list-item-title>
          <v-list-item-subtitle>{{ t.display_name }}, {{ DAYS[t.weekday] }}</v-list-item-subtitle>
        </v-list-item>
      </v-list>
    </v-card>

    <v-btn :to="{ name: 'results' }" color="primary" variant="tonal" class="mt-4" prepend-icon="mdi-arrow-left">
      All weeks
    </v-btn>
  </template>
</template>

