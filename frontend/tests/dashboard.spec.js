import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { greeting, householdWeek, myTaskGroups, progressOf } from '@/dashboard'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { routes } from '@/router'
import { api } from '@/api'
import RunningWeek from '@/components/RunningWeek.vue'
import HouseholdWeek from '@/components/HouseholdWeek.vue'

// U3: the dashboard's groups and the running-week page.
const ME = 'me'
const OTHER = 'gisela'
let nextId = 1
const task = (user, weekday, name, done = false, minutes = 30) =>
  ({ id: nextId++, task_id: nextId, task_name: name, duration_min: minutes, user_id: user, weekday, done })

describe('myTaskGroups', () => {
  const assignments = [
    task(ME, 0, 'Bins', false),        // earlier, not done -> pending
    task(ME, 1, 'Dishes', true),       // earlier, done
    task(ME, 2, 'Cooking', false),     // today
    task(ME, 2, 'Bathroom', true),     // today, done
    task(ME, 5, 'Weekly shop', false), // later
    task(OTHER, 0, 'Laundry', false),  // not mine
  ]

  it('splits my tasks into today, pending, later and done earlier', () => {
    const g = myTaskGroups(assignments, ME, 2)
    const names = (list) => list.map((a) => a.task_name)
    expect(names(g.today)).toEqual(['Bathroom', 'Cooking']) // by name within a day
    expect(names(g.pending)).toEqual(['Bins'])
    expect(names(g.later)).toEqual(['Weekly shop'])
    expect(names(g.earlierDone)).toEqual(['Dishes'])
  })

  it('before the week starts everything is later; after it ends nothing is', () => {
    expect(myTaskGroups(assignments, ME, -1).later).toHaveLength(5)
    const after = myTaskGroups(assignments, ME, 9)
    expect(after.later).toHaveLength(0)
    expect(after.today).toHaveLength(0)
    expect(after.pending.map((a) => a.task_name)).toEqual(['Bins', 'Cooking', 'Weekly shop'])
  })
})

describe('progressOf', () => {
  it('counts minutes and tasks done, and a rounded %', () => {
    const p = progressOf([task(ME, 0, 'A', true, 20), task(ME, 1, 'B', false, 40), task(ME, 2, 'C', true, 30)])
    expect(p).toEqual({ doneMin: 50, plannedMin: 90, done: 2, total: 3, pct: 56 })
  })

  it('is 0 % with nothing planned', () => {
    expect(progressOf([]).pct).toBe(0)
  })
})

describe('householdWeek', () => {
  const plan = {
    members: [{ user_id: OTHER, display_name: 'Gisela' }, { user_id: ME, display_name: 'Eloi' }],
    assignments: [task(OTHER, 0, 'Laundry'), task(ME, 0, 'Bins', true), task(ME, 3, 'Cooking')],
  }

  it('puts me first, with seven days and my progress', () => {
    const rows = householdWeek(plan, ME)
    expect(rows.map((r) => r.member.display_name)).toEqual(['Eloi', 'Gisela'])
    expect(rows[0].isMe).toBe(true)
    expect(rows[0].days).toHaveLength(7)
    expect(rows[0].days[3].map((a) => a.task_name)).toEqual(['Cooking'])
    expect(rows[0].progress).toMatchObject({ done: 1, total: 2 })
  })

  it('"Only me" keeps just my row', () => {
    expect(householdWeek(plan, ME, 'me').map((r) => r.member.display_name)).toEqual(['Eloi'])
  })
})

describe('greeting', () => {
  it('follows the time of day', () => {
    expect(greeting(8)).toBe('Good morning')
    expect(greeting(15)).toBe('Good afternoon')
    expect(greeting(21)).toBe('Good evening')
    expect(greeting(2)).toBe('Good evening')
  })
})

// --- on the page

