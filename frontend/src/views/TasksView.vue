<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api, errorMessage } from '@/api'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'
import WeekPicker from '@/components/WeekPicker.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import MemberChip from '@/components/ui/MemberChip.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { DAYS, hours } from '@/format'
import { useMemberColors } from '@/memberColors'
import { intRule } from '@/rules'
import { isFirstWeek, recommended, starterSet, taskBody, templateMinutes, totalMinutes, whenText } from '@/tasks'
import LoadingBlock from '@/components/ui/LoadingBlock.vue'

// S4 Tasks and S4b task editor (US8, US9), redesigned in U4 (sketch 4, idea 3): the week's tasks as a table,
// recommended tasks to add with one click, and "Start with a typical home" on a household's first week.
// Admins edit while the week is a draft; members only see.
const session = useSessionStore()
const week = useWeekStore()
const route = useRoute()
const router = useRouter()

const tasks = ref([])
const templates = ref([]) // the recommended tasks (GET /task-templates)
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  await week.load()
  templates.value = await api.taskTemplates().catch(() => [])
  // the week picker can switch to another open week, and starting the first week from here selects it (audit B4:
  // watched before the early return below, so the starter and the recommended tasks appear without a reload)
  watch(() => week.selected?.id, async (id) => {
    if (!id) return
    loading.value = true
    await reload()
  })
  if (!week.selected) {
    loading.value = false
    return
  }
  await reload()
  // S7 quick fix "Edit the task" opens its editor straight away
  const toEdit = tasks.value.find((t) => t.id === Number(route.query.edit))
  if (toEdit && canEdit.value) openEdit(toEdit)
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
const colorOf = useMemberColors()
const { xs } = useDisplay() // U9: a list instead of the table on a phone
const nameOf = (userId) => members.value.find((m) => m.user_id === userId)?.display_name ?? 'someone'
const totalMin = computed(() => totalMinutes(tasks.value))

// --- recommended tasks and the starter (U4) ---
const suggestions = computed(() => recommended(templates.value, tasks.value))
const offerStarter = computed(() => canEdit.value && !tasks.value.length && isFirstWeek(week.open, week.lastClosed)
  && starterSet(templates.value).length > 0)
const starterMin = computed(() => totalMinutes(starterSet(templates.value).map((t) => ({ minutes_per_week: templateMinutes(t) }))))
const adding = ref(null) // the key being added, or 'starter'

