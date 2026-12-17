<script setup>
import { computed } from 'vue'
import { formatDate } from '@/format'

// Completion % of the last weeks as bars (U7 "trends"), drawn with CSS: no chart library (decision 2026-12-08).
// Oldest on the left. Each bar shows its % in words, and a table for screen readers says the same (NF4).
// Weeks whose split didn't hold get a small warning mark under the bar (icon + text in the table).
const props = defineProps({
  weeks: { type: Array, required: true }, // HistoryWeek items, newest first (as the API sends them)
  max: { type: Number, default: 8 },
})
const shown = computed(() => props.weeks.slice(0, props.max).reverse())
const short = (iso) => formatDate(iso, { day: 'numeric', month: 'short' })
</script>

<template>
  <figure class="trend">
    <div class="trend-bars" aria-hidden="true">
      <div v-for="w in shown" :key="w.week_id" class="trend-col">
        <span class="text-body-small font-weight-medium">
          {{ w.completion_pct === null ? '–' : `${Math.round(w.completion_pct)}%` }}
        </span>
        <div class="trend-track">
          <div class="trend-fill" :style="{ height: `${w.completion_pct ?? 0}%` }" />
        </div>
        <span class="text-body-small text-secondary">{{ short(w.start_date) }}</span>
        <v-icon v-if="w.split_held === false" icon="mdi-alert-outline" size="x-small" color="warning" />
      </div>
    </div>
    <table class="sr-only">
      <caption>Tasks done per week, oldest first</caption>
      <thead><tr><th scope="col">Week of</th><th scope="col">Tasks done</th><th scope="col">Split</th></tr></thead>
      <tbody>
        <tr v-for="w in shown" :key="w.week_id">
          <th scope="row">{{ short(w.start_date) }}</th>
          <td>{{ w.completion_pct === null ? 'no tasks' : `${Math.round(w.completion_pct)} %` }}</td>
          <td>{{ w.split_held === null ? 'nothing done' : w.split_held ? 'held' : 'not held' }}</td>
        </tr>
      </tbody>
    </table>
  </figure>
</template>

<style scoped>
.trend-bars {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  overflow-x: auto;
  padding-bottom: 4px;
}
.trend-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  min-width: 44px;
}
.trend-track {
  display: flex;
  align-items: flex-end;
  width: 28px;
  height: 120px;
  border-radius: 8px;
  background: #e3e0f7; /* TINTS.primary */
  overflow: hidden;
}
.trend-fill {
  width: 100%;
  background: #5b52d6; /* MEMBER_COLORS[0].solid: 3:1 on the track as a shape */
  border-radius: 8px 8px 0 0;
}
</style>
