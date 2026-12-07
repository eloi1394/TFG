<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { formatDate } from '@/format'
import MyTasks from '@/components/MyTasks.vue'

// "This week" (planning-flow-outline.md): S1 Start week when there is none, S2 Week setup while it's a draft,
// S9 + S10 My tasks once the plan is confirmed. The plan itself (S5-S8, S11) is PlanView.
const session = useSessionStore()
const week = useWeekStore()
const router = useRouter()
const busy = ref(false)
const actionError = ref('')
const hasPreviousWeek = ref(false)
const lastClosed = ref(null) // S13: the results of the most recent closed week

onMounted(async () => {
  await week.refresh()
  if (!week.current || week.current.status === 'confirmed') {
    const weeks = await api.weeks()
    hasPreviousWeek.value = weeks.length > 0
    const closed = weeks.filter((w) => w.status === 'closed')
    lastClosed.value = closed.sort((a, b) => b.start_date.localeCompare(a.start_date))[0] ?? null
  }
})

const generatedFormat = { weekday: 'short', day: 'numeric', month: 'short' }
const startDate = computed(() =>
  week.current ? formatDate(week.current.start_date, { weekday: 'long', day: 'numeric', month: 'long' }) : '')
const setup = computed(() => week.setup)
const mine = computed(() => setup.value?.members.find((m) => m.user_id === session.user.id))
const hours = (min) => (min >= 60 ? `${Math.floor(min / 60)} h ${min % 60 ? `${min % 60} min` : ''}`.trim() : `${min} min`)

// Why "Generate plan" isn't available yet, in the order the household would fix them.
const blockers = computed(() => {
  if (!setup.value) return []
  const list = []
  if (setup.value.missing_availability.length) {
    list.push(`Free time not set yet: ${setup.value.missing_availability.join(', ')}`)
  }
  if (!setup.value.task_count) list.push('No tasks yet')
  return list
})

