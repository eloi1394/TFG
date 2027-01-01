<script setup>
import { computed, ref, watch } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { errorMessage } from '@/api'
import { asNumber, intRule } from '@/rules'
import { remaining, remainingText, stepShare } from '@/split'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import PlanDiscardWarning from '@/components/PlanDiscardWarning.vue'

// The agreed split (US7): each member's share of the week's task minutes and the tolerance. Admins edit, members
// only see. On the Members & free time page since U1 (sketch 3). U5: − / + steppers of 5 points; with two members
// the other share follows, so the total stays 100 %; with more, "Still to assign: 10 %" until it adds up.
const session = useSessionStore()
const week = useWeekStore()
const household = computed(() => session.household)
const members = computed(() => household.value.members)
const colorOf = useMemberColors()
const STEP = 5

// a local copy the admin edits, reset whenever the household changes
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

const order = computed(() => members.value.map((m) => m.user_id))
const total = computed(() => 100 - remaining(shares.value, order.value))
const left = computed(() => remaining(shares.value, order.value))
function step(userId, delta) {
  shares.value = stepShare(shares.value, order.value, userId, delta)
}
// typing a share with two members: the other follows too
function typed(userId, value) {
  if (value === '' || value === null) { // cleared to type a new number: wait for it
    shares.value = { ...shares.value, [userId]: '' }
    return
  }
  shares.value = stepShare({ ...shares.value, [userId]: 0 }, order.value, userId, asNumber(value) || 0)
}
const shareRule = intRule(0, 100)
const toleranceRule = intRule(0, 50)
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
  <v-card class="pa-5">
    <h2 class="text-title-large mb-1">Agreed split</h2>
    <p class="text-body-medium text-secondary mb-4">
      The share of the week's task minutes each person agreed to do. The plan keeps everyone within their
      share ± the tolerance whenever free time allows.
    </p>

    <!-- Admins: edit -->
    <v-form v-if="session.isAdmin" @submit.prevent="saveSplit">
      <PlanDiscardWarning for-preparing />
      <v-row dense>
        <v-col v-for="member in members" :key="member.user_id" cols="12" sm="6">
          <div class="d-flex align-center ga-2">
            <MemberAvatar :name="member.display_name" :color="colorOf(member.user_id)" :size="32" class="mb-5" />
            <v-btn icon="mdi-minus" size="small" variant="tonal" class="mb-5"
                   :aria-label="`${member.display_name}: ${STEP} points less`"
                   :disabled="(asNumber(shares[member.user_id]) || 0) <= 0" @click="step(member.user_id, -STEP)" />
            <v-text-field :model-value="shares[member.user_id]" type="number" min="0" max="100"
                          :label="`${member.display_name}'s share`" suffix="%" :rules="[shareRule]"
                          :hint="`Band: ${band(asNumber(shares[member.user_id]) || 0, asNumber(tolerance) || 0)}`"
                          persistent-hint class="share-field"
                          @update:model-value="(v) => typed(member.user_id, v)" />
            <v-btn icon="mdi-plus" size="small" variant="tonal" class="mb-5"
                   :aria-label="`${member.display_name}: ${STEP} points more`"
                   :disabled="(asNumber(shares[member.user_id]) || 0) >= 100" @click="step(member.user_id, STEP)" />
          </div>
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
          {{ remainingText(left) }}<span v-if="left !== 0">: the shares must add up to 100 %</span>
        </span>
        <v-spacer />
        <v-btn variant="text" :disabled="!changed || splitBusy" @click="resetSplit">Undo changes</v-btn>
        <v-btn type="submit" color="primary" variant="flat" :disabled="!splitValid || !changed" :loading="splitBusy">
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
            <span class="text-secondary ml-3 d-none d-sm-inline">
              band {{ band(member.share_pct, household.tolerance_pct) }}
            </span>
          </template>
        </v-list-item>
      </v-list>
      <p class="text-body-medium mt-2">Tolerance ± {{ household.tolerance_pct }} %</p>
      <p class="text-body-small text-secondary">Only an admin can change the split.</p>
    </template>
  </v-card>
</template>

<style scoped>
.share-field {
  min-width: 110px;
}
</style>
