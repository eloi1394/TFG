<script setup>
import { computed, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useDisplay } from 'vuetify'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { useMemberColors } from '@/memberColors'
import { NAV_LINKS, isCurrent } from '@/navigation'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import WeekBar from '@/components/WeekBar.vue'

// Frame of every page once someone is in a household (U1, decision 2026-12-08: the sketches' side menu):
// - desktop: a sidebar with the household, the pages and the user's menu
// - tablet: the same sidebar as a rail of icons
// - phone: a slim top bar (household, user's menu) and a bottom bar with the main pages; the rest under "More"
const session = useSessionStore()
const week = useWeekStore()
const route = useRoute()
const router = useRouter()
// The week bar is on every page: fetch the week again on every page change, so what others did meanwhile
// (free time entered, plan confirmed…) shows up without reloading.
watch(() => route.path, () => week.refresh(), { immediate: true })
// U9: after moving to another page, focus goes to its heading, so screen readers read where they are and the
// next Tab starts from the page, not from the menu link just used. Not on the first load (the browser's place).
watch(() => route.name, async (to, from) => {
  if (!from) return
  await nextTick()
  const target = document.querySelector('#main-content h1') ?? document.getElementById('main-content')
  if (!target) return
  if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1')
  target.focus({ preventScroll: false })
})
const { xs, mdAndUp } = useDisplay()
const colorOf = useMemberColors()
const myColor = computed(() => colorOf(session.user?.id))
const roleLabel = computed(() => (session.isAdmin ? 'Admin' : 'Member'))

const current = (link) => isCurrent(link, route.name)
const phoneLinks = NAV_LINKS.filter((l) => l.phone)
const moreLinks = NAV_LINKS.filter((l) => !l.phone)
const moreActive = computed(() => moreLinks.some(current))

async function logout() {
  await session.logout()
  router.push('/login')
}
</script>

