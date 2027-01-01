<script setup>
import { computed } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { errorMessage } from '@/api'
import { formatDate } from '@/format'
import { greeting } from '@/dashboard'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import RunningWeek from '@/components/RunningWeek.vue'
import WeekSetup from '@/components/WeekSetup.vue'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// Dashboard (U3, sketch 1): the page everyone lands on. A greeting with the date and the household, then by the
// state of the week in course (planning-flow-outline.md):
// - no open week (S1): started from the week bar (U2)
// - being prepared (S2): the setup checklist (WeekSetup)
// - confirmed (S9, S10, S11): today, pending, my progress, the household week (RunningWeek)
// AppShell fetches the week on every page change.
const session = useSessionStore()
const week = useWeekStore()
const lastClosed = computed(() => week.lastClosed)

const title = computed(() => `${greeting(new Date().getHours())}, ${session.user.display_name}`)
const eyebrow = computed(() =>
  `${formatDate(new Date().toISOString(), { weekday: 'long', day: 'numeric', month: 'long' })} · ${session.household.name}`)
const weekOf = computed(() =>
  week.current ? formatDate(week.current.start_date, { weekday: 'long', day: 'numeric', month: 'long' }) : '')
const confirmedOn = computed(() =>
  formatDate(week.current?.confirmed_at, { weekday: 'short', day: 'numeric', month: 'short' }))
</script>

<template>
  <PageHeader :title="title" :eyebrow="eyebrow">
    <template v-if="week.current" #meta>
      <v-chip size="small" color="primary" variant="tonal">{{ week.statusLabel }}</v-chip>
    </template>
    <template v-if="week.current?.status === 'confirmed'" #actions>
      <v-btn :to="{ name: 'plan' }" color="primary" variant="tonal" prepend-icon="mdi-calendar-check-outline"
             @click="week.select(week.current.id)">
        See the plan
      </v-btn>
    </template>
    <template v-if="week.current?.status === 'draft'">
      Week of {{ weekOf }}. Everyone sets their free time, an admin adds the tasks, then the plan is generated.
    </template>
    <template v-else-if="week.current?.status === 'confirmed'">
      Week of {{ weekOf }}. Plan confirmed on {{ confirmedOn }}. Tick your tasks as you do them.
    </template>
  </PageHeader>

  <LoadingBlock v-if="!week.loaded" label="Loading the week" type="heading, card, list-item-two-line" />

  <v-alert v-else-if="week.error" type="error" variant="tonal">{{ errorMessage(week.error) }}</v-alert>

  <!-- S1: no open week; starting it is in the week bar (U2) -->
  <v-card v-else-if="!week.current" class="pa-5">
    <EmptyState :title="lastClosed ? 'The next week has not started yet.' : 'No week has been started yet.'"
                icon="mdi-calendar-blank-outline">
      <p v-if="session.isAdmin">
        Start it from the bar above: everyone can then enter their free time, and you add the week's tasks.
      </p>
      <p v-else>An admin of the household will start the week.</p>
      <template v-if="lastClosed" #actions>
        <v-btn :to="{ name: 'week-results', params: { weekId: lastClosed.id } }" color="primary" variant="tonal"
               prepend-icon="mdi-chart-bar">See last week's results</v-btn>
      </template>
    </EmptyState>
  </v-card>

  <!-- S2: week being prepared -->
  <WeekSetup v-else-if="week.current.status === 'draft' && week.setup" />

  <!-- S9-S11: the week runs -->
  <RunningWeek v-else-if="week.current.status === 'confirmed'" :key="week.current.id" />

  <!-- a draft week whose setup is still loading -->
  <LoadingBlock v-else label="Loading the week" type="heading, card, list-item-two-line" />
</template>
