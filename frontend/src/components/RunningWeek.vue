<script setup>
import { computed, onMounted, ref } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { DAYS_LONG, formatDate, hours, pct, todayIndex as todayIn } from '@/format'
import { myTaskGroups, progressOf } from '@/dashboard'
import ProgressRing from '@/components/ui/ProgressRing.vue'
import TaskCard from '@/components/ui/TaskCard.vue'
import HouseholdWeek from '@/components/HouseholdWeek.vue'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// The dashboard while a week runs (U3, sketch 1; replaces S10 My tasks): Today, Pending (earlier days not ticked
// yet), my progress, the rest of my week, the household week and a link to last week's results.
// A checkbox only on my own tasks (UC3 A1); I can untick until the week is closed.
const session = useSessionStore()
const week = useWeekStore()

const plan = ref(null)
const announcement = ref('') // read out after ticking (U9)
const history = ref(null) // past weeks (U7): last week's % and the streak
const loading = ref(true)
const error = ref('')
const busy = ref(null)

onMounted(async () => {
  try {
    plan.value = await api.plan(week.current.id)
    if (week.lastClosed) history.value = await api.history().catch(() => null)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})

const myId = computed(() => session.user.id)
const me = computed(() => plan.value?.members.find((m) => m.user_id === myId.value))
const today = computed(() => todayIn(week.current.start_date))
const groups = computed(() => myTaskGroups(plan.value?.assignments ?? [], myId.value, today.value))
const mine = computed(() => (plan.value?.assignments ?? []).filter((a) => a.user_id === myId.value))
const myProgress = computed(() => progressOf(mine.value))
const lastWeek = computed(() => history.value?.weeks[0] ?? null)
const inARow = computed(() => history.value?.streaks.weeks_in_a_row ?? 0)
// audit B6: built as one string, so the space between the two parts can't be lost
const lastWeekLine = computed(() => [
  lastWeek.value?.completion_pct != null ? `${pct(lastWeek.value.completion_pct)} done` : 'The last closed week',
  inARow.value > 1 ? `${inARow.value} weeks in a row` : null,
].filter(Boolean).join(' · '))
const weekRunning = computed(() => today.value >= 0 && today.value <= 6)

async function toggle(assignment, done) {
  busy.value = assignment.id
  error.value = ''
  try {
    const saved = await api.tick(week.current.id, assignment.id, done)
    if (saved.done !== assignment.done) week.countTick(saved.done) // the week bar's count
    Object.assign(assignment, saved)
    announcement.value = `${assignment.task_name} marked ${assignment.done ? 'done' : 'not done'}` // U9: screen readers
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <p class="sr-only" role="status" aria-live="polite" data-testid="tick-announcement">{{ announcement }}</p>
  <LoadingBlock v-if="loading" label="Loading the week" type="heading, list-item-two-line, list-item-two-line, list-item-two-line" />

  <template v-else-if="plan">
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" role="alert">{{ error }}</v-alert>

    <v-alert v-if="!me" type="info" variant="tonal" class="mb-4">
      No tasks for you this week: you joined after the plan was confirmed.
    </v-alert>

    <!-- sketch 1: three small cards over the household week (audit: more at a glance) -->
    <v-row v-if="me" dense>
      <!-- Today -->
      <v-col cols="12" md="4">
        <v-card class="pa-5 h-100">
          <h2 class="text-title-large font-weight-bold mb-2">
            {{ weekRunning ? `Today, ${DAYS_LONG[today]}` : today < 0 ? 'The week starts soon' : 'The week is over' }}
          </h2>
          <template v-if="weekRunning">
            <TaskCard v-for="a in groups.today" :key="a.id" :name="a.task_name" :minutes="a.duration_min"
                      :done="a.done" :disabled="busy === a.id" @update:done="toggle(a, $event)">
              <template #status>
                <span v-if="a.done" class="text-body-small text-success font-weight-medium">done by you</span>
              </template>
            </TaskCard>
            <p v-if="!groups.today.length" class="text-body-medium text-secondary d-flex align-center ga-2">
              <v-icon icon="mdi-weather-sunny" aria-hidden="true" /> Nothing for you today.
            </p>
          </template>
          <p v-else-if="today < 0" class="text-body-medium text-secondary">
            Starts {{ formatDate(week.current.start_date, { weekday: 'short', day: 'numeric', month: 'short' }) }}.
          </p>
          <p v-else class="text-body-medium text-secondary">Tick what's left.</p>
        </v-card>
      </v-col>

      <!-- The rest of my week: what's late first, then what's coming -->
      <v-col cols="12" md="4">
        <v-card class="pa-5 h-100">
          <div v-if="groups.pending.length" data-testid="pending" class="mb-3">
            <h2 class="text-title-large font-weight-bold mb-2">
              <v-icon icon="mdi-alert-outline" color="warning" aria-hidden="true" /> Not done yet
            </h2>
            <TaskCard v-for="a in groups.pending" :key="a.id" :name="a.task_name" :minutes="a.duration_min"
                      :done="a.done" :disabled="busy === a.id" :note="DAYS_LONG[a.weekday]"
                      @update:done="toggle(a, $event)" />
          </div>
          <template v-if="groups.later.length">
            <h2 class="text-title-large font-weight-bold mb-2">{{ weekRunning ? 'Later this week' : 'This week' }}</h2>
            <TaskCard v-for="a in groups.later" :key="a.id" :name="a.task_name" :minutes="a.duration_min"
                      :done="a.done" :disabled="busy === a.id" :note="DAYS_LONG[a.weekday]"
                      @update:done="toggle(a, $event)">
              <template #status>
                <span v-if="a.done" class="text-body-small text-success font-weight-medium">done by you</span>
              </template>
            </TaskCard>
          </template>
          <p v-if="!groups.pending.length && !groups.later.length" class="text-body-medium text-secondary">
            Nothing else for you this week.
          </p>
          <v-expansion-panels v-if="groups.earlierDone.length" variant="accordion" class="mt-2">
            <v-expansion-panel :title="`Done earlier (${groups.earlierDone.length})`">
              <v-expansion-panel-text>
                <TaskCard v-for="a in groups.earlierDone" :key="a.id" :name="a.task_name"
                          :minutes="a.duration_min" :done="a.done" :disabled="busy === a.id"
                          :note="DAYS_LONG[a.weekday]" @update:done="toggle(a, $event)" />
              </v-expansion-panel-text>
            </v-expansion-panel>
          </v-expansion-panels>
        </v-card>
      </v-col>

      <!-- My progress, and last week -->
      <v-col cols="12" md="4">
        <v-card class="pa-5 h-100">
          <div class="d-flex align-center ga-4">
            <ProgressRing :value="myProgress.pct" :size="72" :thickness="8"
                          :label="`${myProgress.doneMin} of ${myProgress.plannedMin} minutes done`" />
            <div>
              <h2 class="text-title-large font-weight-bold mb-1">Your week</h2>
              <p class="mb-1">{{ myProgress.done }} of {{ myProgress.total }} tasks done</p>
              <p class="text-body-small text-secondary">
                {{ hours(myProgress.doneMin) }} of {{ hours(myProgress.plannedMin) }} · share {{ pct(me.share_pct) }}
              </p>
            </div>
          </div>
          <template v-if="week.lastClosed">
            <v-divider class="my-3" />
            <h3 class="text-title-small font-weight-bold">Last week</h3>
            <p class="text-body-medium text-secondary mb-1">{{ lastWeekLine }}</p>
            <div class="d-flex flex-wrap ga-1">
              <v-btn :to="{ name: 'week-results', params: { weekId: week.lastClosed.id } }" size="small"
                     variant="tonal" color="primary">See the results</v-btn>
              <v-btn :to="{ name: 'results' }" size="small" variant="text" color="primary">All weeks</v-btn>
            </div>
          </template>
        </v-card>
      </v-col>
    </v-row>

    <!-- someone who joined after the confirmation has no "Your week" card: last week on its own -->
    <v-card v-if="!me && week.lastClosed" class="pa-5 d-flex align-center flex-wrap ga-3">
      <h2 class="text-title-medium font-weight-bold">Last week</h2>
      <span class="text-body-medium text-secondary">{{ lastWeekLine }}</span>
      <v-spacer />
      <v-btn :to="{ name: 'week-results', params: { weekId: week.lastClosed.id } }" size="small" variant="tonal"
             color="primary">See the results</v-btn>
    </v-card>

    <v-card class="pa-5 mt-2">
      <HouseholdWeek :plan="plan" :my-id="myId" :start-date="week.current.start_date" :today="today" />
    </v-card>
  </template>

  <v-alert v-else-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>
</template>