async function addTemplates(list, key) {
  adding.value = key
  error.value = ''
  try {
    for (const t of list) await api.createTask(week.selected.id, taskBody(t))
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    await reload()
    await week.refresh()
    adding.value = null
  }
}
const addRecommended = (t) => addTemplates([t], t.key)
const addStarter = () => addTemplates(starterSet(templates.value, tasks.value), 'starter')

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
      <v-btn color="primary" variant="flat" prepend-icon="mdi-plus" @click="openNew">New task</v-btn>
    </template>
    Duration counts hands-on minutes only. The planner gives each occurrence to one person on one of its days.
  </PageHeader>
  <WeekPicker />

  <LoadingBlock v-if="loading" label="Loading the tasks" type="heading, table" />

  <v-card v-else-if="!week.selected" class="pa-5">
    <EmptyState title="No week started yet." icon="mdi-calendar-blank-outline">
      The tasks belong to a week: they can be added once an admin starts it on the dashboard.
      <template #actions>
        <v-btn :to="{ name: 'dashboard' }" color="primary" variant="tonal">Go to the dashboard</v-btn>
      </template>
    </EmptyState>
  </v-card>

  <v-row v-else>
    <v-col cols="12" :lg="canEdit && suggestions.length ? 8 : 12">
      <v-card class="pa-5">
        <PlanDiscardWarning v-if="canEdit" />
        <div class="d-flex align-center flex-wrap ga-2 mb-3">
          <h2 class="text-title-large font-weight-bold">The week's tasks</h2>
          <v-spacer />
          <span v-if="tasks.length" class="text-body-medium" data-testid="total">
            {{ tasks.length }} {{ tasks.length === 1 ? 'task' : 'tasks' }} · <strong>{{ hours(totalMin) }}</strong> in total
          </span>
        </div>

        <EmptyState v-if="offerStarter" title="How would you like to start?" icon="mdi-home-outline">
          Start with a typical home: {{ starterSet(templates).length }} common tasks, {{ hours(starterMin) }} a
          week. Change or remove any of them afterwards.
          <template #actions>
            <v-btn color="primary" variant="flat" prepend-icon="mdi-home-plus-outline" :loading="adding === 'starter'"
                   @click="addStarter">Start with a typical home</v-btn>
            <v-btn variant="tonal" color="primary" @click="openNew">Start from scratch</v-btn>
          </template>
        </EmptyState>
        <EmptyState v-else-if="!tasks.length" title="No tasks yet." icon="mdi-format-list-checks">
          <span v-if="canEdit">Add the household's tasks for this week, or pick some of the recommended ones.</span>
        </EmptyState>

        <v-list v-else-if="xs" class="py-0" data-testid="task-list">
          <v-list-item v-for="t in tasks" :key="t.id" class="px-0 py-2">
            <v-list-item-title class="font-weight-medium">{{ t.name }}</v-list-item-title>
            <v-list-item-subtitle class="wrap">
              {{ t.duration_min }} min · {{ whenText(t) }}<template v-if="t.minutes_per_week !== t.duration_min">
                · {{ hours(t.minutes_per_week) }}/week</template>
            </v-list-item-subtitle>
            <div class="mt-1">
              <MemberChip v-if="t.pinned_user_id" :name="nameOf(t.pinned_user_id)" :color="colorOf(t.pinned_user_id)" />
              <span v-else class="text-body-small text-secondary">Planner decides</span>
            </div>
            <template v-if="canEdit" #append>
              <v-btn icon="mdi-pencil-outline" variant="text" size="small" :aria-label="`Edit ${t.name}`" @click="openEdit(t)" />
              <v-btn icon="mdi-delete-outline" variant="text" size="small" :aria-label="`Delete ${t.name}`" @click="toDelete = t" />
            </template>
          </v-list-item>
        </v-list>

        <div v-else class="table-scroll">
          <v-table class="task-table">
            <thead>
              <tr>
                <th scope="col">Task</th>
                <th scope="col" class="text-end">Minutes</th>
                <th scope="col">Days</th>
                <th scope="col">Person</th>
                <th v-if="canEdit" scope="col"><span class="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in tasks" :key="t.id">
                <th scope="row" class="font-weight-medium">
                  {{ t.name }}
                  <div class="text-body-small text-secondary">{{ whenText(t) }}</div>
                </th>
                <td class="text-end text-no-wrap">
                  {{ t.duration_min }} min
                  <div v-if="t.minutes_per_week !== t.duration_min" class="text-body-small text-secondary">
                    {{ hours(t.minutes_per_week) }}/week
                  </div>
                </td>
                <td>
                  <div class="day-chips" role="img" :aria-label="whenText(t)">
                    <span v-for="(d, i) in DAYS" :key="d" class="day-chip" :class="{ on: t.days.includes(i) }"
                          aria-hidden="true">{{ d.charAt(0) }}</span>
                  </div>
                </td>
                <td>
                  <MemberChip v-if="t.pinned_user_id" :name="nameOf(t.pinned_user_id)" :color="colorOf(t.pinned_user_id)" />
                  <span v-else class="text-body-medium text-secondary">Planner decides</span>
                </td>
                <td v-if="canEdit" class="text-end text-no-wrap">
                  <v-btn icon="mdi-pencil-outline" variant="text" size="small" :aria-label="`Edit ${t.name}`" @click="openEdit(t)" />
                  <v-btn icon="mdi-delete-outline" variant="text" size="small" :aria-label="`Delete ${t.name}`" @click="toDelete = t" />
                </td>
              </tr>
            </tbody>
          </v-table>
        </div>

        <p v-if="!canEdit && week.selected?.status === 'draft'" class="text-body-small text-secondary mt-3">
          Only an admin can change the tasks.
        </p>
        <v-alert v-if="error" type="error" variant="tonal" class="mt-3" role="alert">{{ error }}</v-alert>
      </v-card>
    </v-col>

    <v-col v-if="canEdit && suggestions.length" cols="12" lg="4">
      <v-card class="pa-5" data-testid="recommended">
        <h2 class="text-title-large font-weight-bold">Recommended tasks</h2>
        <p class="text-body-medium text-secondary mb-2">Common in most homes. Add one as it is, then edit it.</p>
        <v-list class="py-0 recommended-list" density="compact">
          <v-list-item v-for="t in suggestions" :key="t.key" class="px-0">
            <v-list-item-title class="font-weight-medium">{{ t.name }}</v-list-item-title>
            <v-list-item-subtitle>{{ t.duration_min }} min · {{ whenText(t) }}</v-list-item-subtitle>
            <template #append>
              <v-btn icon="mdi-plus" variant="tonal" color="primary" size="small" :aria-label="`Add ${t.name}`"
                     :loading="adding === t.key" :disabled="!!adding" @click="addRecommended(t)" />
            </template>
          </v-list-item>
        </v-list>
      </v-card>
    </v-col>
  </v-row>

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

<style scoped>
.recommended-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  column-gap: 24px;
}
.wrap {
  white-space: normal;
  -webkit-line-clamp: unset;
  line-clamp: unset;
}
.table-scroll {
  overflow-x: auto;
}
.task-table th[scope='row'] {
  font-size: 0.9375rem;
}
.day-chips {
  display: flex;
  gap: 3px;
}
.day-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  font-size: 0.6875rem;
  font-weight: 600;
  color: #6b6890;
  background: #f1f0f8;
}
.day-chip.on {
  color: #fff;
  background: #5b52d6;
}
</style>