// The ISO date `days` days from today (local time), so "today" is a known weekday of the test week.
function isoFromToday(days) {
  const d = new Date()
  d.setDate(d.getDate() + days)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function mountRunningWeek(assignments, { lastClosed = null } = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.user = { id: ME, display_name: 'Eloi' }
  session.household = { name: 'Home', my_role: 'member', members: [{ user_id: ME }, { user_id: OTHER }] }
  const week = useWeekStore()
  const current = { id: 7, status: 'confirmed', start_date: isoFromToday(-2) } // today is Wednesday (2)
  Object.assign(week, { open: [current], info: { 7: { setup: null, plan: { done: 0, total: 0 } } }, loaded: true, lastClosed })
  const plan = {
    members: [
      { user_id: ME, display_name: 'Eloi', share_pct: 60, free_min: [], overload_by_day: {} },
      { user_id: OTHER, display_name: 'Gisela', share_pct: 40, free_min: [], overload_by_day: {} },
    ],
    assignments,
  }
  vi.spyOn(api, 'plan').mockResolvedValue(plan)
  vi.spyOn(api, 'history').mockResolvedValue({ weeks: [{ completion_pct: 83 }], streaks: { weeks_in_a_row: 3 } })
  const router = createRouter({ history: createMemoryHistory(), routes })
  return mount(RunningWeek, { global: { plugins: [pinia, router] } })
}

const checkboxLabels = (wrapper) => wrapper.findAll('input[type="checkbox"]').map((i) => {
  const id = i.attributes('id')
  return wrapper.find(`label[for="${id}"]`).text()
})

describe('RunningWeek', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows today, then what is not done from earlier days, each with one checkbox', async () => {
    const w = mountRunningWeek([
      task(ME, 2, 'Cooking'), task(ME, 0, 'Bins'), task(ME, 5, 'Weekly shop'), task(OTHER, 2, 'Laundry'),
    ])
    await flushPromises()
    expect(w.text()).toContain('Today, Wednesday')
    expect(w.find('[data-testid="pending"]').text()).toContain('Bins')
    expect(w.text()).toContain('Later this week')
    // my three tasks have a checkbox each; Gisela's has none, and the household week adds none
    expect(checkboxLabels(w)).toEqual(['Cooking · 30 min', 'Bins · 30 min', 'Weekly shop · 30 min'])
    expect(w.text()).toContain('Laundry') // in the household week, read-only
  })

  it('ticks a task and updates the week bar count', async () => {
    const cooking = task(ME, 2, 'Cooking')
    const w = mountRunningWeek([cooking])
    await flushPromises()
    const tick = vi.spyOn(api, 'tick').mockResolvedValue({ ...cooking, done: true })
    const week = useWeekStore()
    await w.find('input[type="checkbox"]').setValue(true)
    await flushPromises()
    expect(tick).toHaveBeenCalledWith(7, cooking.id, true)
    expect(week.info[7].plan.done).toBe(1)
    expect(w.text()).toContain('done by you')
    // U9: screen readers hear it
    expect(w.find('[data-testid="tick-announcement"]').text()).toBe('Cooking marked done')
    expect(w.find('[data-testid="tick-announcement"]').attributes('aria-live')).toBe('polite')
  })

  it('has no pending card when everything earlier is done, and links last week', async () => {
    const w = mountRunningWeek([task(ME, 0, 'Bins', true), task(ME, 2, 'Cooking')], { lastClosed: { id: 3 } })
    await flushPromises()
    expect(w.find('[data-testid="pending"]').exists()).toBe(false)
    expect(w.text()).toContain('Done earlier this week (1)')
    expect(w.text()).toContain('83 % of the tasks done.')
    expect(w.text()).toContain('3 weeks in a row.')
    expect(w.text()).not.toContain('Later this week') // only the folded "done earlier" list
  })
})

describe('HouseholdWeek', () => {
  it('marks today and switches to only my row', async () => {
    const plan = {
      members: [{ user_id: ME, display_name: 'Eloi' }, { user_id: OTHER, display_name: 'Gisela' }],
      assignments: [task(ME, 1, 'Bins'), task(OTHER, 1, 'Laundry', true)],
    }
    const pinia = createPinia()
    setActivePinia(pinia)
    useSessionStore().household = { members: [] }
    const w = mount(HouseholdWeek, {
      props: { plan, myId: ME, startDate: '2026-12-14', today: 1 },
      global: { plugins: [pinia] },
    })
    expect(w.find('th[aria-current="date"]').text()).toContain('Tue')
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(w.find('[aria-label="done"]').exists()).toBe(true)
    await w.findAll('button').find((b) => b.text() === 'Only me').trigger('click')
    expect(w.findAll('tbody tr')).toHaveLength(1)
    expect(w.text()).not.toContain('Laundry')
  })
})

describe('formatting for the user (U10)', () => {
  it('writes percentages with at most one decimal', async () => {
    const { pct } = await import('@/format')
    expect(pct(52.46)).toBe('52.5 %')
    expect(pct(40)).toBe('40 %')
  })
})
