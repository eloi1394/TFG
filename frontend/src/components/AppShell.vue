<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { useSessionStore } from '@/stores/session'
import { useMemberColors } from '@/memberColors'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'

// Frame of every screen once someone is in a household: a white top bar with the household, the main
// navigation as pills and the user; then the page on the lavender background. U1 adds the other pages.
const session = useSessionStore()
const router = useRouter()
const colorOf = useMemberColors()
const { xs } = useDisplay()
const myColor = computed(() => colorOf(session.user?.id))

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
  <v-app-bar color="surface" flat border="b" height="64">
    <div class="d-flex align-center ga-2 ga-sm-3 px-2 px-sm-4 w-100 shell">
      <div class="d-flex align-center ga-2 mr-2">
        <span class="brand-mark" aria-hidden="true"><v-icon icon="mdi-scale-balance" size="18" /></span>
        <span class="text-title-medium font-weight-bold brand-name d-none d-sm-inline">{{ session.household.name }}</span>
      </div>

      <nav aria-label="Main" class="d-flex ga-1 nav">
        <v-btn v-for="link in links" :key="link.title" :to="link.to" :prepend-icon="xs ? undefined : link.icon" exact
               variant="text" color="secondary" active-color="primary" class="nav-link">
          {{ link.title }}
        </v-btn>
      </nav>

      <v-spacer />
      <MemberAvatar v-if="session.user && !xs" :name="session.user.display_name" :color="myColor" :size="32" />
      <span class="text-body-medium font-weight-medium d-none d-sm-inline">{{ session.user.display_name }}</span>
      <v-btn v-if="xs" icon="mdi-logout" variant="text" color="secondary" size="small" aria-label="Log out"
             @click="logout" />
      <v-btn v-else variant="text" color="secondary" @click="logout">Log out</v-btn>
    </div>
  </v-app-bar>

  <v-main class="bg-background">
    <v-container class="py-6" style="max-width: 1040px">
      <router-view />
    </v-container>
  </v-main>
</template>

<style scoped>
.shell {
  max-width: 1200px;
  margin: 0 auto;
}
.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
.brand-name {
  font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
}
/* the current page: an indigo pill with white text (12:1), not only a colour change of the text */
.nav-link.v-btn--active {
  background: rgb(var(--v-theme-primary));
  color: #fff !important;
}
.nav-link.v-btn--active :deep(.v-btn__overlay) {
  opacity: 0;
}
@media (max-width: 599px) {
  .nav-link {
    padding: 0 10px !important;
    min-width: 0 !important;
  }
}
/* on narrow screens the navigation scrolls sideways instead of wrapping (U1 adds a bottom bar on phones) */
.nav {
  overflow-x: auto;
  min-width: 0;
}
</style>
