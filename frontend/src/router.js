import { createRouter, createWebHistory } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import AppShell from '@/components/AppShell.vue'
import LoginView from '@/views/LoginView.vue'
import HouseholdSetupView from '@/views/HouseholdSetupView.vue'
import HomeView from '@/views/HomeView.vue'
import WeekView from '@/views/WeekView.vue'
import HouseholdView from '@/views/HouseholdView.vue'
import AvailabilityView from '@/views/AvailabilityView.vue'
import TasksView from '@/views/TasksView.vue'
import PlanView from '@/views/PlanView.vue'
import ResultsView from '@/views/ResultsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView },
    { path: '/household/setup', name: 'setup', component: HouseholdSetupView },
    {
      // Screens for people in a household share the top bar and navigation.
      path: '/',
      component: AppShell,
      children: [
        { path: '', name: 'home', component: HomeView },
        { path: 'week', name: 'week', component: WeekView },
        { path: 'week/availability', name: 'availability', component: AvailabilityView },
        { path: 'week/tasks', name: 'tasks', component: TasksView },
        { path: 'week/plan', name: 'plan', component: PlanView },
        { path: 'weeks/:id/results', name: 'results', component: ResultsView },
        { path: 'household', name: 'household', component: HouseholdView },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

// Logged out → login. Logged in without a household → setup. In a household → any app screen, but not
// back to login or setup.
router.beforeEach(async (to) => {
  const session = useSessionStore()
  await session.load()
  if (!session.user) return to.name === 'login' ? true : { name: 'login' }
  if (!session.household) return to.name === 'setup' ? true : { name: 'setup' }
  return to.name === 'login' || to.name === 'setup' ? { name: 'home' } : true
})

export default router
