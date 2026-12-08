import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { MEMBER_COLORS } from '@/theme'
import { colorIndex, initials } from '@/memberColors'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import MemberAvatar from '@/components/ui/MemberAvatar.vue'
import MemberChip from '@/components/ui/MemberChip.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import ProgressRing from '@/components/ui/ProgressRing.vue'
import StatCard from '@/components/ui/StatCard.vue'
import TaskCard from '@/components/ui/TaskCard.vue'

const indigo = MEMBER_COLORS[0]

describe('member colour helpers', () => {
  it('takes the initials of up to two words', () => {
    expect(initials('Eloi')).toBe('E')
    expect(initials('ana maria lopez')).toBe('AM')
    expect(initials('  ')).toBe('?')
  })

  it('follows the join order, and is stable for someone who left', () => {
    const members = [{ user_id: 'a' }, { user_id: 'b' }]
    expect(colorIndex('b', members)).toBe(1)
    expect(colorIndex('gone', members)).toBe(colorIndex('gone', members))
    expect(colorIndex('gone', members)).toBeGreaterThanOrEqual(0)
  })
})

describe('MemberAvatar', () => {
  it('is hidden from screen readers next to a written name', () => {
    const w = mount(MemberAvatar, { props: { name: 'Gisela', color: indigo } })
    expect(w.text()).toBe('G')
    expect(w.attributes('aria-hidden')).toBe('true')
    expect(w.attributes('style')).toContain('background')
  })

  it('names the member when shown alone', () => {
    const w = mount(MemberAvatar, { props: { name: 'Gisela', color: indigo, label: true } })
    expect(w.attributes('role')).toBe('img')
    expect(w.attributes('aria-label')).toBe('Gisela')
  })
})

describe('MemberChip', () => {
  it('shows the name in the member colour', () => {
    const w = mount(MemberChip, { props: { name: 'Eloi', color: indigo } })
    expect(w.text()).toContain('Eloi')
    expect(w.attributes('style')).toMatch(/color/)
  })
})

describe('PageHeader', () => {
  it('renders the title as the page heading, with the optional parts', () => {
    const w = mount(PageHeader, {
      props: { title: 'Tasks', eyebrow: '30 Nov – 6 Dec' },
      slots: { default: 'Explanation', actions: '<button>Add</button>', meta: '<span>Draft</span>' },
    })
    expect(w.find('h1').text()).toBe('Tasks')
    expect(w.text()).toContain('30 Nov – 6 Dec')
    expect(w.text()).toContain('Explanation')
    expect(w.find('button').text()).toBe('Add')
    expect(w.text()).toContain('Draft')
  })

  it('leaves out what is not given', () => {
    const w = mount(PageHeader, { props: { title: 'Tasks' } })
    expect(w.findAll('p')).toHaveLength(0)
  })
})

describe('StatCard', () => {
  it('shows the label, value and hint', () => {
    const w = mount(StatCard, { props: { label: 'Tasks done', value: '15 of 18', hint: '83 %' } })
    expect(w.text()).toContain('Tasks done')
    expect(w.text()).toContain('15 of 18')
    expect(w.text()).toContain('83 %')
  })
})

describe('ProgressRing', () => {
  const fill = (w) => w.find('[data-testid="ring-fill"]').attributes('stroke-dasharray').split(' ').map(Number)

  it('is one labelled image with the rounded % in the middle', () => {
    const w = mount(ProgressRing, { props: { value: 72.4, label: '72 % of your tasks done' } })
    expect(w.attributes('role')).toBe('img')
    expect(w.attributes('aria-label')).toBe('72 % of your tasks done')
    expect(w.text()).toBe('72%')
  })

  it('fills in proportion and clamps to 0–100', () => {
    const half = fill(mount(ProgressRing, { props: { value: 50, label: 'x' } }))
    expect(half[0]).toBeCloseTo(half[1] / 2, 5)
    expect(fill(mount(ProgressRing, { props: { value: 150, label: 'x' } }))[0]).toBeCloseTo(half[1], 5)
    expect(fill(mount(ProgressRing, { props: { value: -5, label: 'x' } }))[0]).toBe(0)
    expect(fill(mount(ProgressRing, { props: { value: NaN, label: 'x' } }))[0]).toBe(0)
  })
})

describe('TaskCard', () => {
  it('labels the checkbox with the task and its minutes', () => {
    const w = mount(TaskCard, { props: { name: 'Dishes', minutes: 20 } })
    expect(w.find('label').text()).toBe('Dishes · 20 min')
  })

  it('emits the new done value when ticked', async () => {
    const w = mount(TaskCard, { props: { name: 'Dishes', minutes: 20, done: false } })
    await w.find('input[type="checkbox"]').setValue(true)
    expect(w.emitted('update:done')[0]).toEqual([true])
  })

  it('has no checkbox when not checkable', () => {
    const w = mount(TaskCard, { props: { name: 'Dishes', minutes: 20, checkable: false } })
    expect(w.find('input').exists()).toBe(false)
    expect(w.text()).toContain('Dishes')
  })
})

describe('EmptyState', () => {
  it('shows the title, the text and the next step', () => {
    const w = mount(EmptyState, {
      props: { title: 'No tasks yet' },
      slots: { default: 'Add the first one.', actions: '<button>Add a task</button>' },
    })
    expect(w.text()).toContain('No tasks yet')
    expect(w.text()).toContain('Add the first one.')
    expect(w.find('button').exists()).toBe(true)
  })
})

describe('ConfirmDialog', () => {
  const mountDialog = (props) =>
    mount(ConfirmDialog, {
      props: { modelValue: true, title: 'Close the week?', ...props },
      slots: { default: 'Unticked tasks count as missed.' },
      attachTo: document.body,
    })
  const buttons = () => [...document.body.querySelectorAll('.v-overlay-container button')]
  const byText = (text) => buttons().find((b) => b.textContent.trim() === text)

  it('asks and confirms', async () => {
    const w = mountDialog({ confirmLabel: 'Close week' })
    await w.vm.$nextTick()
    expect(document.body.textContent).toContain('Unticked tasks count as missed.')
    byText('Close week').click()
    expect(w.emitted('confirm')).toHaveLength(1)
    byText('Cancel').click()
    expect(w.emitted('update:modelValue')[0]).toEqual([false])
    w.unmount()
  })

  it('only explains, with an OK button, when the action is not possible', async () => {
    const w = mountDialog({ canConfirm: false, confirmLabel: 'Close week' })
    await w.vm.$nextTick()
    expect(byText('Close week')).toBeUndefined()
    byText('OK').click()
    expect(w.emitted('update:modelValue')[0]).toEqual([false])
    w.unmount()
  })

  it('does not close while busy and shows the error', async () => {
    const w = mountDialog({ busy: true, error: 'The week is already closed.' })
    await w.vm.$nextTick()
    expect(document.body.textContent).toContain('The week is already closed.')
    byText('Cancel').click()
    expect(w.emitted('update:modelValue')).toBeUndefined()
    w.unmount()
  })
})
