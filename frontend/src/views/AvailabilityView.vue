<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'

// S3 My free time: the minutes I can spend on tasks each day of this week (US6, decisions 1 and 3).
const week = useWeekStore()
const router = useRouter()

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const minutes = ref([])
const saved = ref(false)
const prefilledFrom = ref(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')

onMounted(async () => {
  await week.load()
  if (!week.current) return router.replace({ name: 'week' })
  try {
    const mine = await api.myAvailability(week.current.id)
    minutes.value = [...mine.free_min]
    saved.value = mine.saved
    prefilledFrom.value = mine.prefilled_from
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})

const editable = computed(() => week.current?.status === 'draft')
const dates = computed(() => {
  if (!week.current) return []
  const monday = new Date(`${week.current.start_date}T00:00:00`)
  return DAY_NAMES.map((_, i) => {
    const d = new Date(monday)
    d.setDate(monday.getDate() + i)
    return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
  })
})
const asNumber = (v) => (v === '' || v === null ? NaN : Number(v))
const rule = (v) => (Number.isInteger(asNumber(v)) && v >= 0 && v <= 1440) || 'From 0 to 1440 minutes'
const valid = computed(() => minutes.value.length === 7 && minutes.value.every((v) => rule(v) === true))
const total = computed(() => minutes.value.reduce((sum, v) => sum + (asNumber(v) || 0), 0))
const prefilledLabel = computed(() =>
  prefilledFrom.value
    ? new Date(`${prefilledFrom.value}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'long' })
    : '')

function setAvailable(day, available) {
  minutes.value[day] = available ? 60 : 0
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    await api.saveMyAvailability(week.current.id, minutes.value.map(Number))
    await week.refresh()
    router.push({ name: 'week' })
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <v-card class="pa-5" elevation="1">
    <h1 class="text-title-large mb-1">My free time</h1>
    <p class="text-body-medium text-medium-emphasis mb-4">
      The minutes you can spend on household tasks each day (60 = 1 hour). A day at 0 means you're not available:
      you get no tasks that day. On other days the plan can go over your time only if the week is overloaded.
    </p>

    <v-progress-linear v-if="loading" indeterminate aria-label="Loading your free time" />

    <template v-else-if="minutes.length">
      <v-alert v-if="!saved && prefilledFrom" type="info" variant="tonal" class="mb-4" role="status">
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
        <v-row v-for="(name, day) in DAY_NAMES" :key="name" dense align="center">
          <v-col cols="12" sm="4">
            <span class="font-weight-medium">{{ name }}</span>
            <span class="text-medium-emphasis ml-2">{{ dates[day] }}</span>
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
          <span aria-live="polite">Total: {{ Math.floor(total / 60) }} h {{ total % 60 }} min this week</span>
          <v-spacer />
          <v-btn variant="text" :to="{ name: 'week' }">Back</v-btn>
          <v-btn v-if="editable" type="submit" color="primary" :disabled="!valid" :loading="busy">Save for this week</v-btn>
        </div>
      </v-form>
    </template>

    <v-alert v-if="error" type="error" variant="tonal" class="mt-3" role="alert">{{ error }}</v-alert>
  </v-card>
</template>
