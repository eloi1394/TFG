<script setup>
// One task: a tick (when `checkable`), its name and minutes, a short note and a status on the right (slot).
// The checkbox's label is "<name> · <minutes> min", so screen readers and the browser scenario find it.
const props = defineProps({
  name: { type: String, required: true },
  minutes: { type: Number, required: true },
  done: { type: Boolean, default: false },
  checkable: { type: Boolean, default: true },
  disabled: { type: Boolean, default: false },
  note: { type: String, default: '' },
})
const emit = defineEmits(['update:done'])
const label = () => `${props.name} · ${props.minutes} min`
</script>

<template>
  <div class="task-card" :class="{ 'task-card-done': done }">
    <v-checkbox v-if="checkable" :model-value="done" :disabled="disabled" :label="label()" hide-details
                density="compact" color="primary" class="flex-grow-1"
                @update:model-value="(value) => emit('update:done', !!value)" />
    <div v-else class="flex-grow-1 py-2">
      <span class="font-weight-medium">{{ name }}</span> · {{ minutes }} min
    </div>
    <span v-if="note" class="text-body-small text-secondary">{{ note }}</span>
    <slot name="status" />
  </div>
</template>

<style scoped>
.task-card {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
  padding: 4px 14px;
  border-radius: 16px;
  background: #f7f6fc; /* TASK_BG.todo in theme.js */
}
.task-card + .task-card {
  margin-top: 8px;
}
.task-card-done {
  background: #f1f7f1; /* TASK_BG.done */
}
</style>
