<script setup>
import { computed } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { formatDate, hours } from '@/format'

// The dashboard while the week in course is being prepared (S2, moved out of DashboardView in U3): who has set
// their free time, the agreed split, the tasks, and what is missing before the plan can be generated.
const session = useSessionStore()
const week = useWeekStore()

const generatedFormat = { weekday: 'short', day: 'numeric', month: 'short' }
const setup = computed(() => week.setup)
const mine = computed(() => setup.value?.members.find((m) => m.user_id === session.user.id))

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
</script>

<template>
  <v-row>
    <v-col cols="12" md="6">
      <v-card class="pa-5 h-100">
        <h2 class="text-title-large mb-2">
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
              <span v-else class="text-secondary">not set</span>
            </template>
          </v-list-item>
        </v-list>
        <v-btn v-if="mine" :to="{ name: 'members', hash: '#free-time' }" :color="mine.availability_set ? undefined : 'primary'"
               :variant="mine.availability_set ? 'tonal' : 'flat'" prepend-icon="mdi-clock-edit-outline">
          {{ mine.availability_set ? 'Change my free time' : 'Set my free time' }}
        </v-btn>
      </v-card>
    </v-col>

    <v-col cols="12" md="6">
      <v-card class="pa-5 h-100">
        <h2 class="text-title-large mb-2">Agreed split</h2>
        <v-list density="compact" class="pa-0">
          <v-list-item v-for="m in setup.members" :key="m.user_id" class="px-0">
            <v-list-item-title>{{ m.display_name }}</v-list-item-title>
            <template #append>{{ m.share_pct }} %</template>
          </v-list-item>
        </v-list>
        <p class="text-body-medium mb-3">Tolerance ± {{ setup.tolerance_pct }} %</p>
        <p class="text-body-small text-secondary">
          Follows the household's split until the plan is confirmed.
          <router-link v-if="session.isAdmin" :to="{ name: 'members' }">Change it</router-link>
        </p>
      </v-card>
    </v-col>

    <v-col cols="12">
      <v-card class="pa-5">
        <div class="d-flex align-center flex-wrap ga-2 mb-2">
          <h2 class="text-title-large">Tasks</h2>
          <v-spacer />
          <v-btn :to="{ name: 'tasks' }" :color="session.isAdmin && !setup.task_count ? 'primary' : undefined"
                 :variant="session.isAdmin && !setup.task_count ? 'flat' : 'tonal'"
                 prepend-icon="mdi-format-list-checks">
            {{ session.isAdmin ? 'Manage tasks' : 'See tasks' }}
          </v-btn>
        </div>
        <p class="mb-1">{{ setup.task_count }} tasks · {{ hours(setup.task_min) }} this week</p>
        <p class="text-body-medium text-secondary">
          Free time this week: {{ hours(setup.free_min) }} for {{ hours(setup.task_min) }} of tasks.
        </p>
        <v-alert v-if="setup.likely_overloaded && setup.task_count" type="warning" variant="tonal" class="mt-3">
          There are more task minutes than free time, so this week will probably be overloaded.
        </v-alert>
      </v-card>
    </v-col>

    <v-col cols="12">
      <v-card class="pa-5">
        <h2 class="text-title-large mb-2">Plan</h2>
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
          <p v-else class="text-body-medium text-secondary">An admin will generate it.</p>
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
