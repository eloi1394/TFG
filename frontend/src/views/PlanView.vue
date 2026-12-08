<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { DAYS, formatDate } from '@/format'
import FairnessMeter from '@/components/FairnessMeter.vue'
import PlanGrid from '@/components/PlanGrid.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'

// The week's plan (planning-flow-outline.md): S5 Generating, S6 Plan review (feasible or overloaded),
// S7 No plan (impossible week), S8 No plan (time limit), S9 Confirmed. Admins generate and confirm; members see
// the plan read-only, also before it's confirmed (decision 2). Once confirmed it's S11 Household week, with each
// member's progress and, for admins, S12 Close week.
const session = useSessionStore()
const week = useWeekStore()
const route = useRoute()
const router = useRouter()

const plan = ref(null)
const loading = ref(true)
const generating = ref(false)
const error = ref('')

onMounted(async () => {
  await week.load()
  if (!week.current) {
    loading.value = false
    return
  }
  if (route.query.generate && canGenerate.value) {
    router.replace({ name: 'plan' }) // a reload doesn't generate again
    await generate()
  } else {
    await load()
  }
})

async function load() {
  try {
    plan.value = await api.plan(week.current.id)
    error.value = ''
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

// S5: up to 10 s. An impossible week (S7) or a time limit (S8) isn't saved, so it only lives in this page.
async function generate() {
  generating.value = true
  error.value = ''
  try {
    plan.value = await api.generatePlan(week.current.id)
    await week.refresh()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    generating.value = false
    loading.value = false
  }
}

const isDraft = computed(() => week.current?.status === 'draft')
const isConfirmed = computed(() => week.current?.status === 'confirmed')
const canGenerate = computed(() => session.isAdmin && isDraft.value)
const hasPlan = computed(() => ['optimal', 'feasible'].includes(plan.value?.status))
const me = computed(() => session.user.id)
const startDate = computed(() => (week.current ? formatDate(week.current.start_date) : ''))

// --- overloaded banner ---
function dayList(days) {
  return days.length > 1 ? `${days.slice(0, -1).join(', ')} and ${days.at(-1)}` : days[0]
}
const overloadLines = computed(() => (plan.value?.members ?? []).filter((m) => m.overload_min > 0).map((m) => {
  const entries = Object.entries(m.overload_by_day).filter(([, v]) => v > 0).map(([d, v]) => [Number(d), v])
  entries.sort((a, b) => a[0] - b[0])
  const same = entries.every(([, v]) => v === entries[0][1])
  const days = same ? dayList(entries.map(([d]) => DAYS[d])) : dayList(entries.map(([d, v]) => `${DAYS[d]} (${v} min)`))
  const amount = same ? `${entries[0][1]} min over on ${days}` : `over on ${days}`
  return `${m.display_name}: ${amount}${entries.length > 1 ? `, ${m.overload_min} min in total` : ''}`
}))
const bandLines = computed(() => (plan.value?.members ?? []).filter((m) => m.band_deviation_min !== 0).map((m) =>
  m.band_deviation_min > 0
    ? `${m.display_name} has ${m.band_deviation_min} min more than the agreed share`
    : `${m.display_name} has ${-m.band_deviation_min} min less than the agreed share`))

// --- S7 quick fixes ---
const nameOf = (userId) => plan.value?.members.find((m) => m.user_id === userId)?.display_name ?? 'someone'
const inWeek = computed(() => plan.value?.members.some((m) => m.user_id === me.value))

// --- S11 household week: minutes done vs planned per member ---
const progress = computed(() => (plan.value?.members ?? []).map((m) => {
  const mine = plan.value.assignments.filter((a) => a.user_id === m.user_id)
  const planned = mine.reduce((sum, a) => sum + a.duration_min, 0)
  const done = mine.filter((a) => a.done).reduce((sum, a) => sum + a.duration_min, 0)
  return { ...m, planned, done, value: planned ? (100 * done) / planned : 0 }
}))
const unticked = computed(() => (plan.value?.assignments ?? []).filter((a) => !a.done).length)

// --- S12 close week (admin): unticked tasks count as missed (UC3 A2) ---
const closeDialog = ref(false)
const closing = ref(false)
const closeError = ref('')
async function closeWeek() {
  closing.value = true
  closeError.value = ''
  try {
    const id = await week.close()
    closeDialog.value = false
    router.push({ name: 'week-results', params: { weekId: id } })
  } catch (e) {
    closeError.value = errorMessage(e)
  } finally {
    closing.value = false
  }
}

// --- confirm (S6 → S9), with the overload summary for "Confirm anyway" (decision 4) ---
const confirmDialog = ref(false)
const confirming = ref(false)
const confirmError = ref('')
async function confirm() {
  confirming.value = true
  confirmError.value = ''
  try {
    await week.confirm(plan.value.overloaded)
    confirmDialog.value = false
    await load()
  } catch (e) {
    confirmError.value = errorMessage(e)
  } finally {
    confirming.value = false
  }
}
</script>

<template>
  <v-progress-linear v-if="loading && !generating" indeterminate aria-label="Loading the plan" />

  <template v-else-if="!week.current">
    <PageHeader title="Plan" />
    <v-card class="pa-5">
      <EmptyState title="No week started yet." icon="mdi-calendar-blank-outline">
        The plan is made for a week: an admin starts it on the dashboard.
        <template #actions>
          <v-btn :to="{ name: 'dashboard' }" color="primary" variant="tonal">Go to the dashboard</v-btn>
        </template>
      </EmptyState>
    </v-card>
  </template>

  <!-- S5 Generating -->
  <v-card v-else-if="generating" class="pa-8 text-center" role="status" aria-live="polite">
    <v-progress-circular indeterminate color="primary" size="56" width="5" class="mb-4" aria-hidden="true" />
    <p class="text-title-large font-weight-bold">Finding the fairest plan…</p>
    <p class="text-body-medium text-secondary">This can take up to 10 seconds.</p>
  </v-card>

  <template v-else>
    <PageHeader :title="`${isConfirmed ? 'Household week' : 'Plan for the week'} of ${startDate}`">
      <template #meta>
        <v-chip size="small" color="primary" variant="tonal">{{ week.statusLabel }}</v-chip>
        <v-chip v-if="hasPlan && plan.overloaded" size="small" color="warning" variant="tonal"
                prepend-icon="mdi-alert-outline">Overloaded</v-chip>
      </template>
      <p v-if="!isConfirmed && hasPlan && !session.isAdmin">
        Not confirmed yet: an admin of the household will confirm it.
      </p>
    </PageHeader>

    <!-- S9 Confirmed -->
    <v-alert v-if="isConfirmed" type="success" variant="tonal" class="mb-4" role="status">
      <span class="text-high-emphasis">
        Plan confirmed on {{ formatDate(week.current.confirmed_at, { weekday: 'short', day: 'numeric', month: 'short' }) }}.
        From now on the week only changes by ticking tasks.
      </span>
    </v-alert>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" role="alert">{{ error }}</v-alert>

    <!-- no plan generated yet, or discarded by an edit -->
    <v-card v-if="plan && !plan.status" class="pa-5">
      <EmptyState title="No plan has been generated for this week yet." icon="mdi-calendar-question-outline">
        <template v-if="!canGenerate">An admin will generate it.</template>
        <template #actions>
          <v-btn v-if="canGenerate && week.setup?.ready_to_generate" color="primary" variant="flat"
                 prepend-icon="mdi-auto-fix" @click="generate">Generate plan</v-btn>
          <v-btn :to="{ name: 'dashboard' }" color="primary" variant="tonal">Back to the week setup</v-btn>
        </template>
      </EmptyState>
    </v-card>

    <!-- S7 No plan: impossible week -->
    <v-card v-else-if="plan?.status === 'infeasible'" class="pa-5">
      <h2 class="text-title-large mb-1">
        <v-icon icon="mdi-close-circle-outline" color="error" aria-hidden="true" /> No plan is possible this week
      </h2>
      <p class="text-body-medium mb-3">
        Some tasks can't be given to anyone. Fix the problems below, then generate the plan again.
      </p>
      <v-list class="pa-0 mb-3" lines="three">
        <v-list-item v-for="(p, i) in plan.problems" :key="i" class="px-0">
          <v-list-item-title class="font-weight-medium text-wrap">{{ p.message }}</v-list-item-title>
          <div class="d-flex flex-wrap ga-2 mt-2">
            <v-btn v-if="session.isAdmin && p.task_id" size="small" variant="tonal" prepend-icon="mdi-pencil-outline"
                   :to="{ name: 'tasks', query: { edit: p.task_id } }">
              {{ p.pinned_user_id ? "Edit the task's days or pin" : "Edit the task's days" }}
            </v-btn>
            <v-btn v-if="p.pinned_user_id === me || (!p.pinned_user_id && inWeek)" size="small" variant="tonal"
                   prepend-icon="mdi-clock-edit-outline" :to="{ name: 'members', hash: '#free-time' }">Change my free time</v-btn>
            <span v-if="p.pinned_user_id && p.pinned_user_id !== me" class="text-body-small text-secondary align-self-center">
              or ask {{ nameOf(p.pinned_user_id) }} to change their free time
            </span>
            <span v-else-if="!p.pinned_user_id" class="text-body-small text-secondary align-self-center">
              or ask someone to add free time that day
            </span>
          </div>
        </v-list-item>
      </v-list>
      <div class="d-flex flex-wrap ga-2">
        <v-btn :to="{ name: 'dashboard' }" variant="tonal">Back to the week setup</v-btn>
        <v-btn v-if="canGenerate" variant="text" prepend-icon="mdi-refresh" @click="generate">Try again</v-btn>
      </div>
    </v-card>

    <!-- S8 No plan: time limit -->
    <v-card v-else-if="plan?.status === 'no_solution'" class="pa-5">
      <h2 class="text-title-large mb-1">
        <v-icon icon="mdi-timer-alert-outline" color="warning" aria-hidden="true" /> No plan found in time
      </h2>
      <p class="text-body-medium mb-3">
        The planner couldn't find a plan in 10 seconds. Try again, or reduce the number of tasks.
      </p>
      <div class="d-flex flex-wrap ga-2">
        <v-btn v-if="canGenerate" color="primary" variant="flat" prepend-icon="mdi-refresh" @click="generate">Try again</v-btn>
        <v-btn :to="{ name: 'tasks' }" variant="tonal">Edit tasks</v-btn>
      </div>
    </v-card>

    <!-- S6 Plan review -->
    <template v-else-if="hasPlan">
      <v-alert v-if="plan.status === 'feasible'" type="info" variant="tonal" class="mb-4" role="status">
        The planner ran out of time; this is the best plan it found. It may not be the fairest possible.
        <span v-if="canGenerate">You can confirm it or try again.</span>
      </v-alert>

      <v-alert v-if="plan.overloaded" type="warning" variant="tonal" class="mb-4" role="status">
        <div class="text-high-emphasis">
        <p class="font-weight-medium mb-1">This plan is overloaded: the tasks don't fit everyone's free time.</p>
        <ul class="ml-5 mb-2">
          <li v-for="line in overloadLines" :key="line">{{ line }}</li>
          <li v-for="line in bandLines" :key="line">{{ line }}</li>
        </ul>
        <template v-if="isDraft">
          <p class="mb-1">To make it fit:</p>
          <ul class="ml-5">
            <li>add free time on the busy days</li>
            <li>allow more days for some tasks</li>
            <li>remove or shorten tasks</li>
            <li>remove pins</li>
          </ul>
        </template>
        </div>
      </v-alert>

      <v-card v-if="isConfirmed" class="pa-5 mb-4">
        <h2 class="text-title-large mb-3">Done so far</h2>
        <div v-for="m in progress" :key="m.user_id" class="mb-3">
          <div class="d-flex">
            <span class="font-weight-medium">{{ m.display_name }}</span>
            <v-spacer />
            <span class="text-body-medium">{{ m.done }} of {{ m.planned }} min</span>
          </div>
          <v-progress-linear :model-value="m.value" color="primary" height="8" rounded
                             :aria-label="`${m.display_name}: ${m.done} of ${m.planned} minutes done`" />
        </div>
        <div v-if="session.isAdmin" class="d-flex align-center flex-wrap ga-2 mt-4">
          <v-btn color="primary" variant="flat" prepend-icon="mdi-flag-checkered" @click="closeDialog = true">Close week</v-btn>
          <span class="text-body-small text-secondary">Ends the ticking and shows the week's results.</span>
        </div>
      </v-card>

      <v-card class="pa-5 mb-4">
        <h2 class="text-title-large mb-3">{{ isConfirmed ? 'Planned share' : 'Fair share' }}</h2>
        <FairnessMeter :plan="plan" />
      </v-card>

      <v-card class="pa-5 mb-4">
        <h2 class="text-title-large mb-3">Who does what</h2>
        <PlanGrid :plan="plan" />
      </v-card>

      <v-card v-if="canGenerate" class="pa-5">
        <div class="d-flex flex-wrap ga-2">
          <v-btn color="primary" variant="flat" :prepend-icon="plan.overloaded ? 'mdi-alert-outline' : 'mdi-check'"
                 @click="confirmDialog = true">
            {{ plan.overloaded ? 'Confirm anyway' : 'Confirm plan' }}
          </v-btn>
          <v-btn variant="tonal" prepend-icon="mdi-refresh" @click="generate">Generate again</v-btn>
          <v-btn variant="text" :to="{ name: 'dashboard' }">Edit tasks or free time</v-btn>
        </div>
        <p class="text-body-small text-secondary mt-2">
          Changing the tasks, free time or split discards this plan.
        </p>
      </v-card>
    </template>
  </template>

  <ConfirmDialog v-model="closeDialog" title="Close the week?" confirm-label="Close week" :busy="closing"
                 :error="closeError" @confirm="closeWeek">
      <p v-if="unticked" class="mb-2">
        <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" />
        {{ unticked }} {{ unticked === 1 ? 'task is' : 'tasks are' }} still unticked; {{ unticked === 1 ? 'it' : 'they' }}
        will count as missed.
      </p>
      <p v-else class="mb-2">Every task is ticked.</p>
      <p>After closing, nobody can tick tasks in this week any more.</p>
  </ConfirmDialog>

  <ConfirmDialog v-if="plan" v-model="confirmDialog"
                 :title="plan.overloaded ? 'Confirm an overloaded plan?' : 'Confirm the plan?'"
                 :confirm-label="plan.overloaded ? 'Confirm anyway' : 'Confirm'" :busy="confirming"
                 :error="confirmError" @confirm="confirm">
      <template v-if="plan.overloaded">
        <p class="mb-1">The tasks don't fit everyone's free time:</p>
        <ul class="ml-5 mb-2">
          <li v-for="line in overloadLines" :key="line">{{ line }}</li>
        </ul>
      </template>
      <p>
        After confirming, the tasks, free time and split of this week can't change any more. Everyone can then tick
        their tasks.
      </p>
  </ConfirmDialog>
</template>
