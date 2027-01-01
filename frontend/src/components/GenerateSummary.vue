<script setup>
import { computed } from 'vue'
import { hours } from '@/format'
import { useMemberColors } from '@/memberColors'
import { missingForPlan } from '@/plan'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import ShareDonut from '@/components/ShareDonut.vue'

// Sketch 5 "Generation" (U6): what the plan will be made from, then Generate. Three cards: the tasks, everyone's
// free time and the agreed split (a donut). Underneath, what is still missing, or the Generate button.
const props = defineProps({
  setup: { type: Object, required: true }, // GET /weeks/{id}/setup
  tasks: { type: Array, required: true }, // GET /weeks/{id}/tasks
  canGenerate: { type: Boolean, default: false }, // an admin, on a draft week
})
defineEmits(['generate'])
const colorOf = useMemberColors()

const SHOWN = 5
const shownTasks = computed(() => props.tasks.slice(0, SHOWN))
const missing = computed(() => missingForPlan(props.setup))
const shares = computed(() => props.setup.members.map((m) => ({
  key: m.user_id, label: m.display_name, pct: m.share_pct, color: colorOf(m.user_id),
})))
</script>

<template>
  <v-row>
    <v-col cols="12" md="4">
      <v-card class="pa-5 h-100" data-testid="summary-tasks">
        <h2 class="text-title-medium font-weight-bold">Tasks</h2>
        <p class="text-body-medium text-secondary mb-3">
          {{ setup.task_count }} {{ setup.task_count === 1 ? 'task' : 'tasks' }} · {{ hours(setup.task_min) }} this week
        </p>
        <ul class="plain-list mb-3">
          <li v-for="t in shownTasks" :key="t.id" class="d-flex">
            <span class="text-truncate">{{ t.name }}</span>
            <v-spacer />
            <span class="text-secondary text-no-wrap ml-2">{{ hours(t.minutes_per_week) }}</span>
          </li>
          <li v-if="tasks.length > SHOWN" class="text-secondary">and {{ tasks.length - SHOWN }} more</li>
        </ul>
        <v-btn :to="{ name: 'tasks' }" variant="text" color="primary" class="px-0">See the tasks</v-btn>
      </v-card>
    </v-col>

    <v-col cols="12" md="4">
      <v-card class="pa-5 h-100" data-testid="summary-time">
        <h2 class="text-title-medium font-weight-bold">Free time</h2>
        <p class="text-body-medium text-secondary mb-3">{{ hours(setup.free_min) }} between everyone</p>
        <ul class="plain-list mb-3">
          <li v-for="m in setup.members" :key="m.user_id" class="d-flex align-center ga-2">
            <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="24" />
            <span class="text-truncate">{{ m.display_name }}</span>
            <v-spacer />
            <span v-if="m.availability_set" class="text-no-wrap">{{ hours(m.free_min) }}</span>
            <span v-else class="text-warning text-no-wrap">
              <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" /> not entered
            </span>
          </li>
        </ul>
        <v-btn :to="{ name: 'members' }" variant="text" color="primary" class="px-0">See the free time</v-btn>
      </v-card>
    </v-col>

    <v-col cols="12" md="4">
      <v-card class="pa-5 h-100" data-testid="summary-split">
        <h2 class="text-title-medium font-weight-bold">Agreed split</h2>
        <p class="text-body-medium text-secondary mb-3">Each share ± {{ setup.tolerance_pct }} points</p>
        <ShareDonut :shares="shares" :size="112" class="mb-2" />
        <v-btn :to="{ name: 'members' }" variant="text" color="primary" class="px-0">See the split</v-btn>
      </v-card>
    </v-col>
  </v-row>

  <v-card class="pa-5 mt-4">
    <template v-if="missing.length">
      <h2 class="text-title-medium font-weight-bold mb-1">Before the plan can be generated</h2>
      <ul class="ml-5 mb-2" data-testid="missing">
        <li v-for="line in missing" :key="line">{{ line }}</li>
      </ul>
    </template>
    <v-alert v-else-if="setup.likely_overloaded" type="warning" variant="tonal" class="mb-4" role="status">
      <span class="text-high-emphasis">
        There are more task minutes ({{ hours(setup.task_min) }}) than free time ({{ hours(setup.free_min) }}): the
        plan will be a busy week. You can still generate it and decide then.
      </span>
    </v-alert>
    <div class="d-flex align-center flex-wrap ga-3">
      <v-btn v-if="canGenerate && setup.ready_to_generate" color="primary" variant="flat" size="large"
             prepend-icon="mdi-auto-fix" @click="$emit('generate')">Generate plan</v-btn>
      <p v-else-if="!canGenerate" class="text-body-medium text-secondary">An admin generates the plan.</p>
      <p v-if="canGenerate && setup.ready_to_generate" class="text-body-small text-secondary">
        The planner gives each task to one person, as close to the agreed split as everyone's free time allows.
      </p>
    </div>
  </v-card>
</template>

<style scoped>
.plain-list {
  list-style: none;
  padding: 0;
  display: grid;
  gap: 6px;
}
</style>
