<script setup>
import { computed } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { hours } from '@/format'

// The dashboard while the week in course is being prepared (S2): free time, the agreed split and the tasks side by
// side. The next step (set free time, add tasks, generate, confirm) is in the week bar.
const session = useSessionStore()
const week = useWeekStore()
const setup = computed(() => week.setup)
const mine = computed(() => setup.value?.members.find((m) => m.user_id === session.user.id))
</script>

<template>
  <v-row dense>
    <v-col cols="12" md="4">
      <v-card class="pa-5 h-100" data-testid="setup-free-time">
        <div class="d-flex align-center mb-1">
          <h2 class="text-title-large">Free time</h2>
          <v-spacer />
          <span class="text-body-small text-secondary">
            {{ setup.members.length - setup.missing_availability.length }} of {{ setup.members.length }} entered
          </span>
        </div>
        <v-list density="compact" class="pa-0 mb-2">
          <v-list-item v-for="m in setup.members" :key="m.user_id" class="px-0" min-height="32">
            <v-list-item-title>{{ m.display_name }}</v-list-item-title>
            <template #append>
              <span v-if="m.availability_set">{{ hours(m.free_min) }}</span>
              <span v-else class="text-secondary">not entered</span>
            </template>
          </v-list-item>
        </v-list>
        <v-btn v-if="mine" :to="{ name: 'members', hash: '#free-time' }" size="small"
               :color="mine.availability_set ? undefined : 'primary'" :variant="mine.availability_set ? 'tonal' : 'flat'"
               prepend-icon="mdi-clock-edit-outline">
          {{ mine.availability_set ? 'Change mine' : 'Set my free time' }}
        </v-btn>
      </v-card>
    </v-col>

    <v-col cols="12" md="4">
      <v-card class="pa-5 h-100">
        <div class="d-flex align-center mb-1">
          <h2 class="text-title-large">Agreed split</h2>
          <v-spacer />
          <span class="text-body-small text-secondary">± {{ setup.tolerance_pct }} %</span>
        </div>
        <v-list density="compact" class="pa-0 mb-2">
          <v-list-item v-for="m in setup.members" :key="m.user_id" class="px-0" min-height="32">
            <v-list-item-title>{{ m.display_name }}</v-list-item-title>
            <template #append>{{ m.share_pct }} %</template>
          </v-list-item>
        </v-list>
        <v-btn v-if="session.isAdmin" :to="{ name: 'members' }" size="small" variant="tonal">Change</v-btn>
      </v-card>
    </v-col>

    <v-col cols="12" md="4">
      <v-card class="pa-5 h-100">
        <h2 class="text-title-large mb-1">Tasks</h2>
        <p class="mb-2">{{ setup.task_count }} tasks · {{ hours(setup.task_min) }} · free time {{ hours(setup.free_min) }}</p>
        <v-alert v-if="setup.likely_overloaded && setup.task_count" type="warning" class="mb-2">
          More task minutes than free time: likely a busy week.
        </v-alert>
        <v-btn :to="{ name: 'tasks' }" size="small" :color="session.isAdmin && !setup.task_count ? 'primary' : undefined"
               :variant="session.isAdmin && !setup.task_count ? 'flat' : 'tonal'" prepend-icon="mdi-format-list-checks">
          {{ session.isAdmin ? 'Manage tasks' : 'See tasks' }}
        </v-btn>
      </v-card>
    </v-col>
  </v-row>
</template>
