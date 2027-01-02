<script setup>
import { computed, onMounted, ref } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { DAYS_LONG, formatDate, hours, pct, todayIndex as todayIn } from '@/format'
import { myTaskGroups, progressOf } from '@/dashboard'
import EmptyState from '@/components/ui/EmptyState.vue'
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
const householdProgress = computed(() => progressOf(plan.value?.assignments ?? []))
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
      You joined after this week's plan was confirmed, so you have no tasks this week. You're part of the next one.
    </v-alert>

    <v-row v-if="me">
      <!-- Today -->
      <v-col cols="12" md="7">
        <v-card class="pa-5 h-100">
          <h2 class="text-title-large font-weight-bold mb-3">
            {{ weekRunning ? `Today, ${DAYS_LONG[today]}` : today < 0 ? 'The week starts soon' : 'The week is over' }}
          </h2>
          <template v-if="weekRunning">
            <TaskCard v-for="a in groups.today" :key="a.id" :name="a.task_name" :minutes="a.duration_min"
                      :done="a.done" :disabled="busy === a.id" @update:done="toggle(a, $event)">
              <template #status>
                <span v-if="a.done" class="text-body-small text-success font-weight-medium">done by you</span>
              </template>
            </TaskCard>
            <EmptyState v-if="!groups.today.length" title="Nothing for you today." icon="mdi-weather-sunny" />
          </template>
          <p v-else-if="today < 0" class="text-body-medium text-secondary">
            It starts on {{ formatDate(week.current.start_date) }}. Your tasks are below, under "This week".
          </p>
          <p v-else class="text-body-medium text-secondary">
            Tick anything still left below; an admin closes the week from the bar above.
          </p>
        </v-card>
      </v-col>

      <!-- My progress -->
      <v-col cols="12" md="5">
        <v-card class="pa-5 h-100">
          <div class="d-flex align-center ga-5">
            <ProgressRing :value="myProgress.pct"
                          :label="`${myProgress.doneMin} of ${myProgress.plannedMin} minutes done`" />
            <div>
              <h2 class="text-title-large font-weight-bold mb-1">Your week</h2>
              <p class="mb-1">{{ myProgress.done }} of {{ myProgress.total }} tasks done</p>
              <p class="text-body-small text-secondary mb-1">
                {{ hours(myProgress.doneMin) }} of {{ hours(myProgress.plannedMin) }} ·
                your agreed share {{ pct(me.share_pct) }}
              </p>
              <p class="text-body-small text-secondary">
                The household: {{ householdProgress.done }} of {{ householdProgress.total }} tasks done
              </p>
            </div>
          </div>
        </v-card>
      </v-col>

      <!-- Pending: earlier days, not ticked -->
      <v-col v-if="groups.pending.length" cols="12">
        <v-card class="pa-5" data-testid="pending">
          <h2 class="text-title-large font-weight-bold mb-1">
            <v-icon icon="mdi-alert-outline" color="warning" aria-hidden="true" /> Not done yet
          </h2>
          <p class="text-body-medium text-secondary mb-3">
            From earlier this week. You can still tick them until the week is closed.
          </p>
          <TaskCard v-for="a in groups.pending" :key="a.id" :name="a.task_name" :minutes="a.duration_min"
                    :done="a.done" :disabled="busy === a.id" :note="DAYS_LONG[a.weekday]"
                    @update:done="toggle(a, $event)" />
        </v-card>
      </v-col>

      <!-- The rest of my week -->
      <v-col v-if="groups.later.length || groups.earlierDone.length" cols="12">
        <v-card class="pa-5">
          <h2 class="text-title-large font-weight-bold mb-3">{{ !weekRunning ? 'This week' : groups.later.length ? 'Later this week' : 'Earlier this week' }}</h2>
          <TaskCard v-for="a in groups.later" :key="a.id" :name="a.task_name" :minutes="a.duration_min"
                    :done="a.done" :disabled="busy === a.id" :note="DAYS_LONG[a.weekday]"
                    @update:done="toggle(a, $event)">
            <template #status>
              <span v-if="a.done" class="text-body-small text-success font-weight-medium">done by you</span>
            </template>
          </TaskCard>
          <v-expansion-panels v-if="groups.earlierDone.length" variant="accordion" class="mt-3">
            <v-expansion-panel :title="`Done earlier this week (${groups.earlierDone.length})`">
              <v-expansion-panel-text>
                <TaskCard v-for="a in groups.earlierDone" :key="a.id" :name="a.task_name"
                          :minutes="a.duration_min" :done="a.done" :disabled="busy === a.id"
                          :note="DAYS_LONG[a.weekday]" @update:done="toggle(a, $event)" />
              </v-expansion-panel-text>
            </v-expansion-panel>
          </v-expansion-panels>
        </v-card>
      </v-col>
    </v-row>

    <v-card class="pa-5 mt-4">
      <HouseholdWeek :plan="plan" :my-id="myId" :start-date="week.current.start_date" :today="today" />
    </v-card>

    <v-card v-if="week.lastClosed" class="pa-5 mt-4 d-flex align-center flex-wrap ga-3">
      <v-icon icon="mdi-chart-donut" color="primary" aria-hidden="true" />
      <div>
        <h2 class="text-title-medium font-weight-bold">Last week</h2>
        <p class="text-body-medium text-secondary">
          {{ lastWeekLine }}
        </p>
      </div>
      <v-spacer />
      <v-btn :to="{ name: 'week-results', params: { weekId: week.lastClosed.id } }" variant="tonal" color="primary">
        See the results
      </v-btn>
      <v-btn :to="{ name: 'results' }" variant="text" color="primary">All weeks</v-btn>
    </v-card>
  </template>

  <v-alert v-else-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>
</template>
