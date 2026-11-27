<script setup>
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'

// Frame of every screen once someone is in a household: top bar, main navigation, then the page.
const session = useSessionStore()
const router = useRouter()

// Each later block adds its screens here.
const links = [
  { title: 'Home', to: { name: 'home' }, icon: 'mdi-home-outline' },
  { title: 'This week', to: { name: 'week' }, icon: 'mdi-calendar-week' },
  { title: 'Household', to: { name: 'household' }, icon: 'mdi-account-group-outline' },
]

async function logout() {
  await session.logout()
  router.push('/login')
}
</script>

<template>
  <v-app-bar color="primary" density="comfortable">
    <v-app-bar-title>{{ session.household.name }}</v-app-bar-title>
    <span class="text-body-medium mr-3 d-none d-sm-inline">{{ session.user.display_name }}</span>
    <v-btn variant="text" @click="logout">Log out</v-btn>
    <template #extension>
      <nav aria-label="Main" class="d-flex px-2 ga-1">
        <v-btn v-for="link in links" :key="link.title" :to="link.to" :prepend-icon="link.icon"
               variant="text" exact>
          {{ link.title }}
        </v-btn>
      </nav>
    </template>
  </v-app-bar>

  <v-main class="bg-grey-lighten-4">
    <v-container style="max-width: 900px">
      <router-view />
    </v-container>
  </v-main>
</template>
