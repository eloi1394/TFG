<script setup>
import { computed, onMounted, ref } from 'vue'
import { useSessionStore } from '@/stores/session'
import { errorMessage } from '@/api'
import MemberList from '@/components/MemberList.vue'
import PageHeader from '@/components/ui/PageHeader.vue'

// Household page (sketch 2, US4): the join code to invite people, and the members with their role. Admins
// change roles; the split is on the Members & free time page (sketch 3). U8 adds renaming the household.
const session = useSessionStore()
onMounted(() => session.refreshHousehold())
const household = computed(() => session.household)
const members = computed(() => household.value.members)
const adminCount = computed(() => members.value.filter((m) => m.role === 'admin').length)

// --- join code ---
const copied = ref(false)
async function copyCode() {
  await navigator.clipboard.writeText(household.value.join_code)
  copied.value = true
  setTimeout(() => (copied.value = false), 2000)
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
</script>

<template>
  <PageHeader title="Household">Who lives here and who can change things.</PageHeader>

  <v-row>
    <v-col cols="12" :md="session.isAdmin ? 7 : 12">
      <v-card class="pa-5 h-100">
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
          </template>
        </MemberList>
        <p v-if="session.isAdmin && adminCount === 1" class="text-body-small text-secondary mt-2">
          The household needs at least one admin: make someone else admin before removing your own role.
        </p>
        <v-alert v-if="roleError" type="error" variant="tonal" class="mt-3" role="alert">{{ roleError }}</v-alert>
      </v-card>
    </v-col>

    <v-col v-if="session.isAdmin" cols="12" md="5">
      <v-card class="pa-5 h-100">
        <h2 class="text-title-large mb-1">Invite someone</h2>
        <p class="text-body-medium text-secondary mb-3">Share this code with the people you live with.</p>
        <div class="d-flex align-center">
          <code class="join-code text-title-large font-weight-bold" data-testid="join-code">{{ household.join_code }}</code>
          <v-spacer />
          <v-btn variant="tonal" color="primary" size="small" @click="copyCode">{{ copied ? 'Copied' : 'Copy' }}</v-btn>
        </div>
      </v-card>
    </v-col>
  </v-row>
</template>

<style scoped>
.join-code {
  padding: 4px 14px;
  border-radius: 12px;
  background: #e3e0f7;
  color: rgb(var(--v-theme-primary));
  letter-spacing: 0.08em;
}
</style>
