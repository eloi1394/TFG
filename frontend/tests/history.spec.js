import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { routes } from '@/router'
import { api } from '@/api'
import HistoryView from '@/views/HistoryView.vue'
import TrendBars from '@/components/TrendBars.vue'

// U7 (US26): the list of past weeks, the streaks and the trend.
const member = (name, drift, within) => ({ user_id: name, display_name: name, completion_pct: 100, drift_pct: drift,
  within_tolerance: within })
const WEEKS = [ // newest first, as the API sends them
  { week_id: 9, start_date: '2026-12-07', overloaded: true, tasks_planned: 10, tasks_done: 5, completion_pct: 50,
    split_held: false, members: [member('Eloi', 12.5, false), member('Gisela', -12.5, false)] },
  { week_id: 8, start_date: '2026-11-30', overloaded: false, tasks_planned: 10, tasks_done: 9, completion_pct: 90,
    split_held: true, members: [member('Eloi', 1, true), member('Gisela', -1, true)] },
]
const STREAKS = { weeks_in_a_row: 2, weeks_mostly_done: 0, mostly_done_pct: 80 }

function mountHistory(history) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useSessionStore().household = { members: [{ user_id: 'Eloi' }, { user_id: 'Gisela' }] }
  vi.spyOn(api, 'history').mockResolvedValue(history)
  const router = createRouter({ history: createMemoryHistory(), routes })
  return mount(HistoryView, { global: { plugins: [pinia, router] } })
}

describe('HistoryView', () => {
  afterEach(() => vi.restoreAllMocks())

  it('says there are no results before the first week is closed', async () => {
    const w = mountHistory({ weeks: [], streaks: { weeks_in_a_row: 0, weeks_mostly_done: 0, mostly_done_pct: 80 } })
    await flushPromises()
    expect(w.text()).toContain('No results yet.')
    expect(w.text()).not.toContain('Weeks in a row')
  })

  it('lists every closed week, newest first, with its summary and a link to its results', async () => {
    const w = mountHistory({ weeks: WEEKS, streaks: STREAKS })
    await flushPromises()
    const items = w.findAll('.v-list-item')
    expect(items).toHaveLength(2)
    expect(items[0].text()).toContain('5 of 10 tasks done (50 %)')
    expect(items[0].text()).toContain('split not held')
    expect(items[0].text()).toContain('busy week')
    expect(items[0].text()).toContain('Eloi: +12.5 points')
    expect(items[0].text()).toContain('Gisela: −12.5 points')
    expect(items[1].text()).toContain('split held')
    expect(items[1].text()).toContain('Eloi: as agreed')
    expect(items[0].attributes('href')).toBe('/results/9')
  })

  it('shows the streaks and, with two weeks or more, the trend', async () => {
    const w = mountHistory({ weeks: WEEKS, streaks: STREAKS })
    await flushPromises()
    expect(w.text()).toContain('Weeks in a row')
    expect(w.text()).toContain('2 weeks')
    expect(w.text()).toContain('0 weeks')
    expect(w.text()).toContain('80 % done, in a row')
    expect(w.findComponent(TrendBars).exists()).toBe(true)
  })

  it('has no trend with a single week', async () => {
    const w = mountHistory({ weeks: WEEKS.slice(1), streaks: { ...STREAKS, weeks_in_a_row: 1 } })
    await flushPromises()
    expect(w.text()).toContain('1 week')
    expect(w.findComponent(TrendBars).exists()).toBe(false)
  })
})

describe('TrendBars', () => {
  it('draws the oldest week on the left, and says the same in a table for screen readers', () => {
    const w = mount(TrendBars, { props: { weeks: WEEKS } })
    const fills = w.findAll('.trend-fill').map((f) => f.attributes('style'))
    expect(fills).toEqual(['height: 90%;', 'height: 50%;'])
    const rows = w.findAll('tbody tr').map((r) => r.text())
    expect(rows[0]).toContain('90 %')
    expect(rows[0]).toContain('held')
    expect(rows[1]).toContain('not held')
    expect(w.find('.trend-bars').attributes('aria-hidden')).toBe('true')
  })

  it('shows at most `max` weeks, the newest ones', () => {
    const many = Array.from({ length: 10 }, (_, i) => ({ ...WEEKS[1], week_id: i, completion_pct: i * 10 }))
    const w = mount(TrendBars, { props: { weeks: many, max: 3 } })
    expect(w.findAll('.trend-fill').map((f) => f.attributes('style'))).toEqual(
      ['height: 20%;', 'height: 10%;', 'height: 0%;'])
  })
})
