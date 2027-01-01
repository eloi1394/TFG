<script setup>
import { computed } from 'vue'
import { useDisplay } from 'vuetify'

// One week of the week bar (WeekBar.vue): icon, date, one sentence, progress and the next step on one line.
// On a phone (polish A4): one line only, the main step as a button and the others in a "more" menu.
const props = defineProps({
  label: { type: String, default: '' },
  bar: { type: Object, required: true },
})
const emit = defineEmits(['run', 'follow'])
const { xs } = useDisplay()
const shown = computed(() => {
  if (!xs.value || props.bar.actions.length < 2) return props.bar.actions
  return [props.bar.actions.find((a) => a.primary) ?? props.bar.actions[0]]
})
const more = computed(() => props.bar.actions.filter((a) => !shown.value.includes(a)))
function act(action) {
  emit(action.to ? 'follow' : 'run', action)
}

const ICONS = { neutral: 'mdi-calendar-week', warning: 'mdi-alert-outline', success: 'mdi-check-circle-outline' }
const progressPct = (p) => (p?.total ? (100 * p.done) / p.total : 0)
</script>

<template>
  <div class="week-bar-row d-flex align-center" :class="[`week-bar-${bar.tone}`, { 'flex-wrap': !xs, 'week-bar-xs': xs }]"
       :data-testid="`week-bar-${bar.state}`">
    <div class="week-bar-main d-flex align-center">
      <v-icon :icon="ICONS[bar.tone]" size="20" class="week-bar-icon" aria-hidden="true" />
      <p class="week-bar-text">
        <span v-if="label && !xs" class="week-bar-label text-secondary">{{ label }}</span>
        <span class="font-weight-semibold" role="status" aria-live="polite">{{ bar.text }}</span>
      </p>
    </div>
    <v-progress-linear v-if="bar.progress && !xs" :model-value="progressPct(bar.progress)" color="primary"
                       bg-color="#E3E0F7" bg-opacity="1" height="6" rounded class="week-bar-progress"
                       :aria-label="`${bar.progress.done} of ${bar.progress.total} tasks done`" />
    <span v-if="bar.note && !xs" class="text-body-small text-secondary">{{ bar.note }}</span>
    <div v-if="bar.actions.length" class="d-flex flex-nowrap ga-1 flex-none">
      <template v-for="action in shown" :key="action.id">
        <v-btn v-if="action.to" :to="action.to" color="primary" :variant="action.primary ? 'flat' : 'tonal'"
               size="small" @click="emit('follow', action)">{{ action.label }}</v-btn>
        <v-btn v-else color="primary" :variant="action.primary ? 'flat' : 'tonal'" size="small"
               @click="emit('run', action)">{{ action.label }}</v-btn>
      </template>
      <v-menu v-if="more.length">
        <template #activator="{ props: menu }">
          <v-btn v-bind="menu" icon="mdi-dots-horizontal" size="small" variant="text" aria-label="More week actions" />
        </template>
        <v-list density="compact" bg-color="surface">
          <v-list-item v-for="action in more" :key="action.id" :to="action.to" :title="action.label" @click="act(action)" />
        </v-list>
      </v-menu>
    </div>
  </div>
</template>

<style scoped>
.flex-none {
  flex: none;
}
.week-bar-xs .week-bar-main {
  flex: 1 1 0;
  gap: 8px;
}
.week-bar-xs .week-bar-text {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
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
