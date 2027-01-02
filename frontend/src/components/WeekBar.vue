<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { errorMessage } from '@/api'
import { dayDate, formatDate, todayIndex } from '@/format'
import { nextStartDate, thisWeekStart, weekBarState } from '@/weekBar'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import WeekBarRow from '@/components/WeekBarRow.vue'

// U2 week bar: on every page, where the week stands and its one next step (weekBar.js decides which). Starting
// and closing the week happen here, each after a dialog; confirming stays on the Plan page, where the admin
// sees the plan first.
const session = useSessionStore()
const week = useWeekStore()
const router = useRouter()
const route = useRoute()

const short = { weekday: 'short', day: 'numeric', month: 'short' }

// One row per open week: the week in course (sticky), then the later ones in a slim strip below it that
// scrolls away with the page, so two or three open weeks don't fill the screen.
// The next week can be started while one runs, by an admin, as long as none is being prepared.
const rows = computed(() => {
  const base = { lastClosed: week.lastClosed, lastResults: week.lastResults, isAdmin: session.isAdmin,
    myId: session.user?.id }
  if (!week.open.length) return [{ key: 'none', label: '', bar: weekBarState({ ...base, week: null }) }]
  const canStartNext = session.isAdmin && !week.preparing
  return week.open.map((w, i) => {
    const bar = weekBarState({ ...base, week: w, setup: week.info[w.id]?.setup, plan: week.info[w.id]?.plan,
      isCurrent: i === 0, canStartNext: canStartNext && i === week.open.length - 1 })
    const label = `${i === 0 ? 'Week of ' : ''}${formatDate(w.start_date, short)}`
    return { key: w.id, label, bar: { ...bar, actions: bar.actions.filter((a) => !onThisPage(a)) } }
  })
})

// A link to the page you're already on, for the week it shows, is no next step ("Review and confirm" on the
// Plan page).
function onThisPage(a) {
  return a.to && a.to.name === route.name && !a.to.query && !a.to.hash && (!a.weekId || a.weekId === week.selected?.id)
}


// --- start the week ---
const startOpen = ref(false)
const copyTasks = ref(true)
const starting = ref(false)
const startError = ref('')
const startDate = computed(() =>
  nextStartDate(new Date(), week.lastStart).toLocaleDateString(undefined, short))
// audit B1: mid-week, with no week there yet, the household can start the week under way
const thisMonday = computed(() => (week.open.length ? null : thisWeekStart(new Date(), week.lastStart)))
const thisWeekDate = computed(() => thisMonday.value?.toLocaleDateString(undefined, short))
const which = ref('this')

function openStart() {
  startError.value = ''
  copyTasks.value = week.hasPreviousWeek
  which.value = thisMonday.value ? 'this' : 'next'
  startOpen.value = true
}
async function startWeek() {
  starting.value = true
  startError.value = ''
  try {
    await week.start(copyTasks.value && week.hasPreviousWeek, !!thisMonday.value && which.value === 'this')
    startOpen.value = false
    router.push({ name: 'tasks' })
  } catch (e) {
    startError.value = errorMessage(e)
    await week.refresh() // e.g. another admin started it meanwhile: the bar catches up
  } finally {
    starting.value = false
  }
}

// --- close the week: unticked tasks count as missed (UC3 A2) ---
const closeOpen = ref(false)
const closing = ref(false)
const closeError = ref('')
const unticked = computed(() => (week.plan ? week.plan.total - week.plan.done : 0)) // the week in course
const beforeSunday = computed(() => week.current && todayIndex(week.current.start_date) < 6)
const sunday = computed(() =>
  week.current ? dayDate(week.current.start_date, 6, { weekday: 'long', day: 'numeric', month: 'long' }) : '')

function openClose() {
  closeError.value = ''
  closeOpen.value = true
}
async function closeWeek() {
  closing.value = true
  closeError.value = ''
  try {
    const id = await week.close(week.current.id)
    closeOpen.value = false
    router.push({ name: 'week-results', params: { weekId: id } })
  } catch (e) {
    closeError.value = errorMessage(e)
  } finally {
    closing.value = false
  }
}

function run(action) {
  if (action.id === 'start') openStart()
  else if (action.id === 'close') openClose()
}
// a link about a given week makes the planning pages show that week
function follow(action) {
  if (action.weekId) week.select(action.weekId)
}
</script>

<template>
  <template v-if="week.loaded && !week.error">
    <section class="week-bar" aria-label="This week" data-testid="week-bar">
      <WeekBarRow :label="rows[0].label" :bar="rows[0].bar" @run="run" @follow="follow" />
    </section>
    <section v-if="rows.length > 1" class="week-bar-later" aria-label="Next weeks" data-testid="week-bar-later">
      <WeekBarRow v-for="row in rows.slice(1)" :key="row.key" :label="row.label" :bar="row.bar" @run="run"
                  @follow="follow" />
    </section>
  </template>

  <ConfirmDialog v-model="startOpen" :title="thisMonday ? 'Start a week?' : `Start the week of ${startDate}?`"
                 confirm-label="Start the week" :busy="starting" :error="startError" @confirm="startWeek">
    <v-radio-group v-if="thisMonday" v-model="which" hide-details density="compact" class="mb-2"
                   aria-label="Which week">
      <v-radio value="this" :label="`This week, from Monday ${thisWeekDate}`" />
      <v-radio value="next" :label="`Next week, from Monday ${startDate}`" />
    </v-radio-group>
    <p v-if="thisMonday && which === 'this'" class="text-body-small text-secondary mb-2">
      Nothing is planned on the days already past.
    </p>
    <p class="mb-2">
      It uses the current split.<template v-if="week.current"> This week keeps running.</template>
    </p>
    <v-checkbox v-if="week.hasPreviousWeek" v-model="copyTasks" label="Copy last week's tasks" hide-details
                density="compact" color="primary" />
  </ConfirmDialog>

  <ConfirmDialog v-model="closeOpen" title="Close the week?" confirm-label="Close week" :busy="closing"
                 :error="closeError" @confirm="closeWeek">
    <p v-if="beforeSunday" class="mb-2">
      <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" />
      It runs until {{ sunday }}: closing it now ends it early.
    </p>
    <p v-if="unticked" class="mb-2">
      {{ unticked }} {{ unticked === 1 ? 'task is' : 'tasks are' }} still unticked; {{ unticked === 1 ? 'it' : 'they' }}
      will count as missed.
    </p>
    <p v-else class="mb-2">Every task is ticked.</p>
    <p>Ticking ends.</p>
  </ConfirmDialog>
</template>

<style scoped>
.week-bar {
  position: sticky;
  top: var(--v-layout-top, 0px);
  z-index: 5;
  margin: -8px 0 20px;
  border-radius: 16px;
  background: #fff;
  border: 1px solid #dad7ee;
  box-shadow: 0 6px 18px rgba(47, 42, 122, 0.08);
  overflow: hidden;
}
.week-bar:has(+ .week-bar-later) {
  margin-bottom: 6px;
}
.week-bar-later {
  margin: 0 8px 20px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.6);
  border: 1px solid #e6e3f4;
  overflow: hidden;
}
.week-bar-later > * + * {
  border-top: 1px solid #e6e3f4;
}
/* polish A4: on a phone the bar scrolls away with the page (the bottom menu is already fixed) */
@media (max-width: 599px) {
  .week-bar {
    position: static;
    margin: -4px 0 12px;
  }
}
</style>
