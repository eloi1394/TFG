import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { nextStartDate, weekBarState } from '@/weekBar'
import { summarisePlan, useWeekStore } from '@/stores/week'
import { useSessionStore } from '@/stores/session'
import { routes } from '@/router'
import WeekBar from '@/components/WeekBar.vue'

// U2: the week bar in every state, for an admin and for a member.
const ME = 'me'
const draft = { id: 3, status: 'draft', start_date: '2026-12-14' }
const confirmed = { ...draft, status: 'confirmed' }
const member = (id, name, set) => ({ user_id: id, display_name: name, availability_set: set })
const setupWith = (members, taskCount = 4, ready = false) => ({ members, task_count: taskCount, ready_to_generate: ready })

const state = (over, isAdmin) =>
  weekBarState({ week: null, setup: null, plan: null, lastClosed: null, lastResults: null, isAdmin, myId: ME, ...over })
const ids = (bar) => bar.actions.map((a) => a.id)

describe('no open week', () => {
  it('admin: "No week planned yet" with Start the week', () => {
    const bar = state({}, true)
    expect(bar.state).toBe('none')
    expect(bar.text).toBe('No week planned yet')
    expect(ids(bar)).toEqual(['start'])
    expect(bar.note).toBe('')
  })

  it('member: no button, says an admin starts it', () => {
    const bar = state({}, false)
    expect(bar.actions).toEqual([])
    expect(bar.note).toBe('An admin starts the week')
  })
})

describe('just closed', () => {
  const closed = { lastClosed: { id: 2, start_date: '2026-12-07' }, lastResults: { completion_pct: 83.3 } }

  it('admin: last week\'s % with the results and Start the next week', () => {
    const bar = state(closed, true)
    expect(bar.state).toBe('closed')
    expect(bar.text).toBe('Last week: 83 % done')
    expect(ids(bar)).toEqual(['results', 'start'])
    expect(bar.actions[0].to).toEqual({ name: 'week-results', params: { weekId: 2 } })
    expect(bar.actions[1].label).toBe('Start the next week')
  })

  it('member: only the results', () => {
    const bar = state(closed, false)
    expect(ids(bar)).toEqual(['results'])
    expect(bar.actions[0].primary).toBe(true)
  })

  it('says it plainly when nothing was planned', () => {
    expect(state({ ...closed, lastResults: { completion_pct: null } }, true).text).toBe('Last week is closed')
  })
})

describe('being prepared', () => {
  it('names who hasn\'t entered their free time (not me: no action for a member)', () => {
    const bar = state({ week: draft, setup: setupWith([member(ME, 'Me', true), member('g', 'Gisela', false)]) }, false)
    expect(bar.state).toBe('setup')
    expect(bar.text).toBe('Being prepared · free time missing: Gisela')
    expect(bar.actions).toEqual([])
  })

  it('lists several names', () => {
    const setup = setupWith([member(ME, 'Me', true), member('a', 'Ana', false), member('b', 'Ben', false),
      member('c', 'Carla', false)])
    expect(state({ week: draft, setup }, true).text)
      .toBe('Being prepared · free time missing: Ana, Ben and Carla')
  })

  it('asks me first when my own free time is missing, for any role', () => {
    for (const isAdmin of [true, false]) {
      const bar = state({ week: draft, setup: setupWith([member(ME, 'Me', false), member('g', 'Gisela', false)]) }, isAdmin)
      expect(bar.text).toBe('Being prepared · free time missing: you and Gisela')
      expect(ids(bar)).toEqual(['free-time'])
      expect(bar.actions[0].to).toEqual({ name: 'members', hash: '#free-time' })
    }
  })

  it('no tasks: admin gets Add tasks, a member only the text', () => {
    const setup = setupWith([member(ME, 'Me', true)], 0)
    expect(state({ week: draft, setup }, true).text).toBe('Being prepared · no tasks yet')
    expect(ids(state({ week: draft, setup }, true))).toEqual(['tasks'])
    expect(ids(state({ week: draft, setup }, false))).toEqual([])
  })

  it('both missing: my free time first, then the tasks', () => {
    const bar = state({ week: draft, setup: setupWith([member(ME, 'Me', false)], 0) }, true)
    expect(bar.text).toBe('Being prepared · free time missing: you; no tasks yet')
    expect(ids(bar)).toEqual(['free-time', 'tasks'])
    expect(bar.actions.filter((a) => a.primary)).toHaveLength(1)
  })

  it('ready: admin generates, a member waits', () => {
    const setup = setupWith([member(ME, 'Me', true)], 4, true)
    const admin = state({ week: draft, setup }, true)
    expect(admin.state).toBe('ready')
    expect(admin.actions[0].to).toEqual({ name: 'plan', query: { generate: 1 } })
    expect(state({ week: draft, setup }, false).note).toBe('An admin will generate the plan')
  })
})

