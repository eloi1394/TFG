import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session'
import { useWeekStore } from '@/stores/week'
import { routes } from '@/router'
import { api } from '@/api'
import { isFirstWeek, recommended, starterSet, taskBody, templateMinutes, whenText } from '@/tasks'
import TasksView from '@/views/TasksView.vue'

// U4: the Tasks page, the recommended tasks and the starter.
const ALL = [0, 1, 2, 3, 4, 5, 6]
const TEMPLATES = [
  { key: 'cooking', name: 'Cooking', duration_min: 30, frequency: 'each_day', days: ALL, pinned_user_id: null, starter: true },
  { key: 'weekly_shop', name: 'Weekly shop', duration_min: 60, frequency: 'once', days: [5, 6], pinned_user_id: null, starter: true },
  { key: 'plants', name: 'Water the plants', duration_min: 10, frequency: 'once', days: ALL, pinned_user_id: null, starter: false },
]
const ME = 'u-eloi'
const cooking = { id: 1, name: ' cooking ', duration_min: 25, frequency: 'each_day', days: ALL, pinned_user_id: ME,
  minutes_per_week: 175, copied_from_id: null }

describe('tasks.js', () => {
  it('recommends the tasks the week does not have yet, matched by name', () => {
    expect(recommended(TEMPLATES, [cooking]).map((t) => t.key)).toEqual(['weekly_shop', 'plants'])
  })

  it('takes the starter set, without what is already there', () => {
    expect(starterSet(TEMPLATES).map((t) => t.key)).toEqual(['cooking', 'weekly_shop'])
    expect(starterSet(TEMPLATES, [cooking]).map((t) => t.key)).toEqual(['weekly_shop'])
  })

  it('turns a template into a task body, never pinned', () => {
    const body = taskBody(TEMPLATES[1])
    expect(body).toEqual({ name: 'Weekly shop', duration_min: 60, frequency: 'once', days: [5, 6], pinned_user_id: null })
    body.days.push(0)
    expect(TEMPLATES[1].days).toEqual([5, 6]) // a copy
  })

  it('counts a template minutes as the server does', () => {
    expect(templateMinutes(TEMPLATES[0])).toBe(210)
    expect(templateMinutes(TEMPLATES[1])).toBe(60)
  })

  it('knows the first week: one open week and none closed', () => {
    expect(isFirstWeek([{ id: 1 }], null)).toBe(true)
    expect(isFirstWeek([{ id: 1 }], { id: 0 })).toBe(false)
    expect(isFirstWeek([{ id: 1 }, { id: 2 }], null)).toBe(false)
  })

  it('says when a task happens', () => {
    expect(whenText({ frequency: 'each_day', days: ALL })).toBe('Every day')
    expect(whenText({ frequency: 'each_day', days: [5, 6] })).toBe('Every Sat, Sun')
    expect(whenText({ frequency: 'once', days: ALL })).toBe('Once, any day')
    expect(whenText({ frequency: 'once', days: [0, 3] })).toBe('Once, on Mon, Thu')
  })
})

function mountTasks(tasks, { role = 'admin', lastClosed = null, status = 'draft' } = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  useSessionStore().household = { name: 'Home', my_role: role, members: [{ user_id: ME }] }
  const week = useWeekStore()
  const draft = { id: 7, status, start_date: '2026-12-21', plan_generated_at: null }
  Object.assign(week, { open: [draft], lastClosed, loaded: true,
    info: { 7: { setup: { members: [{ user_id: ME, display_name: 'Eloi' }] }, plan: null } } })
  vi.spyOn(week, 'load').mockResolvedValue()
  vi.spyOn(week, 'refresh').mockResolvedValue()
  const list = [...tasks]
  vi.spyOn(api, 'tasks').mockImplementation(async () => [...list])
  vi.spyOn(api, 'taskTemplates').mockResolvedValue(TEMPLATES)
  const created = vi.spyOn(api, 'createTask').mockImplementation(async (_id, body) => {
    list.push({ ...body, id: list.length + 10, minutes_per_week: templateMinutes(body), copied_from_id: null })
  })
  const router = createRouter({ history: createMemoryHistory(), routes })
  return { w: mount(TasksView, { global: { plugins: [pinia, router] } }), created }
}

describe('TasksView', () => {
  afterEach(() => vi.restoreAllMocks())

  it('offers a typical home on an empty first week, and adds the starter set', async () => {
    const { w, created } = mountTasks([])
    await flushPromises()
    expect(w.text()).toContain('Start with a typical home')
    expect(w.text()).toContain('2 common tasks, 4 h 30 min a week')
    expect(w.text()).toContain('Start from scratch')
    await w.findAll('button').find((b) => b.text() === 'Start with a typical home').trigger('click')
    await flushPromises()
    expect(created.mock.calls.map(([, body]) => body.name)).toEqual(['Cooking', 'Weekly shop'])
    expect(w.findAll('tbody tr')).toHaveLength(2)
    expect(w.text()).not.toContain('Start with a typical home')
  })

  it('does not offer the starter after the first week, nor to members', async () => {
    expect((await settle(mountTasks([], { lastClosed: { id: 3 } }).w)).text()).not.toContain('typical home')
    expect((await settle(mountTasks([], { role: 'member' }).w)).text()).not.toContain('typical home')
  })

  it('lists the tasks as a table with the total, and recommends the rest', async () => {
    const { w, created } = mountTasks([cooking])
    await flushPromises()
    expect(w.find('[data-testid="total"]').text()).toBe('1 task · 2 h 55 min in total')
    const row = w.find('tbody tr')
    expect(row.text()).toContain('Every day')
    expect(row.text()).toContain('Eloi') // pinned
    expect(row.findAll('.day-chip.on')).toHaveLength(7)
    const panel = w.find('[data-testid="recommended"]')
    expect(panel.text()).not.toContain('Cooking')
    await panel.find('button[aria-label="Add Water the plants"]').trigger('click')
    await flushPromises()
    expect(created).toHaveBeenCalledWith(7, taskBody(TEMPLATES[2]))
    expect(w.find('[data-testid="recommended"]').text()).not.toContain('Water the plants')
  })

  it('shows members the tasks without the editing tools', async () => {
    const { w } = mountTasks([cooking], { role: 'member' })
    await flushPromises()
    expect(w.find('[data-testid="recommended"]').exists()).toBe(false)
    expect(w.find('button[aria-label="Edit  cooking "]').exists()).toBe(false)
    expect(w.text()).toContain('Only an admin can change the tasks.')
  })
})

async function settle(w) {
  await flushPromises()
  return w
}
