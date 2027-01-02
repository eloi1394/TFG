<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useDisplay } from 'vuetify'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import { useMemberColors } from '@/memberColors'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import { DAYS, DAYS_LONG, dayDate, hours } from '@/format'
import { asNumber, intRule } from '@/rules'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// Free time of the week (US6, decisions 1 and 3), redesigned in U5 (sketch 3): one table with a row per member
// and a column per day. My row is editable while the week is a draft; the others are read-only, because each
// member enters their own free time. Members who haven't saved theirs yet are marked. On a phone: my days as a
// form, the others as a list with their totals.
const session = useSessionStore()
const week = useWeekStore()
const colorOf = useMemberColors()
const { xs } = useDisplay()

const minutes = ref([]) // mine, being edited
const saved = ref(false)
const prefilledFrom = ref(null)
const others = ref([]) // everyone else: { user_id, display_name, free_min | null }
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const justSaved = ref(false)
watch(minutes, () => (justSaved.value = false), { deep: true }) // an edit after saving hides the "saved" note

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
    const [mine, everyone] = await Promise.all([api.myAvailability(week.selected.id),
      api.everyoneAvailability(week.selected.id)])
    minutes.value = [...mine.free_min]
    saved.value = mine.saved
    prefilledFrom.value = mine.prefilled_from
    others.value = everyone.filter((m) => m.user_id !== session.user.id)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
onMounted(async () => {
  await week.load()
  watch(() => week.selected?.id, load, { immediate: true }) // the week picker can switch weeks
})

const editable = computed(() => week.selected?.status === 'draft')
// polish A4: a week started while under way plans nothing before its first day, so those days ask for nothing
const past = (day) => day < (week.selected?.first_day ?? 0)
const dates = computed(() => (week.selected ? DAYS_LONG.map((_, i) => dayDate(week.selected.start_date, i)) : []))
const rule = intRule(0, 1440, 'From 0 to 1440 minutes')
const valid = computed(() => minutes.value.length === 7 && minutes.value.every((v, d) => past(d) || rule(v) === true))
const total = computed(() => minutes.value.reduce((sum, v, d) => sum + (past(d) ? 0 : asNumber(v) || 0), 0))
const sum = (list) => list.reduce((a, b) => a + b, 0)
const missing = computed(() => others.value.filter((m) => !m.free_min).map((m) => m.display_name))
const prefilledLabel = computed(() =>
  prefilledFrom.value ? dayDate(prefilledFrom.value, 0, { day: 'numeric', month: 'long' }) : '')

