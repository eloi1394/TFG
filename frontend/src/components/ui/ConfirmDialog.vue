<script setup>
// A dialog that asks before an action and says what will happen (default slot). With `canConfirm` false it
// only explains why the action isn't possible, with an OK button (no greyed-out buttons: U2 of the plan).
const props = defineProps({
  modelValue: { type: Boolean, required: true },
  title: { type: String, required: true },
  confirmLabel: { type: String, default: 'Confirm' },
  cancelLabel: { type: String, default: 'Cancel' },
  canConfirm: { type: Boolean, default: true },
  busy: { type: Boolean, default: false },
  error: { type: String, default: '' },
  tone: { type: String, default: 'primary', validator: (v) => ['primary', 'error'].includes(v) },
})
const emit = defineEmits(['update:modelValue', 'confirm'])
const close = () => !props.busy && emit('update:modelValue', false)
</script>

<template>
  <v-dialog :model-value="modelValue" max-width="480" @update:model-value="(open) => !open && close()">
    <v-card class="pa-6" :aria-label="title">
      <h2 class="text-title-large font-weight-bold mb-3">{{ title }}</h2>
      <div class="text-body-medium"><slot /></div>
      <v-alert v-if="error" type="error" class="mt-4" role="alert">{{ error }}</v-alert>
      <div class="d-flex justify-end flex-wrap ga-2 mt-6">
        <template v-if="canConfirm">
          <v-btn variant="text" :disabled="busy" @click="close">{{ cancelLabel }}</v-btn>
          <v-btn :color="tone" variant="flat" :loading="busy" @click="emit('confirm')">{{ confirmLabel }}</v-btn>
        </template>
        <v-btn v-else color="primary" variant="flat" @click="close">OK</v-btn>
      </div>
    </v-card>
  </v-dialog>
</template>
