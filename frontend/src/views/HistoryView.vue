<script setup>
import { onMounted, ref } from 'vue'
import { api, errorMessage } from '@/api'
import { formatDate, pct } from '@/format'
import { useMemberColors } from '@/memberColors'
import EmptyState from '@/components/ui/EmptyState.vue'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatCard from '@/components/ui/StatCard.vue'
import TrendBars from '@/components/TrendBars.vue'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// Results (U7, US26 "see past weeks' results, so that we can see trends"): light progress (weeks in a row,
// weeks mostly done; no points), the trend of the last weeks, and every closed week, newest first, with its
// completion and whether the split held. One week's details are /results/:weekId (WeekResultsView).
const colorOf = useMemberColors()
const history = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    history.value = await api.history()
  } catch (e) {
    error.value = errorMessage(e)
  }
})

const weekOf = (iso) => formatDate(iso, { day: 'numeric', month: 'long', year: 'numeric' })
const weeksText = (n) => (n === 1 ? '1 week' : `${n} weeks`)
function driftText(m) {
  if (m.drift_pct === null) return `${m.display_name}: nothing done`
  if (m.within_tolerance) return `${m.display_name}: as agreed`
  return `${m.display_name}: ${m.drift_pct > 0 ? '+' : '−'}${Math.abs(m.drift_pct)} points`
}
</script>

<template>
  <PageHeader title="Results">Every closed week, newest first. Open one to see who did what.</PageHeader>

  <v-alert v-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>

  <LoadingBlock v-else-if="!history" label="Loading the results" type="heading, image, list-item-two-line, list-item-two-line" />

  <v-card v-else-if="!history.weeks.length" class="pa-5">
    <EmptyState title="No results yet." icon="mdi-chart-donut">
      A week's results appear here once an admin closes it.
    </EmptyState>
  </v-card>

  <template v-else>
    <v-row class="mb-2">
      <v-col cols="12" sm="6">
        <StatCard tone="primary" label="Weeks in a row" :value="weeksText(history.streaks.weeks_in_a_row)"
                  hint="Closed one after another, with no week skipped" />
      </v-col>
      <v-col cols="12" sm="6">
        <StatCard label="Mostly done" :value="weeksText(history.streaks.weeks_mostly_done)"
                  :hint="`The latest weeks in a row with ${history.streaks.mostly_done_pct} % or more of the tasks done`" />
      </v-col>
    </v-row>

    <v-card v-if="history.weeks.length > 1" class="pa-5 mb-4">
      <h2 class="text-title-large font-weight-bold mb-3">Tasks done, week by week</h2>
      <TrendBars :weeks="history.weeks" />
    </v-card>

    <v-card class="pa-2" tag="section" aria-label="Closed weeks">
      <v-list lines="two" class="py-0" role="none">
        <v-list-item v-for="w in history.weeks" :key="w.week_id"
                     :to="{ name: 'week-results', params: { weekId: w.week_id } }" class="py-3">
          <v-list-item-title class="font-weight-semibold">Week of {{ weekOf(w.start_date) }}</v-list-item-title>
          <v-list-item-subtitle class="history-sub">
            <span>{{ w.tasks_done }} of {{ w.tasks_planned }} tasks done
              <template v-if="w.completion_pct !== null">({{ pct(w.completion_pct) }})</template></span>
            <span v-if="w.split_held === true" class="text-success">
              <v-icon icon="mdi-check-circle-outline" size="small" aria-hidden="true" /> split held
            </span>
            <span v-else-if="w.split_held === false" class="text-warning">
              <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" /> split not held
            </span>
            <span v-if="w.overloaded" class="text-warning">
              <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" /> busy week
            </span>
          </v-list-item-subtitle>
          <div class="d-flex flex-wrap ga-2 mt-2">
            <span v-for="m in w.members" :key="m.user_id" class="drift-pill"
                  :style="{ background: colorOf(m.user_id).tint, color: colorOf(m.user_id).fg }">
              <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="20" />
              {{ driftText(m) }}
              <v-icon v-if="m.drift_pct !== null && !m.within_tolerance" icon="mdi-alert-outline" size="x-small"
                      aria-hidden="true" />
            </span>
          </div>
          <template #append><v-icon icon="mdi-chevron-right" aria-hidden="true" /></template>
        </v-list-item>
      </v-list>
    </v-card>
  </template>
</template>

<style scoped>
.drift-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px 2px 2px;
  border-radius: 999px;
  font-size: 0.8125rem;
  font-weight: 600;
}
.history-sub {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  opacity: 1;
}
</style>
