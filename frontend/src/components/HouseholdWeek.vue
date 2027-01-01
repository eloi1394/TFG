<script setup>
import { computed, ref } from 'vue'
import { useDisplay } from 'vuetify'
import { DAYS, DAYS_LONG, dayDate } from '@/format'
import { householdWeek } from '@/dashboard'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'

// The household week on the dashboard (U3, sketch 1's "weekly view"): one row per member, one column per day,
// today highlighted, "Everyone" or "Only me" (the sketch's me / G / all). Read-only: ticking is in the lists
// above it, so the same task never has two checkboxes (decision U3-1). On a phone: the days one under another,
// today first.
const props = defineProps({
  plan: { type: Object, required: true },
  myId: { type: String, required: true },
  startDate: { type: String, required: true },
  today: { type: Number, required: true }, // weekday index of today (format.todayIndex)
})
const { smAndDown } = useDisplay()
const colorOf = useMemberColors()
const show = ref('all')
const rows = computed(() => householdWeek(props.plan, props.myId, show.value))

// phone: days in order from today (the earlier ones last)
const phoneDays = computed(() => {
  const all = [0, 1, 2, 3, 4, 5, 6]
  const t = props.today
  return t < 0 || t > 6 ? all : [...all.filter((d) => d >= t), ...all.filter((d) => d < t)]
})
</script>

<template>
  <div>
    <div class="d-flex align-center flex-wrap ga-2 mb-3">
      <h2 class="text-title-large font-weight-bold">The household week</h2>
      <v-spacer />
      <v-btn-toggle v-model="show" mandatory density="compact" variant="outlined" divided color="primary"
                    aria-label="Whose tasks to show">
        <v-btn value="all" size="small">Everyone</v-btn>
        <v-btn value="me" size="small">Only me</v-btn>
      </v-btn-toggle>
    </div>

    <!-- phone: a list of days -->
    <div v-if="smAndDown">
      <div v-for="d in phoneDays" :key="d" class="day-block" :class="{ 'day-today': d === today }">
        <p class="text-title-small font-weight-semibold mb-1">
          {{ d === today ? `Today, ${DAYS_LONG[d]}` : DAYS_LONG[d] }}
          <span class="text-body-small text-secondary font-weight-regular">{{ dayDate(startDate, d) }}</span>
        </p>
        <template v-for="row in rows" :key="row.member.user_id">
          <div v-for="a in row.days[d]" :key="a.id" class="week-task"
               :style="{ background: colorOf(row.member.user_id).tint, color: colorOf(row.member.user_id).fg }">
            <v-icon v-if="a.done" icon="mdi-check" size="small" aria-label="done" />
            {{ a.task_name }} · {{ a.duration_min }} min
            <span v-if="show === 'all'" class="text-body-small">· {{ row.isMe ? 'you' : row.member.display_name }}</span>
          </div>
        </template>
        <p v-if="rows.every((r) => !r.days[d].length)" class="text-body-small text-secondary">No tasks</p>
      </div>
    </div>

    <!-- wider screens: the grid -->
    <div v-else class="week-scroll">
      <table class="week-grid">
        <caption class="sr-only">Tasks of the week per member and day; done tasks are marked</caption>
        <thead>
          <tr>
            <th scope="col"><span class="sr-only">Member</span></th>
            <th v-for="d in 7" :key="d" scope="col" :class="{ 'col-today': d - 1 === today }"
                :aria-current="d - 1 === today ? 'date' : undefined">
              {{ DAYS[d - 1] }}
              <span class="d-block text-body-small text-secondary">
                {{ d - 1 === today ? 'Today' : dayDate(startDate, d - 1) }}
              </span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.member.user_id">
            <th scope="row" class="member-cell">
              <div class="d-flex align-center ga-2">
                <MemberAvatar :name="row.member.display_name" :color="colorOf(row.member.user_id)" :size="28" />
                <div>
                  <div class="font-weight-medium">{{ row.isMe ? 'You' : row.member.display_name }}</div>
                  <div class="text-body-small text-secondary">{{ row.progress.done }} of {{ row.progress.total }} done</div>
                </div>
              </div>
            </th>
            <td v-for="(tasks, d) in row.days" :key="d" :class="{ 'col-today': d === today }">
              <div v-for="a in tasks" :key="a.id" class="week-task" :class="{ 'week-task-done': a.done }"
                   :style="{ background: colorOf(row.member.user_id).tint, color: colorOf(row.member.user_id).fg }">
                <v-icon v-if="a.done" icon="mdi-check" size="x-small" aria-label="done" />
                {{ a.task_name }}
                <span class="text-body-small">{{ a.duration_min }}′</span>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.week-scroll {
  overflow-x: auto;
}
.week-grid {
  width: 100%;
  border-collapse: separate;
  border-spacing: 4px;
  table-layout: fixed;
}
.week-grid th,
.week-grid td {
  vertical-align: top;
  text-align: left;
  padding: 6px;
  border-radius: 12px;
}
.week-grid thead th {
  font-weight: 600;
}
.member-cell {
  width: 150px;
}
.col-today {
  box-shadow: inset 0 0 0 2px #5b52d6; /* an outline: the first member's tasks already use the indigo tint */
}
.week-task {
  font-size: 0.8125rem;
  line-height: 1.25;
  padding: 4px 8px;
  border-radius: 8px;
  margin-bottom: 4px;
  overflow-wrap: anywhere;
}
.week-task-done {
  text-decoration: line-through;
}
.day-block {
  padding: 10px 12px;
  border-radius: 12px;
}
.day-block + .day-block {
  margin-top: 4px;
}
.day-today {
  box-shadow: inset 0 0 0 2px #5b52d6;
}
</style>
