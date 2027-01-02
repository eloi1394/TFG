<script setup>
import { computed, ref, watch } from 'vue'
import { useDisplay } from 'vuetify'
import { useRoute } from 'vue-router'
import { api, errorMessage } from '@/api'
import { DAYS, formatDate, hours, pct } from '@/format'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import ProgressRing from '@/components/ui/ProgressRing.vue'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// S13 Week results (US25, UC3 step 5): per member completion %, minutes planned vs done and drift from the
// agreed split; the missed tasks; the overloaded mark. Calculated by the server, never stored.
// /results/:weekId. The list of every closed week is /results (HistoryView, U7).
const route = useRoute()
const week = ref(null)
const results = ref(null)
const error = ref('')
const colorOf = useMemberColors()
const { xs } = useDisplay()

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
  if (m.done_pct === null) return 'Nothing done'
  return `${pct(m.done_pct)} of the work · agreed ${m.share_pct} ± ${results.value.tolerance_pct} %`
}
function driftNote(m) {
  if (m.drift_pct === null) return ''
  if (m.within_tolerance) return 'in range'
  return m.drift_pct > 0 ? `${m.drift_pct} points above the agreed share` : `${-m.drift_pct} points below the agreed share`
}
</script>

<template>
  <v-alert v-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>

  <LoadingBlock v-else-if="!results" label="Loading the results" type="heading, image, list-item-two-line" />

  <template v-else>
    <PageHeader title="Results" :eyebrow="`Week of ${formatDate(week.start_date)}`">
      <template #meta>
        <v-chip size="small" color="primary" variant="tonal">{{ closed ? 'Closed' : 'Still running' }}</v-chip>
        <v-chip v-if="results.overloaded" size="small" color="warning" variant="tonal" prepend-icon="mdi-alert-outline">
          A busy week
        </v-chip>
      </template>
      <template #actions>
        <v-btn :to="{ name: 'results' }" variant="text" color="primary" prepend-icon="mdi-arrow-left">All weeks</v-btn>
      </template>
    </PageHeader>

    <!-- audit: one strip of figures, the members as a table, the missed tasks beside it -->
    <v-card class="pa-5 mb-2 d-flex flex-wrap column-gap-8 row-gap-2" data-testid="week-figures">
      <div>
        <p class="text-body-small text-secondary">Tasks done</p>
        <p class="text-title-large font-weight-bold">
          {{ results.tasks_done }} of {{ results.tasks_planned }}
          <span v-if="results.completion_pct !== null" class="text-body-medium text-secondary">
            · {{ pct(results.completion_pct) }}</span>
        </p>
      </div>
      <div>
        <p class="text-body-small text-secondary">Time done</p>
        <p class="text-title-large font-weight-bold">{{ hours(results.done_min) }} of {{ hours(results.planned_min) }}</p>
      </div>
    </v-card>

    <v-row dense>
      <v-col cols="12" lg="8">
        <v-card class="pa-5 h-100">
          <h2 class="text-title-large mb-2">Who did what</h2>
          <!-- phone: one block per member instead of a table too wide for the screen -->
          <div v-if="xs">
            <div v-for="m in results.members" :key="m.user_id" class="member-block">
              <div class="d-flex align-center ga-2 mb-1">
                <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="28" />
                <span class="font-weight-medium">{{ m.display_name }}</span>
                <v-spacer />
                <span class="text-body-medium">
                  {{ m.completion_pct === null ? '–' : `${Math.round(m.completion_pct)} %` }} done
                </span>
              </div>
              <p class="text-body-small text-secondary">
                {{ m.tasks_done }} of {{ m.tasks_planned }} tasks · {{ m.done_min }} / {{ m.planned_min }} min
              </p>
              <p class="text-body-small">{{ driftText(m) }}</p>
              <p v-if="driftNote(m)" class="text-body-small" :class="m.within_tolerance ? 'text-success' : 'text-warning'">
                <v-icon :icon="m.within_tolerance ? 'mdi-check-circle-outline' : 'mdi-alert-outline'" size="x-small"
                        aria-hidden="true" />
                {{ driftNote(m) }}
              </p>
            </div>
          </div>
          <div v-else class="table-scroll">
            <v-table class="results-table">
              <caption class="sr-only">Each member's tasks and minutes done, and their share of the work against the agreed one</caption>
              <thead>
                <tr>
                  <th scope="col">Member</th>
                  <th scope="col">Done</th>
                  <th scope="col">Tasks</th>
                  <th scope="col">Minutes</th>
                  <th scope="col">Share of the work</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="m in results.members" :key="m.user_id">
                  <th scope="row">
                    <div class="d-flex align-center ga-2">
                      <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="28" />
                      <span class="font-weight-medium">{{ m.display_name }}</span>
                    </div>
                  </th>
                  <td>
                    <div class="d-flex align-center ga-2">
                      <ProgressRing :value="m.completion_pct ?? 0" :size="28" :thickness="4" :color="colorOf(m.user_id).solid"
                                    :label="m.completion_pct === null ? `${m.display_name}: no tasks planned`
                                      : `${m.display_name}: ${pct(m.completion_pct)} done`"><span /></ProgressRing>
                      <span aria-hidden="true">{{ m.completion_pct === null ? '–' : `${Math.round(m.completion_pct)} %` }}</span>
                    </div>
                  </td>
                  <td>{{ m.tasks_done }} of {{ m.tasks_planned }}</td>
                  <td>{{ m.done_min }} / {{ m.planned_min }} min</td>
                  <td>
                    <div>{{ driftText(m) }}</div>
                    <div v-if="driftNote(m)" class="text-body-small" :class="m.within_tolerance ? 'text-success' : 'text-warning'">
                      <v-icon :icon="m.within_tolerance ? 'mdi-check-circle-outline' : 'mdi-alert-outline'" size="x-small"
                              aria-hidden="true" />
                      {{ driftNote(m) }}
                    </div>
                  </td>
                </tr>
              </tbody>
            </v-table>
          </div>
        </v-card>
      </v-col>

      <v-col cols="12" lg="4">
        <v-card class="pa-5 h-100">
          <h2 class="text-title-large mb-2">{{ closed ? 'Missed tasks' : 'Not done yet' }}</h2>
          <p v-if="!results.missed.length" class="text-body-medium">None.</p>
          <v-list v-else density="compact" class="pa-0">
            <v-list-item v-for="t in results.missed" :key="t.assignment_id" class="px-0">
              <v-list-item-title>{{ t.task_name }} · {{ t.duration_min }} min</v-list-item-title>
              <v-list-item-subtitle>{{ t.display_name }}, {{ DAYS[t.weekday] }}</v-list-item-subtitle>
            </v-list-item>
          </v-list>
        </v-card>
      </v-col>
    </v-row>
  </template>
</template>

<style scoped>
.member-block + .member-block {
  border-top: 1px solid #dad7ee;
  margin-top: 8px;
  padding-top: 8px;
}
.table-scroll {
  overflow-x: auto;
}
.results-table th,
.results-table td {
  vertical-align: middle;
}
</style>
