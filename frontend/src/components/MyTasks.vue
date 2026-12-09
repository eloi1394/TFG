<script setup>
import { computed, onMounted, ref } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { DAYS_LONG, dayDate, hours, todayIndex as todayIn } from '@/format'
import ProgressRing from '@/components/ui/ProgressRing.vue'
import TaskCard from '@/components/ui/TaskCard.vue'

// S10 My tasks (US23, UC3): the default view while a week is confirmed. Today first, then the rest of the week;
// a checkbox only on my own tasks (UC3 A1); I can untick until the week is closed.
const session = useSessionStore()
const week = useWeekStore()

const plan = ref(null)
const loading = ref(true)
const error = ref('')
const busy = ref(null)

onMounted(async () => {
  try {
    plan.value = await api.plan(week.current.id)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})

const me = computed(() => plan.value?.members.find((m) => m.user_id === session.user.id))
const tasks = computed(() => (plan.value?.assignments ?? []).filter((a) => a.user_id === session.user.id))
const doneMin = computed(() => tasks.value.filter((a) => a.done).reduce((sum, a) => sum + a.duration_min, 0))
const plannedMin = computed(() => tasks.value.reduce((sum, a) => sum + a.duration_min, 0))
const doneCount = computed(() => tasks.value.filter((a) => a.done).length)

// Which weekday is today in this week: 0-6, < 0 before it starts, > 6 after it ends.
const todayIndex = computed(() => todayIn(week.current.start_date))

// Today and the days after it first; the earlier days of the week after them. Days without my tasks are left
// out, except today.
const groups = computed(() => {
  const t = todayIndex.value
  const day = (d) => ({
    day: d,
    label: d === t ? `Today, ${DAYS_LONG[d]}` : DAYS_LONG[d],
    date: dayDate(week.current.start_date, d),
    past: d < t,
    tasks: tasks.value.filter((a) => a.weekday === d),
  })
  const all = [0, 1, 2, 3, 4, 5, 6].filter((d) => d === t || tasks.value.some((a) => a.weekday === d)) // no empty days
  if (t < 0 || t > 6) return [{ title: null, days: all.map(day) }]
  return [
    { title: null, days: all.filter((d) => d >= t).map(day) },
    { title: 'Earlier this week', days: all.filter((d) => d < t).map(day) },
  ].filter((g) => g.days.length)
})

async function toggle(assignment, done) {
  busy.value = assignment.id
  error.value = ''
  try {
    const saved = await api.tick(week.current.id, assignment.id, done)
    if (saved.done !== assignment.done) week.countTick(saved.done) // the week bar's count
    Object.assign(assignment, saved)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <v-progress-linear v-if="loading" indeterminate aria-label="Loading your tasks" />

  <v-alert v-else-if="!me && plan" type="info" variant="tonal">
    You joined after this week's plan was confirmed, so you have no tasks this week. You're part of the next one.
  </v-alert>

  <template v-else-if="me">
    <v-card class="pa-5 mb-4">
      <div class="d-flex align-center ga-5">
        <ProgressRing :value="plannedMin ? (100 * doneMin) / plannedMin : 0"
                      :label="`${doneMin} of ${plannedMin} minutes done`" />
        <div>
          <h2 class="text-title-large font-weight-bold mb-1">Your week</h2>
          <p class="mb-1">
            {{ hours(doneMin) }} of {{ hours(plannedMin) }} done · {{ doneCount }} of {{ tasks.length }} tasks
          </p>
          <p class="text-body-small text-secondary">Your agreed share: {{ me.share_pct }} % of the week.</p>
        </div>
      </div>
    </v-card>

    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" role="alert">{{ error }}</v-alert>

    <template v-for="group in groups" :key="group.title ?? 'now'">
      <h2 v-if="group.title" class="text-title-medium mt-2 mb-2">{{ group.title }}</h2>
      <v-card v-for="d in group.days" :key="d.day" class="pa-4 mb-3">
        <div class="d-flex align-baseline ga-2">
          <h3 class="text-title-medium font-weight-semibold">{{ d.label }}</h3>
          <span class="text-body-small text-secondary">{{ d.date }}</span>
        </div>
        <p v-if="!d.tasks.length" class="text-body-small text-secondary mt-1">No tasks for you.</p>
        <div class="mt-3">
          <TaskCard v-for="a in d.tasks" :key="a.id" :name="a.task_name" :minutes="a.duration_min" :done="a.done"
                    :disabled="busy === a.id" @update:done="toggle(a, $event)">
            <template #status>
              <span v-if="a.done" class="text-body-small text-success font-weight-medium">done by you</span>
              <span v-else-if="d.past" class="text-body-small text-warning font-weight-medium">
                <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" /> Not done yet
              </span>
            </template>
          </TaskCard>
        </div>
      </v-card>
    </template>
  </template>

  <v-alert v-else-if="error" type="error" variant="tonal" role="alert">{{ error }}</v-alert>
</template>