// S1 options (planning-flow-outline.md): repeat last week's tasks as they are, use them as a starting point,
// or start empty. The last two open the task list.
async function start(copyTasks, thenEditTasks) {
  busy.value = true
  actionError.value = ''
  try {
    await week.start(copyTasks)
    if (thenEditTasks) router.push({ name: 'tasks' })
  } catch (e) {
    actionError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <v-progress-linear v-if="!week.loaded" indeterminate aria-label="Loading the week" />

  <v-alert v-else-if="week.error" type="error" variant="tonal">{{ errorMessage(week.error) }}</v-alert>

  <!-- S1: no open week -->
  <template v-else-if="!week.current">
  <v-card v-if="lastClosed" class="pa-5 mb-4" elevation="1">
    <h2 class="text-title-medium mb-1">Last week</h2>
    <p class="text-body-medium mb-3">The week of {{ formatDate(lastClosed.start_date) }} is closed.</p>
    <v-btn :to="{ name: 'results', params: { id: lastClosed.id } }" variant="tonal" prepend-icon="mdi-chart-bar">
      See its results
    </v-btn>
  </v-card>
  <v-card class="pa-5" elevation="1">
    <h1 class="text-title-large mb-2">This week</h1>
    <p class="mb-4">{{ lastClosed ? "The next week hasn't been started yet." : "No week has been started yet." }}</p>
    <template v-if="session.isAdmin">
      <p class="text-body-medium text-medium-emphasis mb-4">
        Starting the week lets everyone enter their free time, and you add the week's tasks. It starts on the coming
        Monday, with the household's current split.
      </p>
      <div v-if="hasPreviousWeek" class="d-flex flex-wrap ga-2">
        <v-btn color="primary" :loading="busy" prepend-icon="mdi-repeat" @click="start(true, false)">
          Repeat last week's tasks
        </v-btn>
        <v-btn variant="tonal" :disabled="busy" prepend-icon="mdi-pencil-outline" @click="start(true, true)">
          Start from last week's tasks and edit
        </v-btn>
        <v-btn variant="text" :disabled="busy" @click="start(false, true)">Start empty</v-btn>
      </div>
      <v-btn v-else color="primary" :loading="busy" prepend-icon="mdi-calendar-plus" @click="start(false, true)">
        Start the week
      </v-btn>
    </template>
    <p v-else class="text-body-medium text-medium-emphasis">An admin of the household will start the week.</p>
    <v-alert v-if="actionError" type="error" variant="tonal" class="mt-3" role="alert">{{ actionError }}</v-alert>
  </v-card>
  </template>

  <!-- S2: week being prepared -->
  <template v-else-if="week.current.status === 'draft' && setup">
    <v-card class="pa-5 mb-4" elevation="1">
      <div class="d-flex align-center flex-wrap ga-2 mb-1">
        <h1 class="text-title-large">Week of {{ startDate }}</h1>
        <v-chip size="small" color="primary" variant="tonal">{{ week.statusLabel }}</v-chip>
      </div>
      <p class="text-body-medium text-medium-emphasis">
        Everyone sets their free time, an admin adds the tasks, then the plan is generated.
      </p>
    </v-card>

    <v-row>
      <v-col cols="12" md="6">
        <v-card class="pa-5 h-100" elevation="1">
          <h2 class="text-title-medium mb-2">
            <v-icon :icon="setup.missing_availability.length ? 'mdi-clock-outline' : 'mdi-check-circle-outline'"
                    :color="setup.missing_availability.length ? undefined : 'success'" aria-hidden="true" />
            Free time
          </h2>
          <p class="mb-2">
            {{ setup.members.length - setup.missing_availability.length }} of {{ setup.members.length }} members
            have set it.
          </p>
          <v-list density="compact" class="pa-0 mb-3">
            <v-list-item v-for="m in setup.members" :key="m.user_id" class="px-0">
              <v-list-item-title>{{ m.display_name }}</v-list-item-title>
              <template #append>
                <span v-if="m.availability_set">{{ hours(m.free_min) }}</span>
                <span v-else class="text-medium-emphasis">not set</span>
              </template>
            </v-list-item>
          </v-list>
          <v-btn v-if="mine" :to="{ name: 'availability' }" :color="mine.availability_set ? undefined : 'primary'"
                 :variant="mine.availability_set ? 'tonal' : 'flat'" prepend-icon="mdi-clock-edit-outline">
            {{ mine.availability_set ? 'Change my free time' : 'Set my free time' }}
          </v-btn>
        </v-card>
      </v-col>

      <v-col cols="12" md="6">
        <v-card class="pa-5 h-100" elevation="1">
          <h2 class="text-title-medium mb-2">Agreed split</h2>
          <v-list density="compact" class="pa-0">
            <v-list-item v-for="m in setup.members" :key="m.user_id" class="px-0">
              <v-list-item-title>{{ m.display_name }}</v-list-item-title>
              <template #append>{{ m.share_pct }} %</template>
            </v-list-item>
          </v-list>
          <p class="text-body-medium mb-3">Tolerance ± {{ setup.tolerance_pct }} %</p>
          <p class="text-body-small text-medium-emphasis">
            Follows the household's split until the plan is confirmed.
            <router-link v-if="session.isAdmin" :to="{ name: 'household' }">Change it</router-link>
          </p>
        </v-card>
      </v-col>

      <v-col cols="12">
        <v-card class="pa-5" elevation="1">
          <div class="d-flex align-center flex-wrap ga-2 mb-2">
            <h2 class="text-title-medium">Tasks</h2>
            <v-spacer />
            <v-btn :to="{ name: 'tasks' }" :color="session.isAdmin && !setup.task_count ? 'primary' : undefined"
                   :variant="session.isAdmin && !setup.task_count ? 'flat' : 'tonal'"
                   prepend-icon="mdi-format-list-checks">
              {{ session.isAdmin ? 'Manage tasks' : 'See tasks' }}
            </v-btn>
          </div>
          <p class="mb-1">{{ setup.task_count }} tasks · {{ hours(setup.task_min) }} this week</p>
          <p class="text-body-medium text-medium-emphasis">
            Free time this week: {{ hours(setup.free_min) }} for {{ hours(setup.task_min) }} of tasks.
          </p>
          <v-alert v-if="setup.likely_overloaded && setup.task_count" type="warning" variant="tonal" class="mt-3">
            There are more task minutes than free time, so this week will probably be overloaded.
          </v-alert>
        </v-card>
      </v-col>

      <v-col cols="12">
        <v-card class="pa-5" elevation="1">
          <h2 class="text-title-medium mb-2">Plan</h2>
          <template v-if="week.hasDraftPlan">
            <p class="mb-3">
              A plan was generated on {{ formatDate(week.current.plan_generated_at, generatedFormat) }}.
              {{ session.isAdmin ? 'Review it and confirm it.' : 'An admin will confirm it.' }}
            </p>
            <v-btn :to="{ name: 'plan' }" color="primary" prepend-icon="mdi-calendar-check">See the plan</v-btn>
          </template>
          <template v-else-if="setup.ready_to_generate">
            <p class="mb-3">Everything is ready to generate the plan.</p>
            <v-btn v-if="session.isAdmin" :to="{ name: 'plan', query: { generate: 1 } }" color="primary"
                   prepend-icon="mdi-auto-fix">Generate plan</v-btn>
            <p v-else class="text-body-medium text-medium-emphasis">An admin will generate it.</p>
          </template>
          <template v-else>
            <p class="mb-1">Before the plan can be generated:</p>
            <ul class="ml-5 text-body-medium">
              <li v-for="b in blockers" :key="b">{{ b }}</li>
            </ul>
          </template>
        </v-card>
      </v-col>
    </v-row>
  </template>

  <!-- S9 confirmed week, then S10 My tasks -->
  <template v-else-if="week.current.status === 'confirmed'">
    <v-card class="pa-5 mb-4" elevation="1">
      <div class="d-flex align-center flex-wrap ga-2 mb-1">
        <h1 class="text-title-large">Week of {{ startDate }}</h1>
        <v-chip size="small" color="primary" variant="tonal">{{ week.statusLabel }}</v-chip>
        <v-spacer />
        <v-btn v-if="lastClosed" :to="{ name: 'results', params: { id: lastClosed.id } }" variant="text"
               prepend-icon="mdi-chart-bar">Last week's results</v-btn>
        <v-btn :to="{ name: 'plan' }" variant="tonal" prepend-icon="mdi-account-group-outline">Household week</v-btn>
      </div>
      <p class="text-body-medium text-medium-emphasis">
        Plan confirmed on {{ formatDate(week.current.confirmed_at, generatedFormat) }}. Tick your tasks as you do them.
      </p>
    </v-card>
    <MyTasks />
  </template>

  <!-- a draft week whose setup is still loading -->
  <v-progress-linear v-else indeterminate aria-label="Loading the week" />
</template>