describe('plan generated, not confirmed', () => {
  const setup = setupWith([member(ME, 'Me', true)], 4, true)

  it('admin: Review and confirm on the Plan page (confirming stays there)', () => {
    const bar = state({ week: draft, setup, plan: { overloaded: false, done: 0, total: 9 } }, true)
    expect(bar.state).toBe('review')
    expect(bar.text).toBe('Plan ready')
    expect(bar.tone).toBe('success')
    expect(bar.actions).toEqual([{ id: 'plan', label: 'Review and confirm', to: { name: 'plan' }, primary: true,
      weekId: draft.id }])
  })

  it('says a busy week in words, not only with the colour', () => {
    const bar = state({ week: draft, setup, plan: { overloaded: true, done: 0, total: 9 } }, true)
    expect(bar.text).toBe('Plan ready · a busy week')
    expect(bar.tone).toBe('warning')
  })

  it('member: can look at it, waits for an admin', () => {
    const bar = state({ week: draft, setup, plan: { overloaded: false, done: 0, total: 9 } }, false)
    expect(bar.actions[0].label).toBe('See the plan')
    expect(bar.note).toBe('Waiting for an admin to confirm')
  })
})

describe('running', () => {
  it('admin: progress and Close week', () => {
    const bar = state({ week: confirmed, plan: { overloaded: false, done: 6, total: 10 } }, true)
    expect(bar.state).toBe('running')
    expect(bar.text).toBe('6 of 10 tasks done')
    expect(bar.progress).toEqual({ done: 6, total: 10 })
    expect(ids(bar)).toEqual(['close'])
  })

  it('member: the progress only', () => {
    expect(state({ week: confirmed, plan: { overloaded: false, done: 6, total: 10 } }, false).actions).toEqual([])
  })

  it('every task done: success', () => {
    expect(state({ week: confirmed, plan: { overloaded: false, done: 10, total: 10 } }, true).tone).toBe('success')
  })
})

describe('more than one open week', () => {
  const base = { lastClosed: null, lastResults: null, myId: ME, setup: null }
  const plan = { overloaded: false, done: 2, total: 5 }

  it('offers an admin to plan the next week from the running one', () => {
    const bar = weekBarState({ ...base, week: confirmed, plan, isAdmin: true, canStartNext: true })
    expect(bar.actions.map((a) => a.id)).toEqual(['close', 'start'])
    expect(bar.actions[1].label).toBe('Plan next week')
    expect(weekBarState({ ...base, week: confirmed, plan, isAdmin: true }).actions.map((a) => a.id)).toEqual(['close'])
  })

  it('shows a later week confirmed early as waiting, with no close', () => {
    const bar = weekBarState({ ...base, week: { ...confirmed, id: 4 }, plan, isAdmin: true, isCurrent: false })
    expect(bar.state).toBe('upcoming')
    expect(bar.text).toBe('Plan confirmed')
    expect(bar.actions).toEqual([])
  })

  it('tags the links of a week being prepared with that week', () => {
    const bar = weekBarState({ ...base, week: { ...draft, id: 9 }, plan, isAdmin: true, isCurrent: false })
    expect(bar.state).toBe('review')
    expect(bar.actions[0].weekId).toBe(9)
  })
})

