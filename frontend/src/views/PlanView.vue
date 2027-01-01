<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { STATUS_LABELS, useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { formatDate } from '@/format'
import { bandLines as bandLinesOf, busyWeek, overloadLines as overloadLinesOf, progressByMember, solveText } from '@/plan'
import FairnessMeter from '@/components/FairnessMeter.vue'
import GenerateSummary from '@/components/GenerateSummary.vue'
import PlanGrid from '@/components/PlanGrid.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import WeekPicker from '@/components/WeekPicker.vue'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// The week's plan (planning-flow-outline.md): S5 Generating, S6 Plan review (feasible or overloaded),
// S7 No plan (impossible week), S8 No plan (time limit), S9 Confirmed. Admins generate and confirm; members see
// the plan read-only, also before it's confirmed (decision 2). Once confirmed it's S11 Household week, with each
// member's progress; closing the week (S12) is in the week bar (U2).
// U6 (sketches 5, 5.1, 6): before a plan exists, a summary of what it will be made from (tasks, free time, the
// split as a donut) and Generate; the plan as the grid, then the metrics and, while the week runs, the progress.
// An overloaded plan keeps its warnings on the page; "Confirm anyway" asks with the warnings and their fixes.
const session = useSessionStore()
const week = useWeekStore()
const route = useRoute()
const router = useRouter()

const plan = ref(null)
const tasks = ref([]) // for the summary before generating (sketch 5)
const loading = ref(true)
const generating = ref(false)
const error = ref('')

onMounted(async () => {
  await week.load()
  // audit B2: from the menu, while a confirmed week runs, show its plan (not the next week's, still being prepared);
  // a week chosen in the bar or just started stays selected
  if (week.selectedId === null && week.current?.status === 'confirmed') week.select(week.current.id)
  // the week picker can switch to another open week (audit B4: watched before the early return)
  watch(() => week.selected?.id, async (id) => {
    if (!id) return
    plan.value = null
    loading.value = true
    await load()
  })
  if (!week.selected) {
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
    plan.value = await api.plan(week.selected.id)
    if (!plan.value.status && isDraft.value) tasks.value = await api.tasks(week.selected.id)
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
    plan.value = await api.generatePlan(week.selected.id)
    await week.refresh()
  } catch (e) {
    error.value = errorMessage(e)
    if (e?.detail === 'WEEK_CHANGED') await week.refresh() // R1: show the week as it is now
  } finally {
    generating.value = false
    loading.value = false
  }
}

const isDraft = computed(() => week.selected?.status === 'draft')
const isConfirmed = computed(() => week.selected?.status === 'confirmed')
const canGenerate = computed(() => session.isAdmin && isDraft.value)
const hasPlan = computed(() => ['optimal', 'feasible'].includes(plan.value?.status))
const me = computed(() => session.user.id)
const startDate = computed(() => (week.selected ? formatDate(week.selected.start_date) : ''))

// --- overloaded: the warnings (sketch 5.1) ---
const overloadLines = computed(() => overloadLinesOf(plan.value?.members ?? []))
const bandLines = computed(() => bandLinesOf(plan.value?.members ?? []))
const busy = computed(() => busyWeek(plan.value?.members ?? []))

// --- S7 quick fixes ---
const nameOf = (userId) => plan.value?.members.find((m) => m.user_id === userId)?.display_name ?? 'someone'
const inWeek = computed(() => plan.value?.members.some((m) => m.user_id === me.value))

// --- sketch 6: metrics and, while the week runs, minutes done vs planned per member ---
const progress = computed(() => (plan.value ? progressByMember(plan.value) : []))
const solved = computed(() => (plan.value ? solveText(plan.value) : ''))
// --- confirm (S6 → S9), with the overload summary for "Confirm anyway" (decision 4) ---
const confirmDialog = ref(false)
const confirming = ref(false)
const confirmError = ref('')
async function confirm() {
  confirming.value = true
  confirmError.value = ''
  try {
    await week.confirm(week.selected.id, plan.value.overloaded, plan.value.revision)
    confirmDialog.value = false
    await load()
  } catch (e) {
    if (e?.detail === 'PLAN_CHANGED') {
      // R1: the plan on screen is outdated: show the current one, with the reason, instead of confirming
      confirmDialog.value = false
      await load()
      await week.refresh()
      error.value = errorMessage(e)
      return
    }
    confirmError.value = errorMessage(e)
  } finally {
    confirming.value = false
  }
}
</script>

<template>
  <LoadingBlock v-if="loading && !generating" label="Loading the plan" type="heading, table" />

  <template v-else-if="!week.selected">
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
        <v-chip size="small" color="primary" variant="tonal">{{ STATUS_LABELS[week.selected.status] }}</v-chip>
        <v-chip v-if="hasPlan && plan.overloaded" size="small" color="warning" variant="tonal"
                prepend-icon="mdi-alert-outline">A busy week</v-chip>
      </template>
      <p v-if="!isConfirmed && hasPlan && !session.isAdmin">
        Not confirmed yet: an admin of the household will confirm it.
      </p>
    </PageHeader>
    <WeekPicker />

    <!-- S9 Confirmed -->
    <v-alert v-if="isConfirmed" type="success" variant="tonal" class="mb-4" role="status">
      <span class="text-high-emphasis">
        Plan confirmed on {{ formatDate(week.selected.confirmed_at, { weekday: 'short', day: 'numeric', month: 'short' }) }}.
        From now on the week only changes by ticking tasks.
      </span>
    </v-alert>
    <v-alert v-if="error" type="error" variant="tonal" class="mb-4" role="alert">{{ error }}</v-alert>

    <!-- sketch 5: no plan yet on a draft week: what it will be made from, and Generate -->
    <GenerateSummary v-if="plan && !plan.status && isDraft && week.selectedSetup" :setup="week.selectedSetup"
                     :tasks="tasks" :can-generate="canGenerate" @generate="generate" />

    <!-- no plan generated yet, or discarded by an edit -->
    <v-card v-else-if="plan && !plan.status" class="pa-5">
      <EmptyState title="No plan has been generated for this week yet." icon="mdi-calendar-question-outline">
        <template v-if="!canGenerate">An admin will generate it.</template>
        <template #actions>
          <v-btn v-if="canGenerate && week.selectedSetup?.ready_to_generate" color="primary" variant="flat"
                 prepend-icon="mdi-auto-fix" @click="generate">Generate plan</v-btn>
          <v-btn :to="{ name: 'tasks' }" variant="tonal" @click="week.select(week.selected.id)">Edit tasks</v-btn>
          <v-btn :to="{ name: 'members' }" variant="tonal" @click="week.select(week.selected.id)">Free time</v-btn>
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
        <v-btn :to="{ name: 'tasks' }" variant="tonal" @click="week.select(week.selected.id)">Edit tasks</v-btn>
        <v-btn :to="{ name: 'members' }" variant="tonal" @click="week.select(week.selected.id)">Free time</v-btn>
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
        <p class="font-weight-medium mb-1">{{ busy.headline }}</p>
        <ul class="ml-5 mb-2">
          <li v-for="line in overloadLines" :key="line">{{ line }}</li>
          <li v-for="line in bandLines" :key="line">{{ line }}</li>
        </ul>
        <template v-if="isDraft">
          <p class="mb-1">To make it fit:</p>
          <ul class="ml-5">
            <li v-for="fix in busy.fixes" :key="fix">{{ fix }}</li>
          </ul>
        </template>
        </div>
      </v-alert>

      <v-card class="pa-5 mb-4">
        <h2 class="text-title-large mb-3">Who does what</h2>
        <PlanGrid :plan="plan" />
      </v-card>

      <v-row class="mb-1">
        <v-col cols="12" :md="isConfirmed ? 6 : 12">
          <v-card class="pa-5 h-100" data-testid="metrics">
            <h2 class="text-title-large mb-1">{{ isConfirmed ? 'Planned share' : 'Fair share' }}</h2>
            <p class="text-body-small text-secondary mb-3">
              <v-icon :icon="plan.status === 'optimal' ? 'mdi-check-decagram-outline' : 'mdi-timer-sand'" size="small"
                      aria-hidden="true" /> {{ solved }}
            </p>
            <FairnessMeter :plan="plan" />
          </v-card>
        </v-col>
        <v-col v-if="isConfirmed" cols="12" md="6">
          <v-card class="pa-5 h-100" data-testid="progress">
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
            <p v-if="session.isAdmin" class="text-body-small text-secondary mt-3">
              Close the week from the bar at the top when it ends; unticked tasks then count as missed.
            </p>
          </v-card>
        </v-col>
      </v-row>

      <v-card v-if="canGenerate" class="pa-5">
        <div class="d-flex flex-wrap ga-2">
          <v-btn color="primary" variant="flat" :prepend-icon="plan.overloaded ? 'mdi-alert-outline' : 'mdi-check'"
                 @click="confirmDialog = true">
            {{ plan.overloaded ? 'Confirm anyway' : 'Confirm plan' }}
          </v-btn>
          <v-btn variant="tonal" prepend-icon="mdi-refresh" @click="generate">Generate again</v-btn>
          <v-btn variant="text" :to="{ name: 'tasks' }" @click="week.select(week.selected.id)">Edit tasks</v-btn>
          <v-btn variant="text" :to="{ name: 'members' }" @click="week.select(week.selected.id)">Free time</v-btn>
        </div>
        <p class="text-body-small text-secondary mt-2">
          Changing the tasks, free time or split discards this plan.
        </p>
      </v-card>
    </template>
  </template>

  <ConfirmDialog v-if="plan" v-model="confirmDialog"
                 :title="plan.overloaded ? 'Confirm an overloaded plan?' : 'Confirm the plan?'"
                 :confirm-label="plan.overloaded ? 'Confirm anyway' : 'Confirm'"
                 :cancel-label="plan.overloaded ? 'Back, to fix them' : 'Cancel'" :busy="confirming"
                 :error="confirmError" @confirm="confirm">
      <template v-if="plan.overloaded">
        <h3 class="text-title-small font-weight-bold d-flex align-center ga-1 mb-1">
          <v-icon icon="mdi-alert-outline" color="warning" size="small" aria-hidden="true" /> Warnings
        </h3>
        <ul class="ml-5 mb-3" data-testid="dialog-warnings">
          <li v-for="line in overloadLines" :key="line">{{ line }}</li>
          <li v-for="line in bandLines" :key="line">{{ line }}</li>
        </ul>
        <h3 class="text-title-small font-weight-bold d-flex align-center ga-1 mb-1">
          <v-icon icon="mdi-check-circle-outline" color="success" size="small" aria-hidden="true" /> Possible fixes
        </h3>
        <ul class="ml-5 mb-3">
          <li v-for="fix in busy.fixes" :key="fix">{{ fix }}</li>
        </ul>
      </template>
      <p>
        After confirming, the tasks, free time and split of this week can't change any more. Everyone can then tick
        their tasks.
      </p>
  </ConfirmDialog>
</template>
