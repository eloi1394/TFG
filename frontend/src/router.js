import { createRouter, createWebHistory } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import AppShell from '@/components/AppShell.vue'
import LoginView from '@/views/LoginView.vue'
import HouseholdSetupView from '@/views/HouseholdSetupView.vue'
import DashboardView from '@/views/DashboardView.vue'
import HouseholdView from '@/views/HouseholdView.vue'
import MembersView from '@/views/MembersView.vue'
import TasksView from '@/views/TasksView.vue'
import PlanView from '@/views/PlanView.vue'
import HistoryView from '@/views/HistoryView.vue'
import WeekResultsView from '@/views/WeekResultsView.vue'

// U1: the pages of the sketches. The routes before U1 redirect, so old links and bookmarks keep working.
export const routes = [
  { path: '/login', name: 'login', component: LoginView, meta: { title: 'Log in' } },
  { path: '/household/setup', name: 'setup', component: HouseholdSetupView, meta: { title: 'Set up your household' } },
  {
    // Pages for people in a household share the navigation (AppShell).
    path: '/',
    component: AppShell,
    children: [
      { path: '', name: 'dashboard', component: DashboardView, meta: { title: 'Dashboard' } },
      { path: 'household', name: 'household', component: HouseholdView, meta: { title: 'Household' } },
      { path: 'members', name: 'members', component: MembersView, meta: { title: 'Members & free time' } },
      { path: 'tasks', name: 'tasks', component: TasksView, meta: { title: 'Tasks' } },
      { path: 'plan', name: 'plan', component: PlanView, meta: { title: 'Plan' } },
      { path: 'results', name: 'results', component: HistoryView, meta: { title: 'Results' } },
      { path: 'results/:weekId(\\d+)', name: 'week-results', component: WeekResultsView, meta: { title: 'Week results' } },
    ],
  },
  // before U1
  { path: '/week', redirect: '/' },
  { path: '/week/availability', redirect: '/members' },
  { path: '/week/tasks', redirect: (to) => ({ path: '/tasks', query: to.query }) },
  { path: '/week/plan', redirect: (to) => ({ path: '/plan', query: to.query }) },
  { path: '/weeks/:id(\\d+)/results', redirect: (to) => `/results/${to.params.id}` },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

// Logged out → login. Logged in without a household → setup. In a household → any page, but not back to
// login or setup. Returns what the router guard returns (true = go on).
export function accessRedirect(to, session) {
  if (!session.user) return to.name === 'login' ? true : { name: 'login' }
  if (!session.household) return to.name === 'setup' ? true : { name: 'setup' }
  return to.name === 'login' || to.name === 'setup' ? { name: 'dashboard' } : true
}

// U9: every page has its own title in the browser tab and for screen readers ("Tasks · Equity tasks").
export const pageTitle = (route) => (route.meta?.title ? `${route.meta.title} · Equity tasks` : 'Equity tasks')

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach(async (to) => {
  const session = useSessionStore()
  await session.load()
  return accessRedirect(to, session)
})

router.afterEach((to) => {
  document.title = pageTitle(to)
})

export default router
