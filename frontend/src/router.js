import { createRouter, createWebHistory } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import LoginView from '@/views/LoginView.vue'
import HouseholdSetupView from '@/views/HouseholdSetupView.vue'
import HomeView from '@/views/HomeView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView },
    { path: '/household/setup', name: 'setup', component: HouseholdSetupView },
    { path: '/', name: 'home', component: HomeView },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

// Sends each person to the one page that fits where they are: logged out, no household, or ready.
router.beforeEach(async (to) => {
  const session = useSessionStore()
  await session.load()
  const target = !session.user ? 'login' : !session.household ? 'setup' : 'home'
  return to.name === target ? true : { name: target }
})

export default router
