import { describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { accessRedirect, pageTitle, routes } from '@/router'
import { NAV_LINKS, isCurrent } from '@/navigation'

// U1: the pages of the sketches, the redirects of the routes before U1, and who may open what.
// Every page is open to every member (members see read only), so there are no admin-only routes to check.
const makeRouter = () => createRouter({ history: createMemoryHistory(), routes })

async function landOn(path) {
  const router = makeRouter()
  await router.push(path)
  return router.currentRoute.value
}

describe('pages', () => {
  it.each([
    ['/', 'dashboard'],
    ['/household', 'household'],
    ['/members', 'members'],
    ['/tasks', 'tasks'],
    ['/plan', 'plan'],
    ['/results', 'results'],
    ['/results/12', 'week-results'],
    ['/login', 'login'],
    ['/household/setup', 'setup'],
  ])('%s opens %s', async (path, name) => {
    expect((await landOn(path)).name).toBe(name)
  })

  it('passes the week to the results page', async () => {
    expect((await landOn('/results/12')).params.weekId).toBe('12')
  })

  it('sends unknown addresses to the dashboard', async () => {
    expect((await landOn('/nowhere/at/all')).name).toBe('dashboard')
    expect((await landOn('/results/abc')).name).toBe('dashboard')
  })
})

describe('routes before U1 redirect', () => {
  it.each([
    ['/week', 'dashboard'],
    ['/week/availability', 'members'],
    ['/week/tasks', 'tasks'],
    ['/week/plan', 'plan'],
  ])('%s → %s', async (path, name) => {
    expect((await landOn(path)).name).toBe(name)
  })

  it('keeps the query (quick fix links and "generate")', async () => {
    expect((await landOn('/week/tasks?edit=7')).query).toEqual({ edit: '7' })
    expect((await landOn('/week/plan?generate=1')).query).toEqual({ generate: '1' })
  })

  it('keeps the week of old results links', async () => {
    const route = await landOn('/weeks/5/results')
    expect(route.name).toBe('week-results')
    expect(route.params.weekId).toBe('5')
  })
})

describe('navigation', () => {
  const names = makeRouter().getRoutes().map((r) => r.name)

  it('has the sketch pages in order, then Results', () => {
    expect(NAV_LINKS.map((l) => l.name)).toEqual(['dashboard', 'household', 'members', 'tasks', 'plan', 'results'])
  })

  it('points every entry at an existing page', () => {
    for (const link of NAV_LINKS) for (const name of link.match) expect(names).toContain(name)
  })

  it('fits the phone bottom bar: at most 4 entries plus "More"', () => {
    expect(NAV_LINKS.filter((l) => l.phone).length).toBeLessThanOrEqual(4)
  })

  it('highlights Results for one week as well', () => {
    const results = NAV_LINKS.find((l) => l.name === 'results')
    expect(isCurrent(results, 'week-results')).toBe(true)
    expect(isCurrent(results, 'plan')).toBe(false)
  })
})

describe('who may open what', () => {
  const page = { name: 'tasks' }
  const loggedOut = { user: null, household: null }
  const noHousehold = { user: { id: 'u' }, household: null }
  const inHousehold = { user: { id: 'u' }, household: { id: 1 } }

  it('sends someone logged out to the login', () => {
    expect(accessRedirect(page, loggedOut)).toEqual({ name: 'login' })
    expect(accessRedirect({ name: 'login' }, loggedOut)).toBe(true)
  })

  it('sends someone without a household to the setup', () => {
    expect(accessRedirect(page, noHousehold)).toEqual({ name: 'setup' })
    expect(accessRedirect({ name: 'setup' }, noHousehold)).toBe(true)
  })

  it('lets a household member open any page, but not login or setup again', () => {
    for (const name of NAV_LINKS.map((l) => l.name)) expect(accessRedirect({ name }, inHousehold)).toBe(true)
    expect(accessRedirect({ name: 'login' }, inHousehold)).toEqual({ name: 'dashboard' })
    expect(accessRedirect({ name: 'setup' }, inHousehold)).toEqual({ name: 'dashboard' })
  })
})

describe('page titles (U9)', () => {
  const named = (list) => list.flatMap((r) => [r, ...(r.children ?? [])]).filter((r) => r.name)

  it('gives every page its own title', () => {
    const titles = named(routes).map((r) => r.meta?.title)
    expect(titles.every(Boolean)).toBe(true)
    expect(new Set(titles).size).toBe(titles.length)
  })

  it('names the app after the page', () => {
    expect(pageTitle({ meta: { title: 'Tasks' } })).toBe('Tasks · Equity tasks')
    expect(pageTitle({ meta: {} })).toBe('Equity tasks')
  })
})
