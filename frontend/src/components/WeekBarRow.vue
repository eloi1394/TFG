<script setup>
// One week of the week bar (WeekBar.vue): icon, date, one sentence, progress and the next step on one line.
defineProps({
  label: { type: String, default: '' },
  bar: { type: Object, required: true },
})
const emit = defineEmits(['run', 'follow'])

const ICONS = { neutral: 'mdi-calendar-week', warning: 'mdi-alert-outline', success: 'mdi-check-circle-outline' }
const progressPct = (p) => (p?.total ? (100 * p.done) / p.total : 0)
</script>

<template>
  <div class="week-bar-row d-flex align-center flex-wrap" :class="`week-bar-${bar.tone}`"
       :data-testid="`week-bar-${bar.state}`">
    <div class="week-bar-main d-flex align-center">
      <v-icon :icon="ICONS[bar.tone]" size="20" class="week-bar-icon" aria-hidden="true" />
      <p class="week-bar-text">
        <span v-if="label" class="week-bar-label text-secondary">{{ label }}</span>
        <span class="font-weight-semibold" role="status" aria-live="polite">{{ bar.text }}</span>
      </p>
    </div>
    <v-progress-linear v-if="bar.progress" :model-value="progressPct(bar.progress)" color="primary"
                       bg-color="#E3E0F7" bg-opacity="1" height="6" rounded class="week-bar-progress"
                       :aria-label="`${bar.progress.done} of ${bar.progress.total} tasks done`" />
    <span v-if="bar.note" class="text-body-small text-secondary">{{ bar.note }}</span>
    <div v-if="bar.actions.length" class="d-flex flex-wrap ga-2">
      <template v-for="action in bar.actions" :key="action.id">
        <v-btn v-if="action.to" :to="action.to" color="primary" :variant="action.primary ? 'flat' : 'tonal'"
               size="small" @click="emit('follow', action)">{{ action.label }}</v-btn>
        <v-btn v-else color="primary" :variant="action.primary ? 'flat' : 'tonal'" size="small"
               @click="emit('run', action)">{{ action.label }}</v-btn>
      </template>
    </div>
  </div>
</template>

<style scoped>
.week-bar-row {
  gap: 4px 12px;
  padding: 6px 14px;
  min-height: 44px;
}
.week-bar-main {
  flex: 1 1 220px;
  min-width: 0;
  gap: 12px;
}
.week-bar-icon {
  flex: none;
}
.week-bar-text {
  margin: 0;
  min-width: 0;
  font-size: 0.875rem;
  line-height: 1.35;
}
.week-bar-label {
  font-size: 0.8125rem;
  margin-right: 8px;
  white-space: nowrap;
}
.week-bar-icon {
  color: rgb(var(--v-theme-primary));
}
.week-bar-warning {
  background: #fdf1d8; /* TINTS.warning */
}
.week-bar-warning .week-bar-icon {
  color: rgb(var(--v-theme-warning));
}
.week-bar-success .week-bar-icon {
  color: rgb(var(--v-theme-success));
}
.week-bar-progress {
  flex: 0 0 120px;
  max-width: 120px;
}
</style>
