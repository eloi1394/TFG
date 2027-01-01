import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { api } from '@/api'
import { remaining, remainingText, stepShare } from '@/split'
import FreeTimeCard from '@/components/FreeTimeCard.vue'
import SplitCard from '@/components/SplitCard.vue'

// U5: the week's free time in one table, and the split's steppers.
describe('split.js', () => {
  it('moves the other share with two members, so the total stays 100', () => {
    expect(stepShare({ a: 60, b: 40 }, ['a', 'b'], 'a', 5)).toEqual({ a: 65, b: 35 })
    expect(stepShare({ a: 100, b: 0 }, ['a', 'b'], 'a', 5)).toEqual({ a: 100, b: 0 }) // never over 100
  })

  it('leaves the others alone with more members, and says what is left', () => {
    const next = stepShare({ a: 40, b: 30, c: 30 }, ['a', 'b', 'c'], 'c', -10)
    expect(next).toEqual({ a: 40, b: 30, c: 20 })
    expect(remaining(next, ['a', 'b', 'c'])).toBe(10)
    expect(remainingText(10)).toBe('Still to assign: 10 %')
    expect(remainingText(-5)).toBe('5 % too much')
    expect(remainingText(0)).toBe('Total 100 %')
    expect(stepShare({ a: 0, b: 50, c: 50 }, ['a', 'b', 'c'], 'a', -5).a).toBe(0) // never below 0
  })
})

const ME = 'u-eloi'
function setup(role = 'admin') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.user = { id: ME, display_name: 'Eloi' }
  session.household = { name: 'Home', my_role: role, tolerance_pct: 5, members: [
    { user_id: ME, display_name: 'Eloi', share_pct: 60, role }, { user_id: 'u-gis', display_name: 'Gisela', share_pct: 40, role: 'member' },
    { user_id: 'u-ana', display_name: 'Ana', share_pct: 0, role: 'member' }] }
  const week = useWeekStore()
  Object.assign(week, { open: [{ id: 7, status: 'draft', start_date: '2027-01-04', plan_generated_at: null }], loaded: true, info: {} })
  vi.spyOn(week, 'load').mockResolvedValue()
  vi.spyOn(week, 'refresh').mockResolvedValue()
  return pinia
}

describe('FreeTimeCard', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows everyone in one table: my row to edit, the others read-only, the missing ones marked', async () => {
    const pinia = setup('member')
    vi.spyOn(api, 'myAvailability').mockResolvedValue({ free_min: [60, 60, 60, 60, 60, 0, 0], saved: true, prefilled_from: null })
    vi.spyOn(api, 'everyoneAvailability').mockResolvedValue([
      { user_id: ME, display_name: 'Eloi', free_min: [60, 60, 60, 60, 60, 0, 0] },
      { user_id: 'u-gis', display_name: 'Gisela', free_min: [30, 30, 30, 30, 30, 0, 120] },
      { user_id: 'u-ana', display_name: 'Ana', free_min: null }])
    const w = mount(FreeTimeCard, { global: { plugins: [pinia] } })
    await flushPromises()
    const rows = w.findAll('tbody tr')
    expect(rows).toHaveLength(3)
    expect(rows[0].findAll('input')).toHaveLength(7) // mine
    expect(rows[1].findAll('input')).toHaveLength(0) // Gisela's: read-only
    expect(rows[1].text()).toContain('4 h 30 min')
    expect(rows[2].text()).toContain('Not entered yet')
    expect(w.find('[data-testid="missing-free-time"]').text()).toBe('Still to enter theirs: Ana.')
  })
})

describe('SplitCard', () => {
  afterEach(() => vi.restoreAllMocks())

  it('steps a share and says what is still to assign', async () => {
    const pinia = setup('admin')
    const w = mount(SplitCard, { global: { plugins: [pinia] } })
    await w.find('button[aria-label="Eloi: 5 points less"]').trigger('click')
    expect(w.text()).toContain('Still to assign: 5 %')
    await w.find('button[aria-label="Ana: 5 points more"]').trigger('click')
    expect(w.text()).toContain('Total 100 %')
  })
})
