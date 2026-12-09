<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { DAYS_LONG, dayDate, hours } from '@/format'
import { asNumber, intRule } from '@/rules'

// S3 My free time: the minutes I can spend on tasks each day of this week (US6, decisions 1 and 3). A card on
// the Members & free time page since U1; saving keeps you on the page.
const week = useWeekStore()

const minutes = ref([])
const saved = ref(false)
const prefilledFrom = ref(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const justSaved = ref(false)
// an edit after saving hides the "saved" note
watch(minutes, () => (justSaved.value = false), { deep: true })

async function load() {
  loading.value = true
  error.value = ''
  justSaved.value = false
  minutes.value = []
  if (!week.selected) {
    loading.value = false
    return
  }
  try {
    const mine = await api.myAvailability(week.selected.id)
    minutes.value = [...mine.free_min]
    saved.value = mine.saved
    prefilledFrom.value = mine.prefilled_from
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
// the week picker can switch to another open week
onMounted(async () => {
  await week.load()
  watch(() => week.selected?.id, load, { immediate: true })
})

const editable = computed(() => week.selected?.status === 'draft')
const dates = computed(() => (week.selected ? DAYS_LONG.map((_, i) => dayDate(week.selected.start_date, i)) : []))
const rule = intRule(0, 1440, 'From 0 to 1440 minutes')
const valid = computed(() => minutes.value.length === 7 && minutes.value.every((v) => rule(v) === true))
const total = computed(() => minutes.value.reduce((sum, v) => sum + (asNumber(v) || 0), 0))
const prefilledLabel = computed(() =>
  prefilledFrom.value ? dayDate(prefilledFrom.value, 0, { day: 'numeric', month: 'long' }) : '')

function setAvailable(day, available) {
  minutes.value[day] = available ? 60 : 0
}

async function save() {
  busy.value = true
  error.value = ''
  justSaved.value = false
  try {
    await api.saveMyAvailability(week.selected.id, minutes.value.map(Number))
    saved.value = true
    prefilledFrom.value = null
    justSaved.value = true
    await week.refresh()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <v-card id="free-time" class="pa-5">
    <h2 class="text-title-large mb-1">My free time</h2>
    <p class="text-body-medium text-secondary mb-4">
      The minutes you can spend on household tasks each day (60 = 1 hour). A day at 0 means you're not available:
      you get no tasks that day. On other days the plan can go over your time only if the week is overloaded.
    </p>

    <v-progress-linear v-if="loading" indeterminate aria-label="Loading your free time" />

    <EmptyState v-else-if="!week.selected" title="No week started yet." icon="mdi-calendar-blank-outline">
      You can enter your free time once an admin starts the week.
    </EmptyState>

    <template v-else-if="minutes.length">
      <v-alert v-if="justSaved" type="success" variant="tonal" class="mb-4" role="status">
        Free time saved for this week.
      </v-alert>
      <v-alert v-else-if="!saved && prefilledFrom" type="info" variant="tonal" class="mb-4" role="status">
        Copied from the week of {{ prefilledLabel }}. Check it and save it for this week.
      </v-alert>
      <v-alert v-else-if="!saved" type="info" variant="tonal" class="mb-4" role="status">
        Not set yet for this week.
      </v-alert>
      <PlanDiscardWarning />
      <v-alert v-if="!editable" type="warning" variant="tonal" class="mb-4">
        The plan of this week is confirmed, so the free time can no longer change.
      </v-alert>

      <v-form @submit.prevent="save">
        <v-row v-for="(name, day) in DAYS_LONG" :key="name" dense align="center">
          <v-col cols="12" sm="4">
            <span class="font-weight-medium">{{ name }}</span>
            <span class="text-secondary ml-2">{{ dates[day] }}</span>
          </v-col>
          <v-col cols="7" sm="5">
            <v-text-field v-model.number="minutes[day]" type="number" min="0" max="1440" step="15"
                          :label="`${name}, minutes`" suffix="min" density="compact" :rules="[rule]"
                          :disabled="!editable" hide-details="auto" />
          </v-col>
          <v-col cols="5" sm="3">
            <v-switch :model-value="minutes[day] > 0" :label="minutes[day] > 0 ? 'Available' : 'Not available'"
                      :aria-label="`${name}: available`" color="primary" density="compact" hide-details
                      :disabled="!editable" @update:model-value="(on) => setAvailable(day, on)" />
          </v-col>
        </v-row>

        <div class="d-flex align-center flex-wrap ga-3 mt-4">
          <span aria-live="polite">Total: {{ hours(total) }} this week</span>
          <v-spacer />
          <v-btn v-if="editable" type="submit" color="primary" variant="flat" :disabled="!valid" :loading="busy">Save for this week</v-btn>
        </div>
      </v-form>
    </template>

    <v-alert v-if="error" type="error" variant="tonal" class="mt-3" role="alert">{{ error }}</v-alert>
  </v-card>
</template>