async function save() {
  busy.value = true
  error.value = ''
  justSaved.value = false
  try {
    await api.saveMyAvailability(week.selected.id, minutes.value.map((v, d) => (past(d) ? 0 : Number(v))))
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
    <h2 class="text-title-large mb-1">Free time</h2>
    <p class="text-body-medium text-secondary mb-3">Minutes per day for household tasks. 0 = not available.</p>

    <LoadingBlock v-if="loading" label="Loading the free time" type="table-heading, table-row, table-row" />

    <EmptyState v-else-if="!week.selected" title="No week started yet." icon="mdi-calendar-blank-outline">
      You can enter your free time once an admin starts the week.
    </EmptyState>

    <template v-else-if="minutes.length">
      <v-alert v-if="justSaved" type="success" variant="tonal" class="mb-4" role="status">
        Saved.
      </v-alert>
      <v-alert v-else-if="!saved && prefilledFrom" type="info" variant="tonal" class="mb-4" role="status">
        Copied from the week of {{ prefilledLabel }}: check it and save.
      </v-alert>
      <PlanDiscardWarning />
      <v-alert v-if="!editable" type="info" variant="tonal" class="mb-4">
        Confirmed: free time is locked.
      </v-alert>

      <v-form @submit.prevent="save">
        <!-- phone: my days as a form, the others as a list -->
        <template v-if="xs">
          <v-row v-for="(name, day) in DAYS_LONG" :key="name" dense align="center">
            <v-col cols="5">
              <span class="font-weight-medium">{{ name }}</span>
              <div class="text-body-small text-secondary">{{ dates[day] }}</div>
            </v-col>
            <v-col cols="7">
              <!-- polish A4: the day is already on the left; the box only says "min" (its aria-label keeps the day) -->
              <span v-if="past(day)" class="text-secondary">Past</span>
              <v-text-field v-else-if="editable" v-model.number="minutes[day]" type="number" min="0" max="1440" step="15"
                            :aria-label="`${name}, minutes`" suffix="min" density="compact" :rules="[rule]"
                            hide-details="auto" />
              <span v-else class="font-weight-medium">{{ minutes[day] === 0 ? '–' : `${minutes[day]} min` }}</span>
            </v-col>
          </v-row>
        </template>

        <!-- tablet and desktop: the week's table -->
        <div v-else class="table-scroll">
          <v-table class="free-table" density="comfortable">
            <thead>
              <tr>
                <th scope="col">Member</th>
                <th v-for="(d, i) in DAYS" :key="d" scope="col" class="text-center">
                  {{ d }}<div class="text-body-small text-secondary font-weight-regular">{{ dates[i] }}</div>
                </th>
                <th scope="col" class="text-end">Total</th>
              </tr>
            </thead>
            <tbody>
              <tr class="my-row" data-testid="my-row">
                <th scope="row">
                  <span class="d-flex align-center ga-2">
                    <MemberAvatar :name="session.user.display_name" :color="colorOf(session.user.id)" :size="28" />
                    You
                  </span>
                </th>
                <template v-if="editable">
                  <td v-for="(name, day) in DAYS_LONG" :key="name" class="px-1"
                      :class="{ 'text-center text-secondary': past(day) }">
                    <template v-if="past(day)">Past</template>
                    <v-text-field v-else v-model.number="minutes[day]" type="number" min="0" max="1440" step="15"
                                  :label="`${name}, minutes`" density="compact" variant="outlined" :rules="[rule]"
                                  hide-details single-line class="minute-field" />
                  </td>
                </template>
                <!-- polish A4: a confirmed week shows plain numbers, like the others' rows, not greyed-out boxes -->
                <td v-for="(v, day) in minutes" v-else :key="day" class="text-center font-weight-medium"
                    :class="{ 'text-secondary': v === 0 || past(day) }">{{ past(day) ? 'Past' : v === 0 ? '–' : v }}</td>
                <td class="text-end text-no-wrap font-weight-semibold">{{ hours(total) }}</td>
              </tr>
              <tr v-for="m in others" :key="m.user_id">
                <th scope="row">
                  <span class="d-flex align-center ga-2">
                    <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="28" />
                    {{ m.display_name }}
                  </span>
                </th>
                <template v-if="m.free_min">
                  <td v-for="(v, day) in m.free_min" :key="day" class="text-center"
                      :class="{ 'text-secondary': v === 0 || past(day) }">{{ past(day) ? 'Past' : v === 0 ? '–' : v }}</td>
                  <td class="text-end text-no-wrap">{{ hours(sum(m.free_min)) }}</td>
                </template>
                <td v-else colspan="8" class="text-warning">
                  <v-icon icon="mdi-alert-outline" size="small" aria-hidden="true" /> Not entered
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>

        <div class="d-flex align-center flex-wrap ga-3 mt-4">
          <span aria-live="polite">Your total: {{ hours(total) }}</span>
          <v-spacer />
          <v-btn v-if="editable" type="submit" color="primary" variant="flat" :disabled="!valid" :loading="busy">
            Save
          </v-btn>
        </div>
      </v-form>

      <!-- phone: the others -->
      <v-list v-if="xs && others.length" class="mt-4 py-0" aria-label="The others' free time">
        <v-list-item v-for="m in others" :key="m.user_id" class="px-0">
          <template #prepend>
            <MemberAvatar :name="m.display_name" :color="colorOf(m.user_id)" :size="28" class="mr-3" />
          </template>
          <v-list-item-title>{{ m.display_name }}</v-list-item-title>
          <template #append>
            <span v-if="m.free_min">{{ hours(sum(m.free_min)) }}</span>
            <span v-else class="text-warning">Not entered</span>
          </template>
        </v-list-item>
      </v-list>

      <p v-if="missing.length && editable" class="text-body-small text-secondary mt-3" data-testid="missing-free-time">
        Not entered: {{ missing.join(', ') }}.
      </p>
    </template>

    <v-alert v-if="error" type="error" variant="tonal" class="mt-3" role="alert">{{ error }}</v-alert>
  </v-card>
</template>

<style scoped>
.table-scroll {
  overflow-x: auto;
}
.free-table th[scope='row'] {
  white-space: nowrap;
}
.minute-field {
  min-width: 64px;
}
.minute-field :deep(input) {
  text-align: center;
  padding-left: 4px;
  padding-right: 4px;
}
.my-row {
  background: #f7f6fc;
}
</style>
