<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'
import WeekPicker from '@/components/WeekPicker.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { DAYS, hours } from '@/format'
import { intRule } from '@/rules'

// S4 Tasks and S4b task editor (US8, US9). Admins edit while the week is a draft; members only see.
const session = useSessionStore()
const week = useWeekStore()
const route = useRoute()
const router = useRouter()

const tasks = ref([])
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  await week.load()
  if (!week.selected) {
    loading.value = false
    return
  }
  await reload()
  // S7 quick fix "Edit the task" opens its editor straight away
  const toEdit = tasks.value.find((t) => t.id === Number(route.query.edit))
  if (toEdit && canEdit.value) openEdit(toEdit)
  // the week picker can switch to another open week
  watch(() => week.selected?.id, async (id) => {
    if (!id) return
    loading.value = true
    await reload()
  })
})

async function reload() {
  try {
    tasks.value = await api.tasks(week.selected.id)
    error.value = ''
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

const canEdit = computed(() => session.isAdmin && week.selected?.status === 'draft')
const members = computed(() => week.selectedSetup?.members ?? [])
const nameOf = (userId) => members.value.find((m) => m.user_id === userId)?.display_name ?? 'someone'
const totalMin = computed(() => tasks.value.reduce((sum, t) => sum + t.minutes_per_week, 0))

function when(task) {
  const days = task.days.length === 7 ? 'any day' : task.days.map((d) => DAYS[d]).join(', ')
  if (task.frequency === 'each_day') return task.days.length === 7 ? 'Every day' : `Every ${days}`
  return `Once, on ${days}`
}

// --- editor dialog (create and edit) ---
const dialog = ref(false)
const form = ref(null)
const editingId = ref(null)
const draft = ref(emptyDraft())
const saving = ref(false)
const formError = ref('')

function emptyDraft() {
  return { name: '', duration_min: 30, frequency: 'once', days: [0, 1, 2, 3, 4, 5, 6], pinned_user_id: null }
}

function openNew() {
  editingId.value = null
  draft.value = emptyDraft()
  formError.value = ''
  dialog.value = true
}

function openEdit(task) {
  editingId.value = task.id
  draft.value = { name: task.name, duration_min: task.duration_min, frequency: task.frequency,
                  days: [...task.days], pinned_user_id: task.pinned_user_id }
  formError.value = ''
  dialog.value = true
}

const nameRule = (v) => (!!v?.trim() && v.trim().length <= 60) || 'From 1 to 60 characters'
const durationRule = intRule(1, 1440, 'From 1 to 1440 minutes')
const daysValid = computed(() => draft.value.days.length > 0)
const pinOptions = computed(() => [{ title: 'Nobody: the planner decides', value: null },
  ...members.value.map((m) => ({ title: m.display_name, value: m.user_id }))])

async function save() {
  const { valid } = await form.value.validate()
  if (!valid || !daysValid.value) return
  saving.value = true
  formError.value = ''
  const body = { ...draft.value, name: draft.value.name.trim(), duration_min: Number(draft.value.duration_min) }
  try {
    if (editingId.value) await api.updateTask(week.selected.id, editingId.value, body)
    else await api.createTask(week.selected.id, body)
    dialog.value = false
    await reload()
    await week.refresh()
  } catch (e) {
    formError.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}

// --- delete, with an in-page confirmation ---
const toDelete = ref(null)
const deleteTitle = computed(() => `Delete "${toDelete.value?.name ?? ''}"?`)

async function confirmDelete() {
  try {
    await api.deleteTask(week.selected.id, toDelete.value.id)
    toDelete.value = null
    await reload()
    await week.refresh()
  } catch (e) {
    error.value = errorMessage(e)
    toDelete.value = null
  }
}
</script>

<template>
  <PageHeader title="Tasks this week">
    <template v-if="canEdit" #actions>
      <v-btn color="primary" variant="flat" prepend-icon="mdi-plus" @click="openNew">Add a task</v-btn>
    </template>
    Duration counts hands-on minutes only. The planner gives each occurrence to one person on one of its days.
  </PageHeader>
  <WeekPicker />

  <v-card class="pa-5">

    <PlanDiscardWarning v-if="canEdit" />
    <v-progress-linear v-if="loading" indeterminate aria-label="Loading the tasks" />

    <EmptyState v-else-if="!week.selected" title="No week started yet." icon="mdi-calendar-blank-outline">
      The tasks belong to a week: they can be added once an admin starts it on the dashboard.
      <template #actions>
        <v-btn :to="{ name: 'dashboard' }" color="primary" variant="tonal">Go to the dashboard</v-btn>
      </template>
    </EmptyState>

    <template v-else>
      <EmptyState v-if="!tasks.length" title="No tasks yet." icon="mdi-format-list-checks">
        <span v-if="canEdit">Add the household's tasks for this week.</span>
      </EmptyState>
      <v-list v-else lines="two" class="pa-0">
        <v-list-item v-for="t in tasks" :key="t.id" class="px-0">
          <v-list-item-title class="font-weight-medium">{{ t.name }}</v-list-item-title>
          <v-list-item-subtitle>
            {{ t.duration_min }} min · {{ when(t) }}<span v-if="t.pinned_user_id"> · always {{ nameOf(t.pinned_user_id) }}</span>
          </v-list-item-subtitle>
          <template #append>
            <span class="text-secondary mr-2 d-none d-sm-inline">{{ hours(t.minutes_per_week) }}/week</span>
            <template v-if="canEdit">
              <v-btn icon="mdi-pencil-outline" variant="text" size="small" :aria-label="`Edit ${t.name}`" @click="openEdit(t)" />
              <v-btn icon="mdi-delete-outline" variant="text" size="small" :aria-label="`Delete ${t.name}`" @click="toDelete = t" />
            </template>
          </template>
        </v-list-item>
      </v-list>
      <v-divider class="my-3" />
      <div class="d-flex align-center">
        <span>Total: <strong>{{ hours(totalMin) }}</strong> of tasks this week</span>
        <v-spacer />
        <v-btn variant="text" :to="{ name: 'dashboard' }">Back to the dashboard</v-btn>
      </div>
      <p v-if="!canEdit && week.selected?.status === 'draft'" class="text-body-small text-secondary mt-2">
        Only an admin can change the tasks.
      </p>
    </template>

    <v-alert v-if="error" type="error" variant="tonal" class="mt-3" role="alert">{{ error }}</v-alert>
  </v-card>

  <!-- S4b editor -->
  <v-dialog v-model="dialog" max-width="560">
    <v-card class="pa-6">
      <h2 class="text-title-large font-weight-bold mb-4">{{ editingId ? 'Edit task' : 'New task' }}</h2>
      <v-form ref="form" @submit.prevent="save">
        <v-text-field v-model="draft.name" label="Name" :rules="[nameRule]" autofocus counter="60" />
        <v-text-field v-model.number="draft.duration_min" label="Duration" type="number" min="1" max="1440" step="5"
                      suffix="min" :rules="[durationRule]" hint="Hands-on time only (not the washing machine's cycle)"
                      persistent-hint class="mb-3" />

        <v-radio-group v-model="draft.frequency" label="How often" hide-details class="mb-2">
          <v-radio value="once" label="Once this week, on one of the days below (the planner picks)" />
          <v-radio value="each_day" label="On every day selected below" />
        </v-radio-group>

        <p class="text-body-medium mb-1" id="days-label">Days</p>
        <v-chip-group v-model="draft.days" multiple column selected-class="text-primary" aria-labelledby="days-label">
          <v-chip v-for="(d, i) in DAYS" :key="d" :value="i" filter variant="outlined" color="primary">{{ d }}</v-chip>
        </v-chip-group>
        <p v-if="!daysValid" class="text-error text-body-small mb-2" role="alert">Choose at least one day.</p>

        <v-select v-model="draft.pinned_user_id" :items="pinOptions" label="Always done by" class="mt-3"
                  hint="Pin a task that naturally belongs to someone. Its minutes still count toward their share."
                  persistent-hint />

        <v-alert v-if="formError" type="error" variant="tonal" class="mt-3" role="alert">{{ formError }}</v-alert>
        <div class="d-flex mt-5">
          <v-spacer />
          <v-btn variant="text" @click="dialog = false">Cancel</v-btn>
          <v-btn type="submit" color="primary" variant="flat" :loading="saving">{{ editingId ? 'Save' : 'Add task' }}</v-btn>
        </div>
      </v-form>
    </v-card>
  </v-dialog>

  <!-- delete confirmation (in the page, not a browser dialog) -->
  <ConfirmDialog :model-value="!!toDelete" :title="deleteTitle" confirm-label="Delete"
                 tone="error" @update:model-value="(open) => !open && (toDelete = null)" @confirm="confirmDelete">
    It is removed from this week only.
  </ConfirmDialog>
</template>
