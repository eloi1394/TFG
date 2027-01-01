<script setup>
import { computed, ref } from 'vue'
import { useDisplay } from 'vuetify'
import { DAYS, DAYS_LONG } from '@/format'
import { useMemberColors } from '@/memberColors'
import MemberChip from '@/components/ui/MemberChip.vue'

// S6 plan grid: days as rows, members as columns. Each cell lists the tasks and the day's total against the
// member's free time; a day over the free time is marked with an icon and words, not only colour (NF4).
// On a phone: one tab per member, with the days one under the other.
const props = defineProps({ plan: { type: Object, required: true } })
const { smAndDown } = useDisplay()
const colorOf = useMemberColors()
const tab = ref(props.plan.members[0]?.user_id)

const days = [0, 1, 2, 3, 4, 5, 6]
const cells = computed(() => {
  const by = {}
  for (const m of props.plan.members) {
    by[m.user_id] = days.map((d) => {
      const tasks = props.plan.assignments.filter((a) => a.user_id === m.user_id && a.weekday === d)
      return {
        tasks,
        total: tasks.reduce((sum, a) => sum + a.duration_min, 0),
        free: m.free_min[d],
        over: m.overload_by_day[d] ?? 0, // JSON keys are strings; JS looks d up as one
      }
    })
  }
  return by
})
</script>

<template>
  <!-- phone: one tab per member -->
  <div v-if="smAndDown">
    <v-tabs v-model="tab" density="compact" class="mb-2" aria-label="Plan by member">
      <v-tab v-for="m in plan.members" :key="m.user_id" :value="m.user_id">{{ m.display_name }}</v-tab>
    </v-tabs>
    <v-tabs-window v-model="tab">
      <v-tabs-window-item v-for="m in plan.members" :key="m.user_id" :value="m.user_id">
        <div v-for="d in days" :key="d" class="py-2 day-row">
          <div class="d-flex align-baseline">
            <span class="font-weight-medium">{{ DAYS_LONG[d] }}</span>
            <v-spacer />
            <span class="text-body-small" :class="{ 'text-warning font-weight-bold': cells[m.user_id][d].over }">
              {{ cells[m.user_id][d].total }} / {{ cells[m.user_id][d].free }} min free
            </span>
          </div>
          <div v-for="a in cells[m.user_id][d].tasks" :key="a.task_id" class="text-body-medium">
            <v-icon v-if="a.done" icon="mdi-check" size="small" color="success" aria-label="done" />
            {{ a.task_name }} · {{ a.duration_min }} min
          </div>
          <div v-if="!cells[m.user_id][d].tasks.length" class="text-body-small text-secondary">No tasks</div>
          <div v-if="cells[m.user_id][d].over" class="text-body-small text-warning">
            <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" />
            {{ cells[m.user_id][d].over }} min over their free time
          </div>
        </div>
      </v-tabs-window-item>
    </v-tabs-window>
  </div>

  <!-- wider screens: the full grid -->
  <v-table v-else density="comfortable" class="plan-grid">
    <caption class="sr-only">Tasks per day and member, with each day's minutes against the free time</caption>
    <thead>
      <tr>
        <th scope="col">Day</th>
        <th v-for="m in plan.members" :key="m.user_id" scope="col">
          <MemberChip :name="m.display_name" :color="colorOf(m.user_id)" />
        </th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="d in days" :key="d">
        <th scope="row" class="font-weight-medium">{{ DAYS[d] }}</th>
        <td v-for="m in plan.members" :key="m.user_id" :class="{ 'bg-warning-lighten': cells[m.user_id][d].over }">
          <div v-for="a in cells[m.user_id][d].tasks" :key="a.task_id">
            <v-icon v-if="a.done" icon="mdi-check" size="small" color="success" aria-label="done" />
            {{ a.task_name }} · {{ a.duration_min }} min
          </div>
          <div class="text-body-small" :class="cells[m.user_id][d].over ? 'text-warning font-weight-bold' : 'text-secondary'">
            <v-icon v-if="cells[m.user_id][d].over" icon="mdi-alert-outline" size="small" aria-hidden="true" />
            {{ cells[m.user_id][d].total }} / {{ cells[m.user_id][d].free }} min
            <span v-if="cells[m.user_id][d].over">({{ cells[m.user_id][d].over }} over)</span>
          </div>
        </td>
      </tr>
    </tbody>
  </v-table>
</template>

<style scoped>
.plan-grid td,
.plan-grid th {
  vertical-align: top;
  padding-top: 6px !important;
  padding-bottom: 6px !important;
}
.bg-warning-lighten {
  background: #fdf1d8;
}
.plan-grid thead th {
  padding-top: 10px !important;
  padding-bottom: 10px !important;
}
.day-row + .day-row {
  border-top: 1px solid #dad7ee;
}
</style>
