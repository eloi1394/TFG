<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'
import { errorMessage } from '@/api'

// Household page (US4, US7): members and roles, and the agreed split. Admins edit, members only see.
const session = useSessionStore()
const week = useWeekStore()
onMounted(() => week.load())
const household = computed(() => session.household)
const members = computed(() => household.value.members)
const adminCount = computed(() => members.value.filter((m) => m.role === 'admin').length)
const isMe = (member) => member.user_id === session.user.id

// --- roles ---
const roleBusy = ref(null)
const roleError = ref('')

async function toggleAdmin(member) {
  roleBusy.value = member.user_id
  roleError.value = ''
  try {
    await session.setRole(member.user_id, member.role === 'admin' ? 'member' : 'admin')
  } catch (e) {
    roleError.value = errorMessage(e)
  } finally {
    roleBusy.value = null
  }
}

// --- split: a local copy the admin edits, reset whenever the household changes ---
const shares = ref({})
const tolerance = ref(5)
const splitError = ref('')
const splitSaved = ref(false)
const splitBusy = ref(false)

function resetSplit() {
  shares.value = Object.fromEntries(members.value.map((m) => [m.user_id, m.share_pct]))
  tolerance.value = household.value.tolerance_pct
}
watch(household, resetSplit, { immediate: true })

const asNumber = (value) => (value === '' || value === null ? NaN : Number(value))
const total = computed(() => members.value.reduce((sum, m) => sum + (asNumber(shares.value[m.user_id]) || 0), 0))
const shareRule = (value) => (Number.isInteger(asNumber(value)) && value >= 0 && value <= 100) || 'From 0 to 100'
const toleranceRule = (value) => (Number.isInteger(asNumber(value)) && value >= 0 && value <= 50) || 'From 0 to 50'
const splitValid = computed(() =>
  total.value === 100 &&
  members.value.every((m) => shareRule(shares.value[m.user_id]) === true) &&
  toleranceRule(tolerance.value) === true)
const changed = computed(() =>
  tolerance.value !== household.value.tolerance_pct ||
  members.value.some((m) => asNumber(shares.value[m.user_id]) !== m.share_pct))

// The band each member's minutes should fall in: share ± tolerance, kept within 0-100.
function band(share, tol) {
  return `${Math.max(0, share - tol)}–${Math.min(100, share + tol)} %`
}

async function saveSplit() {
  splitBusy.value = true
  splitError.value = ''
  splitSaved.value = false
  try {
    await session.setSplit(Number(tolerance.value),
      members.value.map((m) => ({ user_id: m.user_id, share_pct: Number(shares.value[m.user_id]) })))
    splitSaved.value = true
    await week.refresh() // a draft week follows the split, and its generated plan is discarded
  } catch (e) {
    splitError.value = errorMessage(e)
  } finally {
    splitBusy.value = false
  }
}
</script>

<template>
  <v-row>
    <v-col cols="12">
      <v-card class="pa-5" elevation="1">
        <h1 class="text-title-large mb-3">Members</h1>
        <v-list lines="one" class="pa-0">
          <v-list-item v-for="member in members" :key="member.user_id" class="px-0">
            <template #prepend><v-icon icon="mdi-account-circle-outline" aria-hidden="true" /></template>
            <v-list-item-title>
              {{ member.display_name }}<span v-if="isMe(member)" class="text-medium-emphasis"> (you)</span>
            </v-list-item-title>
            <template #append>
              <v-chip size="small" :color="member.role === 'admin' ? 'primary' : undefined" variant="tonal">
                {{ member.role === 'admin' ? 'Admin' : 'Member' }}
              </v-chip>
              <v-btn v-if="session.isAdmin" class="ml-2" size="small" variant="text"
                     :loading="roleBusy === member.user_id"
                     :disabled="member.role === 'admin' && adminCount === 1"
                     :aria-label="`${member.role === 'admin' ? 'Remove admin role from' : 'Make admin'} ${member.display_name}`"
                     @click="toggleAdmin(member)">
                {{ member.role === 'admin' ? 'Remove admin' : 'Make admin' }}
              </v-btn>
            </template>
          </v-list-item>
        </v-list>
        <p v-if="session.isAdmin && adminCount === 1" class="text-body-small text-medium-emphasis mt-2">
          The household needs at least one admin: make someone else admin before removing your own role.
        </p>
        <v-alert v-if="roleError" type="error" variant="tonal" class="mt-3" role="alert">{{ roleError }}</v-alert>
      </v-card>
    </v-col>

    <v-col cols="12">
      <v-card class="pa-5" elevation="1">
        <h2 class="text-title-large mb-1">Agreed split</h2>
        <p class="text-body-medium text-medium-emphasis mb-4">
          The share of the week's task minutes each person agreed to do. The plan keeps everyone within their
          share ± the tolerance whenever free time allows.
        </p>

        <!-- Admins: edit -->
        <v-form v-if="session.isAdmin" @submit.prevent="saveSplit">
          <PlanDiscardWarning />
          <v-row dense>
            <v-col v-for="member in members" :key="member.user_id" cols="12" sm="6">
              <v-text-field v-model.number="shares[member.user_id]" type="number" min="0" max="100"
                            :label="`${member.display_name}'s share`" suffix="%" :rules="[shareRule]"
                            :hint="`Band: ${band(asNumber(shares[member.user_id]) || 0, asNumber(tolerance) || 0)}`"
                            persistent-hint />
            </v-col>
            <v-col cols="12" sm="6">
              <v-text-field v-model.number="tolerance" type="number" min="0" max="50" label="Tolerance" prefix="±"
                            suffix="%" :rules="[toleranceRule]" hint="How far from the share still counts as fair"
                            persistent-hint />
            </v-col>
          </v-row>
          <div class="d-flex align-center flex-wrap ga-3 mt-4">
            <span aria-live="polite" :class="total === 100 ? 'text-success' : 'text-error'">
              <v-icon :icon="total === 100 ? 'mdi-check-circle-outline' : 'mdi-alert-circle-outline'" aria-hidden="true" />
              Total {{ total }} %<span v-if="total !== 100">: it must be 100 %</span>
            </span>
            <v-spacer />
            <v-btn variant="text" :disabled="!changed || splitBusy" @click="resetSplit">Undo changes</v-btn>
            <v-btn type="submit" color="primary" :disabled="!splitValid || !changed" :loading="splitBusy">
              Save split
            </v-btn>
          </div>
          <v-alert v-if="splitSaved && !changed" type="success" variant="tonal" class="mt-3" role="status">
            Split saved. It applies to the week being prepared and the next ones; a confirmed week keeps its split.
          </v-alert>
          <v-alert v-if="splitError" type="error" variant="tonal" class="mt-3" role="alert">{{ splitError }}</v-alert>
        </v-form>

        <!-- Members: read only -->
        <template v-else>
          <v-list lines="one" class="pa-0">
            <v-list-item v-for="member in members" :key="member.user_id" class="px-0">
              <v-list-item-title>{{ member.display_name }}</v-list-item-title>
              <template #append>
                <span>{{ member.share_pct }} %</span>
                <span class="text-medium-emphasis ml-3 d-none d-sm-inline">
                  band {{ band(member.share_pct, household.tolerance_pct) }}
                </span>
              </template>
            </v-list-item>
          </v-list>
          <p class="text-body-medium mt-2">Tolerance ± {{ household.tolerance_pct }} %</p>
          <p class="text-body-small text-medium-emphasis">Only an admin can change the split.</p>
        </template>
      </v-card>
    </v-col>
  </v-row>
</template>
