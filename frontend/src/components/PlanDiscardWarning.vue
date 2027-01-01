<script setup>
import { useWeekStore } from '@/stores/week'

// Decision 5: a warning before an edit discards the generated plan of a draft week. forPreparing: the edit
// applies to the week being prepared whichever week is shown (the split, audit B8).
const props = defineProps({ forPreparing: { type: Boolean, default: false } })
const week = useWeekStore()
</script>

<template>
  <v-alert v-if="props.forPreparing ? week.preparingHasPlan : week.hasDraftPlan" type="warning" variant="tonal"
           density="compact" class="mb-4" role="status">
    Saving discards the plan already generated<template v-if="props.forPreparing"> for the week being
    prepared</template>; an admin generates it again.
  </v-alert>
</template>
