<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { errorMessage } from '@/api'
import { initials, useMemberColors } from '@/memberColors'
import { MEMBER_COLORS } from '@/theme'
import MemberList from '@/components/MemberList.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import PageHeader from '@/components/ui/PageHeader.vue'

// Household page (sketch 2, US4; redesigned in U8). Left: the household's name and badge (initials on a colour
// instead of an uploaded image: no storage or moderation needed), and the members with the admin toggle. Right:
// the join code (copy, make a new one), your own name and colour, and the options (leave, delete).
const session = useSessionStore()
const router = useRouter()
const colorOf = useMemberColors()
onMounted(() => session.refreshHousehold())
const household = computed(() => session.household)
const members = computed(() => household.value?.members ?? [])
const adminCount = computed(() => members.value.filter((m) => m.role === 'admin').length)
const me = computed(() => members.value.find((m) => m.user_id === session.user?.id))

// --- name ---
const editingName = ref(false)
const newName = ref('')
const nameBusy = ref(false)
const nameError = ref('')
const nameRule = (v) => (!!v?.trim() && v.trim().length <= 60) || 'From 1 to 60 characters'
const displayNameRule = (v) => (!!v?.trim() && v.trim().length <= 50) || 'From 1 to 50 characters' // audit B9
function startRename() {
  newName.value = household.value.name
  nameError.value = ''
  editingName.value = true
}
async function saveName() {
  if (nameRule(newName.value) !== true) return
  nameBusy.value = true
  nameError.value = ''
  try {
    await session.rename(newName.value.trim())
    editingName.value = false
  } catch (e) {
    nameError.value = errorMessage(e)
  } finally {
    nameBusy.value = false
  }
}

// --- join code ---
const copied = ref(false)
const copyFailed = ref(false)
async function copyCode() {
  try {
    await navigator.clipboard.writeText(household.value.join_code)
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    // audit B11: no clipboard outside HTTPS (e.g. a local network address): select the code to copy by hand
    copyFailed.value = true
    const range = document.createRange()
    range.selectNodeContents(document.querySelector('[data-testid="join-code"]'))
    window.getSelection().removeAllRanges()
    window.getSelection().addRange(range)
  }
}
const newCodeDialog = ref(false)
const codeBusy = ref(false)
const codeError = ref('')
async function makeNewCode() {
  codeBusy.value = true
  codeError.value = ''
  try {
    await session.newJoinCode()
    newCodeDialog.value = false
  } catch (e) {
    codeError.value = errorMessage(e)
  } finally {
    codeBusy.value = false
  }
}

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

// --- removing someone (audit B12): the same rules as leaving ---
const removing = ref(null) // the member being removed (the dialog is open)
const removeBusy = ref(false)
const removeError = ref('')
function askRemove(member) {
  removeError.value = ''
  removing.value = member
}
async function removeIt() {
  removeBusy.value = true
  removeError.value = ''
  try {
    await session.removeMember(removing.value.user_id)
    removing.value = null
  } catch (e) {
    removeError.value = errorMessage(e)
  } finally {
    removeBusy.value = false
  }
}

// --- you: name and colour ---
const myName = ref(session.user?.display_name ?? '')
const profileBusy = ref(false)
const profileError = ref('')
const profileSaved = ref('')
async function saveMyName() {
  if (displayNameRule(myName.value) !== true || myName.value.trim() === session.user.display_name) return
  profileBusy.value = true
  profileError.value = ''
  try {
    await session.setDisplayName(myName.value.trim())
    profileSaved.value = 'Name saved.'
  } catch (e) {
    profileError.value = errorMessage(e)
  } finally {
    profileBusy.value = false
  }
}
async function chooseColor(index) {
  profileError.value = ''
  try {
    await session.setColor(index)
    profileSaved.value = 'Colour saved.'
  } catch (e) {
    profileError.value = errorMessage(e)
  }
}

// --- options: leave, delete ---
const leaveDialog = ref(false)
const deleteDialog = ref(false)
const confirmName = ref('')
const optionBusy = ref(false)
const optionError = ref('')
function openDelete() {
  confirmName.value = ''
  optionError.value = ''
  deleteDialog.value = true
}
async function leave() {
  optionBusy.value = true
  optionError.value = ''
  try {
    await session.leave()
    leaveDialog.value = false
    router.push({ name: 'setup' })
  } catch (e) {
    optionError.value = errorMessage(e)
  } finally {
    optionBusy.value = false
  }
}
async function deleteIt() {
  optionBusy.value = true
  optionError.value = ''
  try {
    await session.deleteHousehold(confirmName.value)
    deleteDialog.value = false
    router.push({ name: 'setup' })
  } catch (e) {
    optionError.value = errorMessage(e)
  } finally {
    optionBusy.value = false
  }
}
</script>

