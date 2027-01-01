import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '@/router'
import { api } from '@/api'
import { useSessionStore } from '@/stores/session'
import { colorIndex } from '@/memberColors'
import { MEMBER_COLORS } from '@/theme'
import HouseholdView from '@/views/HouseholdView.vue'

// U8: the household page.
const ME = 'u-eloi'
const HOUSEHOLD = (role = 'admin') => ({ id: 1, name: 'Flat 3B', tolerance_pct: 5, my_role: role, join_code: role === 'admin' ? 'ABCD2345' : null,
  members: [{ user_id: ME, display_name: 'Eloi', role, share_pct: 60, color_index: 2 },
    { user_id: 'u-gis', display_name: 'Gisela', role: 'member', share_pct: 40, color_index: 1 }] })

async function mountPage(role = 'admin') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  session.user = { id: ME, display_name: 'Eloi' }
  session.household = HOUSEHOLD(role)
  vi.spyOn(api, 'myHousehold').mockResolvedValue(HOUSEHOLD(role))
  const router = createRouter({ history: createMemoryHistory(), routes })
  const push = vi.spyOn(router, 'push').mockResolvedValue()
  const w = mount(HouseholdView, { global: { plugins: [pinia, router] } })
  await flushPromises()
  return { w, session, push }
}
const button = (w, text) => w.findAll('button').find((b) => b.text() === text)

describe('member colours', () => {
  it('uses the colour each member chose', () => {
    expect(colorIndex('u-gis', HOUSEHOLD().members)).toBe(1)
    expect(colorIndex('b', [{ user_id: 'a' }, { user_id: 'b' }])).toBe(1) // older data: by joining order
  })

  it('has as many colours as the server accepts', () => {
    expect(MEMBER_COLORS).toHaveLength(6) // backend schemas.MEMBER_COLOR_COUNT
  })
})

describe('HouseholdView', () => {
  afterEach(() => vi.restoreAllMocks())

  it('shows the badge, the members and, to admins, the join code and the options', async () => {
    const { w } = await mountPage()
    expect(w.find('[data-testid="identity"]').text()).toContain('F3')
    expect(w.find('[data-testid="identity"]').text()).toContain('2 members')
    expect(w.find('[data-testid="join-code"]').text()).toBe('ABCD2345')
    expect(w.text()).toContain('Delete the household')
  })

  it('shows members no join code, no rename and no delete', async () => {
    const { w } = await mountPage('member')
    expect(w.find('[data-testid="join-code"]').exists()).toBe(false)
    expect(button(w, 'Rename')).toBeUndefined()
    expect(w.text()).not.toContain('Delete the household')
    expect(w.text()).toContain('Leave the household')
  })

  it('says why the only admin cannot leave, before they click', async () => {
    const { w } = await mountPage()
    expect(button(w, 'Leave the household').attributes('disabled')).toBeDefined()
    expect(w.find('[data-testid="cant-leave"]').text()).toBe('To leave, make someone else admin first.')
    const member = await mountPage('member')
    expect(button(member.w, 'Leave the household').attributes('disabled')).toBeUndefined()
    expect(member.w.find('[data-testid="cant-leave"]').exists()).toBe(false)
  })

  it('renames the household', async () => {
    const { w } = await mountPage()
    const rename = vi.spyOn(api, 'renameHousehold').mockResolvedValue({ ...HOUSEHOLD(), name: 'Casa' })
    await button(w, 'Rename').trigger('click')
    await w.find('input').setValue('  Casa ')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(rename).toHaveBeenCalledWith('Casa')
    expect(w.find('[data-testid="identity"]').text()).toContain('Casa')
  })

  it('chooses my colour', async () => {
    const { w } = await mountPage()
    const set = vi.spyOn(api, 'setMyColor').mockResolvedValue(HOUSEHOLD())
    const swatches = w.findAll('[role="radio"]')
    expect(swatches).toHaveLength(6)
    expect(swatches[2].attributes('aria-checked')).toBe('true')
    await swatches[4].trigger('click')
    await flushPromises()
    expect(set).toHaveBeenCalledWith(4)
  })

  it('leaves the household and goes to the setup screen', async () => {
    const { session, push } = await mountPage('member')
    const leave = vi.spyOn(api, 'leaveHousehold').mockResolvedValue(null)
    await session.leave()
    expect(leave).toHaveBeenCalled()
    expect(session.household).toBeNull()
    expect(push).not.toHaveBeenCalled() // the page pushes after its dialog; the store only clears the state
  })
})

describe('removing a member (audit B12)', () => {
  afterEach(() => vi.restoreAllMocks())

  it('lets an admin remove someone else, after asking', async () => {
    const { w } = await mountPage()
    const removeButtons = w.findAll('button').filter((b) => b.text() === 'Remove')
    expect(removeButtons).toHaveLength(1) // Gisela, not me
    const remove = vi.spyOn(api, 'removeMember').mockResolvedValue({ ...HOUSEHOLD(), members: [HOUSEHOLD().members[0]] })
    vi.spyOn(api, 'weeks').mockResolvedValue([])
    await removeButtons[0].trigger('click')
    await flushPromises()
    const confirm = [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Remove' && b.closest('.v-overlay'))
    confirm.click()
    await flushPromises()
    expect(remove).toHaveBeenCalledWith('u-gis')
  })

  it("doesn't show Remove to members", async () => {
    const { w } = await mountPage('member')
    expect(w.findAll('button').filter((b) => b.text() === 'Remove')).toHaveLength(0)
  })
})
