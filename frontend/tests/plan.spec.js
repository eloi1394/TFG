import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '@/router'
import { useSessionStore } from '@/stores/session'
import { bandLines, donutArcs, missingForPlan, overloadLines, progressByMember, solveText } from '@/plan'
import GenerateSummary from '@/components/GenerateSummary.vue'
import ShareDonut from '@/components/ShareDonut.vue'

// U6: the Plan page's logic, the summary before generating (sketch 5) and the donut.
const member = (name, extra = {}) => ({ user_id: name, display_name: name, overload_min: 0, overload_by_day: {},
  band_deviation_min: 0, ...extra })

describe('plan.js', () => {
  it('says who is over their free time and when', () => {
    const lines = overloadLines([
      member('Gisela', { overload_min: 90, overload_by_day: { 0: 30, 1: 30, 2: 30 } }),
      member('Eloi', { overload_min: 50, overload_by_day: { 5: 20, 6: 30 } }),
      member('Ana'),
    ])
    expect(lines).toEqual([
      'Gisela: 30 min over on Mon, Tue and Wed, 90 min in total',
      'Eloi: over on Sat (20 min) and Sun (30 min), 50 min in total',
    ])
  })

  it('says who is outside the agreed range', () => {
    expect(bandLines([member('Eloi', { band_deviation_min: 20 }), member('Gisela', { band_deviation_min: -20 }),
      member('Ana')])).toEqual(['Eloi: 20 min above the agreed range', 'Gisela: 20 min below the agreed range'])
  })

  it('says how the planner did', () => {
    expect(solveText({ status: 'optimal', solve_ms: 240 })).toBe('Fairest plan · 240 ms')
    expect(solveText({ status: 'feasible', solve_ms: 10000 })).toBe('The best plan found in 10.0 s; there may be a fairer one')
    expect(solveText({ status: 'infeasible', solve_ms: 5 })).toBe('')
  })

  it('counts the minutes done per member', () => {
    const plan = { members: [member('Eloi'), member('Gisela')], assignments: [
      { user_id: 'Eloi', duration_min: 30, done: true }, { user_id: 'Eloi', duration_min: 30, done: false },
    ] }
    expect(progressByMember(plan).map((m) => [m.done, m.planned, m.value])).toEqual([[30, 60, 50], [0, 0, 0]])
  })

  it('turns the shares into arcs of the donut', () => {
    expect(donutArcs([{ pct: 60 }, { pct: 40 }]).map((a) => [a.start, a.end])).toEqual([[0, 216], [216, 360]])
  })

  it('lists what is missing before generating, as the server decides it', () => {
    expect(missingForPlan({ task_count: 0, missing_availability: ['Gisela', 'Eloi'] })).toEqual([
      'Add the tasks of the week', 'Free time still missing: Gisela, Eloi'])
    expect(missingForPlan({ task_count: 3, missing_availability: [] })).toEqual([])
  })
})

const SETUP = {
  tolerance_pct: 5, task_count: 7, task_min: 420, free_min: 600, likely_overloaded: false, ready_to_generate: true,
  missing_availability: [],
  members: [
    { user_id: 'Eloi', display_name: 'Eloi', share_pct: 60, availability_set: true, free_min: 360 },
    { user_id: 'Gisela', display_name: 'Gisela', share_pct: 40, availability_set: true, free_min: 240 },
  ],
}
const TASKS = ['Cooking', 'Dishes', 'Laundry', 'Shop', 'Bins', 'Bathroom', 'Plants'].map((name, i) => (
  { id: i, name, minutes_per_week: 60 }))

function mountSummary(props) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useSessionStore().household = { members: [{ user_id: 'Eloi' }, { user_id: 'Gisela' }] }
  const router = createRouter({ history: createMemoryHistory(), routes })
  return mount(GenerateSummary, { props: { setup: SETUP, tasks: TASKS, ...props }, global: { plugins: [pinia, router] } })
}