<template>
  <template v-if="household">
    <PageHeader title="Household">Who lives here, how to invite someone, and your own name and colour.</PageHeader>

    <v-row>
      <v-col cols="12" md="7">
        <!-- identity -->
        <v-card class="pa-5 mb-4" data-testid="identity">
          <div class="d-flex align-center ga-4 flex-wrap">
            <span class="household-badge" aria-hidden="true">{{ initials(household.name) }}</span>
            <div v-if="!editingName" class="flex-grow-1 min-w-0">
              <p class="text-body-small text-secondary">Household</p>
              <h2 class="text-headline-small font-weight-bold text-truncate">{{ household.name }}</h2>
              <p class="text-body-medium text-secondary">
                {{ members.length }} {{ members.length === 1 ? 'member' : 'members' }}
              </p>
            </div>
            <v-form v-else class="flex-grow-1 d-flex align-start ga-2 flex-wrap" @submit.prevent="saveName">
              <v-text-field v-model="newName" label="Household name" :rules="[nameRule]" counter="60" autofocus
                            class="flex-grow-1" style="min-width: 200px" />
              <v-btn type="submit" color="primary" variant="flat" :loading="nameBusy" class="mt-2">Save</v-btn>
              <v-btn variant="text" class="mt-2" @click="editingName = false">Cancel</v-btn>
            </v-form>
            <v-btn v-if="session.isAdmin && !editingName" variant="tonal" color="primary"
                   prepend-icon="mdi-pencil-outline" @click="startRename">Rename</v-btn>
          </div>
          <v-alert v-if="nameError" type="error" variant="tonal" class="mt-3" role="alert">{{ nameError }}</v-alert>
        </v-card>

        <!-- members -->
        <v-card class="pa-5">
          <h2 class="text-title-large mb-3">Members</h2>
          <MemberList :members="members" mark-me>
            <template #actions="{ member }">
              <v-btn v-if="session.isAdmin" class="ml-2" size="small" variant="text"
                     :loading="roleBusy === member.user_id"
                     :disabled="member.role === 'admin' && adminCount === 1"
                     :aria-label="`${member.role === 'admin' ? 'Remove admin role from' : 'Make admin'} ${member.display_name}`"
                     @click="toggleAdmin(member)">
                {{ member.role === 'admin' ? 'Remove admin' : 'Make admin' }}
              </v-btn>
              <v-btn v-if="session.isAdmin && member.user_id !== session.user.id" size="small" variant="text"
                     color="error" :aria-label="`Remove ${member.display_name} from the household`"
                     @click="askRemove(member)">Remove</v-btn>
            </template>
          </MemberList>
          <p v-if="session.isAdmin && adminCount === 1" class="text-body-small text-secondary mt-2">
            The household needs at least one admin: make someone else admin before removing your own role.
          </p>
          <v-alert v-if="roleError" type="error" variant="tonal" class="mt-3" role="alert">{{ roleError }}</v-alert>
        </v-card>
      </v-col>

      <v-col cols="12" md="5">
        <!-- join code -->
        <v-card v-if="session.isAdmin" class="pa-5 mb-4">
          <h2 class="text-title-large mb-1">Invite someone</h2>
          <p class="text-body-medium text-secondary mb-3">Share this code with the people you live with.</p>
          <div class="d-flex align-center ga-2">
            <code class="join-code text-title-large font-weight-bold" data-testid="join-code">{{ household.join_code }}</code>
            <v-spacer />
            <v-btn variant="tonal" color="primary" size="small" :prepend-icon="copied ? 'mdi-check' : 'mdi-content-copy'"
                   @click="copyCode">{{ copied ? 'Copied' : 'Copy' }}</v-btn>
          </div>
          <p v-if="copyFailed" class="text-body-small text-secondary mt-2" role="status">Selected: copy it with Ctrl+C.</p>
          <v-btn variant="text" color="primary" size="small" class="mt-3 px-0" prepend-icon="mdi-refresh"
                 @click="newCodeDialog = true">Make a new code</v-btn>
        </v-card>

        <!-- you -->
        <v-card class="pa-5 mb-4" data-testid="profile">
          <h2 class="text-title-large mb-3">You</h2>
          <v-form class="d-flex align-start ga-2" @submit.prevent="saveMyName">
            <v-text-field v-model="myName" label="Your name" :rules="[displayNameRule]" counter="50" class="flex-grow-1" />
            <v-btn type="submit" variant="tonal" color="primary" class="mt-2" :loading="profileBusy"
                   :disabled="myName.trim() === session.user.display_name">Save</v-btn>
          </v-form>
          <p class="text-body-medium mb-2" id="colour-label">Your colour on every page</p>
          <div class="d-flex flex-wrap ga-2" role="radiogroup" aria-labelledby="colour-label">
            <button v-for="(c, i) in MEMBER_COLORS" :key="c.name" type="button" class="swatch" role="radio"
                    :aria-checked="me?.color_index === i" :aria-label="c.name"
                    :style="{ background: c.solid }" :class="{ chosen: me?.color_index === i }"
                    @click="chooseColor(i)">
              <v-icon v-if="me?.color_index === i" icon="mdi-check" color="white" size="small" aria-hidden="true" />
            </button>
          </div>
          <p v-if="profileSaved" class="text-body-small text-success mt-3" role="status">{{ profileSaved }}</p>
          <v-alert v-if="profileError" type="error" variant="tonal" class="mt-3" role="alert">{{ profileError }}</v-alert>
        </v-card>

        <!-- options -->
        <v-card class="pa-5">
          <h2 class="text-title-large mb-3">Options</h2>
          <div class="d-flex flex-column align-start ga-2">
            <v-btn variant="text" prepend-icon="mdi-logout-variant" class="px-0" @click="optionError = ''; leaveDialog = true">
              Leave the household
            </v-btn>
            <v-btn v-if="session.isAdmin" variant="text" color="error" prepend-icon="mdi-delete-outline" class="px-0"
                   @click="openDelete">Delete the household</v-btn>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <ConfirmDialog v-model="newCodeDialog" title="Make a new join code?" confirm-label="Make a new code"
                   :busy="codeBusy" :error="codeError" @confirm="makeNewCode">
      The current code stops working. People who are already members stay.
    </ConfirmDialog>

    <ConfirmDialog :model-value="!!removing" :title="`Remove ${removing?.display_name} from the household?`"
                   confirm-label="Remove" tone="error" :busy="removeBusy" :error="removeError"
                   @update:model-value="(open) => !open && (removing = null)" @confirm="removeIt">
      Their share goes to the others. A week being prepared goes on without them; in a confirmed week their
      unticked tasks count as missed. Their account stays.
    </ConfirmDialog>

    <ConfirmDialog v-model="leaveDialog" title="Leave the household?" confirm-label="Leave" tone="error"
                   :busy="optionBusy" :error="optionError" @confirm="leave">
      <p class="mb-2">Your share of the split goes to the others, in proportion to theirs.</p>
      <p class="mb-2">A week being prepared goes on without you. A confirmed week stays as it is: your unticked
        tasks there count as missed.</p>
      <p>Your account stays; you can create or join another household.</p>
    </ConfirmDialog>

    <ConfirmDialog v-model="deleteDialog" title="Delete the household?" confirm-label="Delete for everyone"
                   tone="error" :busy="optionBusy" :error="optionError" @confirm="deleteIt">
      <p class="mb-3">
        This deletes <strong>{{ household.name }}</strong> with all its weeks, plans and results, for every member.
        It can't be undone. Everyone's account stays.
      </p>
      <v-text-field v-model="confirmName" :label="`Type ${household.name} to confirm`" autocomplete="off" />
    </ConfirmDialog>
  </template>
</template>

<style scoped>
.household-badge {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border-radius: 18px;
  background: rgb(var(--v-theme-primary));
  color: #fff;
  font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
  font-size: 1.5rem;
  font-weight: 700;
}
.min-w-0 {
  min-width: 0;
}
.join-code {
  padding: 4px 14px;
  border-radius: 12px;
  background: #e3e0f7;
  color: rgb(var(--v-theme-primary));
  letter-spacing: 0.08em;
}
.swatch {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: 0;
  border-radius: 50%;
  cursor: pointer;
}
.swatch.chosen {
  outline: 3px solid #1f1c4d;
  outline-offset: 2px;
}
</style>
