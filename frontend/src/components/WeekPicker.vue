<script setup>
import { computed } from 'vue'
import { useWeekStore, STATUS_LABELS } from '@/stores/week'
import { formatDate } from '@/format'

// Which open week the planning pages (Tasks, free time, Plan) show, when there's more than one: the week in
// course (locked once confirmed) and the next one being prepared (U2). Hidden while only one week is open.
const week = useWeekStore()
const short = { weekday: 'short', day: 'numeric', month: 'short' }
const options = computed(() => week.open.map((w, i) => ({
  id: w.id,
  title: [['This week', 'Next week'][i], formatDate(w.start_date, short)].filter(Boolean).join(' · '),
  status: STATUS_LABELS[w.status],
})))
</script>

<template>
  <nav v-if="options.length > 1" class="week-picker d-flex flex-wrap ga-2 mb-5" aria-label="Choose the week">
    <v-btn v-for="o in options" :key="o.id" :variant="o.id === week.selected?.id ? 'flat' : 'tonal'"
           color="primary" :aria-pressed="o.id === week.selected?.id ? 'true' : 'false'" @click="week.select(o.id)">
      {{ o.title }}
      <span class="week-picker-status ml-2">{{ o.status }}</span>
    </v-btn>
  </nav>
</template>

<style scoped>
.week-picker-status {
  font-weight: 400;
  opacity: 0.85;
}
</style>