describe('GenerateSummary', () => {
  it('summarises the tasks, the free time and the split, and offers Generate to admins', async () => {
    const w = mountSummary({ canGenerate: true })
    expect(w.find('[data-testid="summary-tasks"]').text()).toContain('7 tasks · 7 h')
    expect(w.find('[data-testid="summary-tasks"]').text()).toContain('and 2 more')
    expect(w.find('[data-testid="summary-time"]').text()).toContain('Gisela')
    expect(w.find('[data-testid="summary-time"]').text()).toContain('4 h')
    expect(w.find('[data-testid="summary-split"] svg').attributes('aria-label')).toBe('Agreed split: Eloi 60 %, Gisela 40 %')
    const generate = w.findAll('button').find((b) => b.text() === 'Generate plan')
    await generate.trigger('click')
    expect(w.emitted('generate')).toHaveLength(1)
  })

  it('says what is missing instead of offering Generate', () => {
    const setup = { ...SETUP, ready_to_generate: false, missing_availability: ['Gisela'],
      members: [SETUP.members[0], { ...SETUP.members[1], availability_set: false, free_min: 0 }] }
    const w = mountSummary({ setup, canGenerate: true })
    expect(w.find('[data-testid="missing"]').text()).toBe('Free time still missing: Gisela')
    expect(w.find('[data-testid="summary-time"]').text()).toContain('not entered')
    expect(w.findAll('button').some((b) => b.text() === 'Generate plan')).toBe(false)
  })

  it('warns before generating an overloaded week, and members only read', () => {
    const w = mountSummary({ setup: { ...SETUP, likely_overloaded: true, free_min: 300 }, canGenerate: false })
    expect(w.text()).toContain('expect a busy')
    expect(w.text()).toContain('An admin generates the plan.')
  })
})

describe('ShareDonut', () => {
  const color = { solid: '#5b52d6', tint: '#e3e0f7', fg: '#1f1c4d' }
  it('draws one arc per member with a share, and names the split', () => {
    const w = mount(ShareDonut, { props: { shares: [
      { key: 'a', label: 'Eloi', pct: 100, color }, { key: 'b', label: 'Gisela', pct: 0, color }] } })
    expect(w.findAll('[data-testid="donut-arc"]')).toHaveLength(1)
    expect(w.find('svg').attributes('role')).toBe('img')
    expect(w.text()).toContain('Gisela0 %')
  })
})

describe('outdated plans (R1)', () => {
  it('confirms the plan on screen by its revision', async () => {
    const { vi } = await import('vitest')
    const { api } = await import('@/api')
    const { useWeekStore } = await import('@/stores/week')
    setActivePinia(createPinia())
    const send = vi.spyOn(api, 'confirmPlan').mockResolvedValue({})
    vi.spyOn(api, 'weeks').mockResolvedValue([])
    await useWeekStore().confirm(7, true, 12).catch(() => {})
    expect(send).toHaveBeenCalledWith(7, true, 12)
    vi.restoreAllMocks()
  })

  it('explains why an outdated plan was not saved or confirmed', async () => {
    const { ApiError, errorMessage } = await import('@/api')
    expect(errorMessage(new ApiError(409, 'PLAN_CHANGED'))).toContain('check it and confirm again')
    expect(errorMessage(new ApiError(409, 'WEEK_CHANGED'))).toContain('Generate it again')
  })
})

describe('PlanGrid (audit: members as rows, days as columns)', () => {
  it('puts each member on a row and marks a day over their free time in words', async () => {
    const PlanGrid = (await import('@/components/PlanGrid.vue')).default
    const plan = {
      members: [
        { user_id: 'e', display_name: 'Eloi', free_min: [60, 60, 60, 60, 60, 60, 60], overload_by_day: {} },
        { user_id: 'g', display_name: 'Gisela', free_min: [30, 30, 30, 30, 30, 30, 30], overload_by_day: { 0: 15 } },
      ],
      assignments: [
        { task_id: 1, user_id: 'g', weekday: 0, task_name: 'Cooking', duration_min: 45, done: false },
        { task_id: 2, user_id: 'e', weekday: 1, task_name: 'Dishes', duration_min: 15, done: true },
      ],
    }
    setActivePinia(createPinia())
    const w = mount(PlanGrid, { props: { plan } })
    const rows = w.findAll('tbody tr')
    expect(rows.map((r) => r.find('th').text())).toEqual(['EEloi', 'GGisela']) // initials avatar + name
    expect(w.findAll('thead th').map((t) => t.text()).slice(1)).toEqual(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'])
    const giselaMonday = rows[1].findAll('td')[0]
    expect(giselaMonday.text()).toContain('Cooking')
    expect(giselaMonday.text()).toContain('45 / 30 min (15 over)')
    expect(rows[0].findAll('td')[1].find('[aria-label="done"]').exists()).toBe(true)
  })
})