describe('nextStartDate (same rule as the server)', () => {
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

  it('is today on a Monday, otherwise the coming Monday', () => {
    expect(iso(nextStartDate(new Date(2026, 11, 14)))).toBe('2026-12-14') // Monday
    expect(iso(nextStartDate(new Date(2026, 11, 8)))).toBe('2026-12-14') // Tuesday
    expect(iso(nextStartDate(new Date(2026, 11, 13)))).toBe('2026-12-14') // Sunday
  })

  it('is the Monday after the last week if that one is later', () => {
    expect(iso(nextStartDate(new Date(2026, 11, 8), '2026-12-14'))).toBe('2026-12-21')
    expect(iso(nextStartDate(new Date(2026, 11, 8), '2026-12-07'))).toBe('2026-12-14')
  })
})

describe('summarisePlan', () => {
  it('counts done tasks of a plan, and is empty without one', () => {
    const plan = { status: 'feasible', overloaded: true, assignments: [{ done: true }, { done: false }] }
    expect(summarisePlan(plan)).toEqual({ overloaded: true, total: 2, done: 1 })
    expect(summarisePlan({ status: 'infeasible', assignments: [] })).toBeNull()
    expect(summarisePlan(null)).toBeNull()
  })
})

describe('WeekBar on the page', () => {
  // a Wednesday, so starting the week under way is offered when no week is open (audit B1)
  beforeEach(() => { vi.useFakeTimers({ toFake: ['Date'] }); vi.setSystemTime(new Date(2027, 0, 6, 10)) })
  afterEach(() => vi.useRealTimers())
  // `week`: the week in course; `next`: a later open week ({ week, setup, plan })
  function setUp({ isAdmin, week, plan = null, next = null }) {
    const pinia = createPinia()
    setActivePinia(pinia)
    const session = useSessionStore()
    session.user = { id: ME, display_name: 'Me' }
    session.household = { my_role: isAdmin ? 'admin' : 'member', members: [] }
    const store = useWeekStore()
    const open = [week, next?.week].filter(Boolean)
    const info = {}
    if (week) info[week.id] = { setup: null, plan }
    if (next) info[next.week.id] = { setup: next.setup ?? null, plan: next.plan ?? null }
    Object.assign(store, { open, info, loaded: true, lastStart: '2026-12-07' })
    const router = createRouter({ history: createMemoryHistory(), routes })
    const wrapper = mount(WeekBar, { global: { plugins: [pinia, router] }, attachTo: document.body })
    return { wrapper, store, router }
  }
  const buttonByText = (text) => [...document.body.querySelectorAll('button')].find((b) => b.textContent.trim() === text)

  it('starts the week after the dialog, copying last week\'s tasks, then opens the tasks', async () => {
    const { wrapper, store, router } = setUp({ isAdmin: true, week: null })
    const start = vi.spyOn(store, 'start').mockResolvedValue()
    const push = vi.spyOn(router, 'push')
    expect(wrapper.text()).toContain('No week planned yet')
    buttonByText('Start the week').click()
    await flushPromises()
    // mid-week with no week there yet (audit B1): this week or the next, this week first
    expect(document.body.textContent).toContain('Start a week?')
    expect(document.body.textContent).toContain('This week, from Monday')
    expect(document.body.textContent).toContain("Copy last week's tasks")
    const confirm = [...document.body.querySelectorAll('.v-overlay-container button')]
      .find((b) => b.textContent.trim() === 'Start the week')
    confirm.click()
    await flushPromises()
    expect(start).toHaveBeenCalledWith(true, true)
    expect(push).toHaveBeenCalledWith({ name: 'tasks' })
    wrapper.unmount()
  })

  it('shows the reason when starting fails (another admin was faster)', async () => {
    const { wrapper, store } = setUp({ isAdmin: true, week: null })
    vi.spyOn(store, 'start').mockRejectedValue({ status: 409, detail: 'WEEK_ALREADY_OPEN' })
    vi.spyOn(store, 'refresh').mockResolvedValue()
    buttonByText('Start the week').click()
    await flushPromises()
    ;[...document.body.querySelectorAll('.v-overlay-container button')]
      .find((b) => b.textContent.trim() === 'Start the week').click()
    await flushPromises()
    expect(document.body.textContent).toContain('A week is already being prepared.')
    wrapper.unmount()
  })

  it('closes the week after the dialog, which counts the unticked tasks', async () => {
    const { wrapper, store, router } = setUp({ isAdmin: true, week: confirmed, plan: { overloaded: false, done: 6, total: 10 } })
    const close = vi.spyOn(store, 'close').mockResolvedValue(3)
    const push = vi.spyOn(router, 'push')
    buttonByText('Close week').click()
    await flushPromises()
    expect(document.body.textContent).toContain('4 tasks are still unticked')
    ;[...document.body.querySelectorAll('.v-overlay-container button')]
      .find((b) => b.textContent.trim() === 'Close week').click()
    await flushPromises()
    expect(close).toHaveBeenCalledWith(confirmed.id)
    expect(push).toHaveBeenCalledWith({ name: 'week-results', params: { weekId: 3 } })
    wrapper.unmount()
  })

  it('leaves out a link to the page you are on', async () => {
    const plan = { overloaded: false, done: 0, total: 9 }
    const { wrapper, router } = setUp({ isAdmin: true, week: { ...confirmed, status: 'draft' }, plan })
    await router.push('/tasks')
    await flushPromises()
    expect(wrapper.text()).toContain('Review and confirm')
    await router.push('/plan')
    await flushPromises()
    expect(wrapper.text()).not.toContain('Review and confirm')
    wrapper.unmount()
  })

  it('lets an admin plan the next week while this one runs', async () => {
    const { wrapper, store } = setUp({ isAdmin: true, week: confirmed, plan: { overloaded: false, done: 6, total: 10 } })
    const start = vi.spyOn(store, 'start').mockResolvedValue()
    buttonByText('Plan next week').click()
    await flushPromises()
    expect(document.body.textContent).toContain('This week keeps running.')
    expect(document.body.textContent).not.toContain('This week, from Monday') // a week runs: only the next one
    ;[...document.body.querySelectorAll('.v-overlay-container button')]
      .find((b) => b.textContent.trim() === 'Start the week').click()
    await flushPromises()
    expect(start).toHaveBeenCalledWith(true, false)
    wrapper.unmount()
  })

  it('shows the running week and the next one being prepared, each with its own step', async () => {
    const draft = { id: 9, status: 'draft', start_date: '2026-12-21', plan_generated_at: null }
    const setup = { task_count: 0, ready_to_generate: false, members: [{ user_id: ME, display_name: 'Me', availability_set: true }] }
    const { wrapper, store, router } = setUp({ isAdmin: true, week: confirmed, plan: { overloaded: false, done: 6, total: 10 },
      next: { week: draft, setup } })
    expect(wrapper.text()).toContain('6 of 10 tasks done')
    expect(wrapper.find('[data-testid="week-bar-later"]').text()).toContain('Mon 21 Dec')
    expect(wrapper.text()).toContain('Being prepared · no tasks yet')
    expect(wrapper.text()).not.toContain('Plan next week') // one is already being prepared
    ;[...document.body.querySelectorAll('a')].find((a) => a.textContent.trim() === 'Add tasks').click()
    await flushPromises()
    expect(store.selectedId).toBe(9) // the Tasks page opens on the next week
    expect(router.currentRoute.value.name).toBe('tasks')
    wrapper.unmount()
  })

  it('gives a member no buttons while the week runs, only the progress', () => {
    const { wrapper } = setUp({ isAdmin: false, week: confirmed, plan: { overloaded: false, done: 6, total: 10 } })
    expect(wrapper.text()).toContain('6 of 10 tasks done')
    expect(wrapper.findAll('button')).toHaveLength(0)
    expect(wrapper.find('[role="progressbar"]').exists()).toBe(true)
    wrapper.unmount()
  })
})


describe('starting the week under way (audit B1)', () => {
  it('offers this Monday mid-week when no week is there yet', async () => {
    const { thisWeekStart } = await import('@/weekBar')
    const wednesday = new Date(2027, 0, 6)
    expect(thisWeekStart(wednesday, null)).toEqual(new Date(2027, 0, 4))
    expect(thisWeekStart(wednesday, '2026-12-28')).toEqual(new Date(2027, 0, 4))
    expect(thisWeekStart(wednesday, '2027-01-04')).toBeNull() // that week exists
    expect(thisWeekStart(new Date(2027, 0, 4), null)).toBeNull() // a Monday: the next week starts today
  })
})