<template>
  <!-- U9: the first thing a keyboard reaches; jumps over the menu to the page -->
  <a href="#main-content" class="skip-link">Skip to content</a>

  <!-- desktop and tablet: sidebar (a rail of icons on tablets) -->
  <v-navigation-drawer v-if="!xs" permanent :rail="!mdAndUp" :width="256" :rail-width="76" color="surface"
                       border="e">
    <div class="d-flex align-center ga-3" :class="mdAndUp ? 'px-5 py-5' : 'justify-center py-5'">
      <span class="brand-mark" aria-hidden="true"><v-icon icon="mdi-scale-balance" size="20" /></span>
      <div v-if="mdAndUp" class="min-w-0">
        <p class="text-body-small text-secondary">Equity tasks</p>
        <p class="text-title-medium font-weight-bold brand-name text-truncate">{{ session.household?.name }}</p>
      </div>
    </div>

    <nav aria-label="Main">
      <v-list nav class="px-3" role="none">
        <v-list-item v-for="link in NAV_LINKS" :key="link.name" :to="{ name: link.name }" :prepend-icon="link.icon"
                     :title="mdAndUp ? link.title : undefined" :active="current(link)"
                     :aria-current="current(link) ? 'page' : undefined"
                     :aria-label="mdAndUp ? undefined : link.title" rounded="pill" class="nav-item mb-1" />
      </v-list>
    </nav>

    <template #append>
      <v-menu location="top start">
        <template #activator="{ props }">
          <button v-bind="props" class="user-button d-flex align-center ga-3 w-100"
                  :class="mdAndUp ? 'px-5 py-4' : 'justify-center py-4'"
                  :aria-label="mdAndUp ? undefined : `Account menu, ${session.user.display_name}`">
            <MemberAvatar :name="session.user.display_name" :color="myColor" :size="36" />
            <span v-if="mdAndUp" class="text-left min-w-0">
              <span class="d-block font-weight-semibold text-truncate">{{ session.user.display_name }}</span>
              <span class="d-block text-body-small text-secondary">{{ roleLabel }}</span>
            </span>
          </button>
        </template>
        <v-list density="comfortable" bg-color="surface" min-width="200">
          <v-list-item v-if="!mdAndUp" :title="session.user.display_name" :subtitle="roleLabel" />
          <v-list-item prepend-icon="mdi-logout" title="Log out" @click="logout" />
        </v-list>
      </v-menu>
    </template>
  </v-navigation-drawer>

  <!-- phone: slim top bar -->
  <v-app-bar v-if="xs" color="surface" flat border="b" height="56">
    <div class="d-flex align-center ga-2 px-3 w-100 min-w-0">
      <span class="brand-mark" aria-hidden="true"><v-icon icon="mdi-scale-balance" size="18" /></span>
      <span class="text-title-medium font-weight-bold brand-name text-truncate">{{ session.household?.name }}</span>
      <v-spacer />
      <v-menu location="bottom end">
        <template #activator="{ props }">
          <button v-bind="props" class="user-button rounded-circle"
                  :aria-label="`Account menu, ${session.user.display_name}`">
            <MemberAvatar :name="session.user.display_name" :color="myColor" :size="34" />
          </button>
        </template>
        <v-list density="comfortable" bg-color="surface" min-width="200">
          <v-list-item :title="session.user.display_name" :subtitle="roleLabel" />
          <v-list-item prepend-icon="mdi-logout" title="Log out" @click="logout" />
        </v-list>
      </v-menu>
    </div>
  </v-app-bar>

  <!-- phone: bottom bar -->
  <v-bottom-navigation v-if="xs" grow color="primary" bg-color="surface" border="t" elevation="0" height="64"
                       tag="nav" aria-label="Main">
    <v-btn v-for="link in phoneLinks" :key="link.name" :to="{ name: link.name }" :active="current(link)"
           :aria-current="current(link) ? 'page' : undefined" class="bottom-item">
      <v-icon :icon="link.icon" aria-hidden="true" />
      <span>{{ link.short ?? link.title }}</span>
    </v-btn>
    <v-menu location="top end">
      <template #activator="{ props }">
        <v-btn v-bind="props" :active="moreActive" class="bottom-item">
          <v-icon icon="mdi-dots-horizontal" aria-hidden="true" />
          <span>More</span>
        </v-btn>
      </template>
      <v-list density="comfortable" bg-color="surface" min-width="200">
        <v-list-item v-for="link in moreLinks" :key="link.name" :to="{ name: link.name }" :prepend-icon="link.icon"
                     :title="link.title" :active="current(link)" color="primary" />
      </v-list>
    </v-menu>
  </v-bottom-navigation>

  <v-main id="main-content" class="bg-background" tabindex="-1">
    <v-container class="py-6 py-md-8 px-4 px-md-8" style="max-width: 1100px">
      <WeekBar />
      <router-view />
    </v-container>
  </v-main>
</template>

<style scoped>
.skip-link {
  position: fixed;
  top: 8px;
  left: 8px;
  z-index: 3000;
  padding: 10px 16px;
  border-radius: 10px;
  background: rgb(var(--v-theme-primary));
  color: #fff;
  font-weight: 600;
  transform: translateY(-200%);
}
.skip-link:focus {
  transform: none;
}
#main-content:focus {
  outline: none; /* focused by the skip link and page changes; not a control */
}
.brand-mark {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
.brand-name {
  font-family: 'Space Grotesk', 'Segoe UI', system-ui, sans-serif;
}
.min-w-0 {
  min-width: 0;
}
/* the current page: an indigo pill with white text (12:1), and aria-current for screen readers */
.nav-item {
  color: rgb(var(--v-theme-secondary));
  font-weight: 600;
}
.nav-item :deep(.v-list-item__prepend .v-icon) {
  opacity: 1; /* on the tablet rail the icons are all there is to read */
}
.nav-item.v-list-item--active {
  background: rgb(var(--v-theme-primary));
  color: #fff;
}
.nav-item.v-list-item--active :deep(.v-list-item__overlay) {
  opacity: 0;
}
.user-button {
  border: 0;
  border-top: 1px solid #dad7ee;
  background: none;
  cursor: pointer;
  color: inherit;
  font: inherit;
}
.v-app-bar .user-button {
  border-top: 0;
}
.user-button:hover {
  background: #f7f6fc;
}
.bottom-item {
  font-size: 0.75rem;
  text-transform: none;
  letter-spacing: 0;
  min-width: 0 !important;
}
.bottom-item:not(.v-btn--active) {
  color: rgb(var(--v-theme-secondary)) !important;
}
</style>
