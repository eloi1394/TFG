<script setup>
import { computed, onMounted, ref } from 'vue'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'

// Top bar and navigation are in AppShell.vue.
const session = useSessionStore()
const week = useWeekStore()
const copied = ref(false)

const household = computed(() => session.household)

onMounted(() => week.load())

async function copyCode() {
  await navigator.clipboard.writeText(household.value.join_code)
  copied.value = true
  setTimeout(() => (copied.value = false), 2000)
}
</script>

<template>
  <v-row>
    <v-col cols="12" md="7">
      <v-card class="pa-5 h-100" elevation="1">
        <h1 class="text-title-large mb-3">Members</h1>
        <v-list lines="one" class="pa-0">
          <v-list-item v-for="member in household.members" :key="member.user_id" class="px-0">
            <template #prepend><v-icon icon="mdi-account-circle-outline" aria-hidden="true" /></template>
            <v-list-item-title>{{ member.display_name }}</v-list-item-title>
            <template #append>
              <v-chip size="small" :color="member.role === 'admin' ? 'primary' : undefined" variant="tonal">
                {{ member.role === 'admin' ? 'Admin' : 'Member' }}
              </v-chip>
            </template>
          </v-list-item>
        </v-list>
      </v-card>
    </v-col>

    <v-col v-if="session.isAdmin" cols="12" md="5">
      <v-card class="pa-5 h-100" elevation="1">
        <h2 class="text-title-large mb-1">Invite someone</h2>
        <p class="text-body-medium text-medium-emphasis mb-3">Share this code with the people you live with.</p>
        <div class="d-flex align-center">
          <code class="text-title-large font-weight-bold" data-testid="join-code">{{ household.join_code }}</code>
          <v-spacer />
          <v-btn variant="tonal" size="small" @click="copyCode">{{ copied ? 'Copied' : 'Copy' }}</v-btn>
        </div>
      </v-card>
    </v-col>

    <v-col cols="12">
      <v-card class="pa-5" elevation="1">
        <div class="d-flex align-center flex-wrap ga-2">
          <h2 class="text-title-large">This week</h2>
          <v-chip v-if="week.loaded && !week.error" size="small" variant="tonal"
                  :color="week.current ? 'primary' : undefined">
            {{ week.statusLabel }}
          </v-chip>
          <v-spacer />
          <v-btn :to="{ name: 'week' }" variant="tonal" append-icon="mdi-arrow-right">Open this week</v-btn>
        </div>
      </v-card>
    </v-col>
  </v-row>
</template>
