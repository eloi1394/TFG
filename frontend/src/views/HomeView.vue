<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const router = useRouter()
const copied = ref(false)

const household = computed(() => session.household)

// Screens of section 2.2 that are built during implementation (CA3).
const upcoming = [
  { title: 'My free time', icon: 'mdi-clock-outline' },
  { title: 'Week tasks', icon: 'mdi-format-list-checks' },
  { title: 'Plan', icon: 'mdi-calendar-week' },
  { title: 'My tasks', icon: 'mdi-checkbox-marked-outline' },
  { title: 'Results', icon: 'mdi-chart-box-outline' },
  { title: 'History', icon: 'mdi-history' },
]

async function copyCode() {
  await navigator.clipboard.writeText(household.value.join_code)
  copied.value = true
  setTimeout(() => (copied.value = false), 2000)
}

async function logout() {
  await session.logout()
  router.push('/login')
}
</script>

<template>
  <template v-if="household && session.user">
  <v-app-bar color="primary" density="comfortable">
    <v-app-bar-title>{{ household.name }}</v-app-bar-title>
    <span class="text-body-medium mr-3 d-none d-sm-inline">{{ session.user.display_name }}</span>
    <v-btn variant="text" @click="logout">Log out</v-btn>
  </v-app-bar>

  <v-main class="bg-grey-lighten-4">
    <v-container style="max-width: 900px">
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
            <h2 class="text-title-large mb-1">Your week</h2>
            <p class="text-body-medium text-medium-emphasis mb-3">Coming next: these screens are part of the implementation phase.</p>
            <v-row dense>
              <v-col v-for="item in upcoming" :key="item.title" cols="6" sm="4">
                <v-btn block variant="outlined" disabled :prepend-icon="item.icon">{{ item.title }}</v-btn>
              </v-col>
            </v-row>
          </v-card>
        </v-col>
      </v-row>
    </v-container>
  </v-main>
  </template>
</template>
