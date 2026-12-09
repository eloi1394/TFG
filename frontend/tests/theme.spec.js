import { describe, expect, it } from 'vitest'
import { COLORS, MEMBER_COLORS, TASK_BG, TINTS, contrast, memberColor } from '@/theme'

// NF4: text needs 4.5:1 against what it's on; shapes that carry meaning (avatars, bars) need 3:1.
const TEXT = 4.5
const SHAPE = 3
const BACKGROUNDS = { white: COLORS.surface, background: COLORS.background }

describe('contrast()', () => {
  it('gives the known extremes', () => {
    expect(contrast('#000000', '#FFFFFF')).toBeCloseTo(21, 5)
    expect(contrast('#777777', '#777777')).toBeCloseTo(1, 5)
  })
})

describe('theme colours used as text', () => {
  for (const key of ['on-surface', 'primary', 'secondary', 'success', 'warning', 'error', 'info']) {
    for (const [bgName, bg] of Object.entries(BACKGROUNDS)) {
      it(`${key} on ${bgName} is at least ${TEXT}:1`, () => {
        expect(contrast(COLORS[key], bg)).toBeGreaterThanOrEqual(TEXT)
      })
    }
  }

  it('white text on primary buttons is at least 4.5:1', () => {
    expect(contrast('#FFFFFF', COLORS.primary)).toBeGreaterThanOrEqual(TEXT)
  })

  it('the light text on the indigo stat card is at least 4.5:1', () => {
    expect(contrast('#D6D3F5', COLORS.primary)).toBeGreaterThanOrEqual(TEXT)
  })

  for (const [state, bg] of Object.entries(TASK_BG)) {
    for (const key of ['on-surface', 'secondary', 'success', 'warning']) {
      it(`${key} on a ${state} task row is at least ${TEXT}:1`, () => {
        expect(contrast(COLORS[key], bg)).toBeGreaterThanOrEqual(TEXT)
      })
    }
  }

  it('the busy-week bar keeps its muted and warning text readable on the amber tint', () => {
    expect(contrast(COLORS.secondary, TINTS.warning.bg)).toBeGreaterThanOrEqual(TEXT)
    expect(contrast(COLORS['on-surface'], TINTS.warning.bg)).toBeGreaterThanOrEqual(TEXT)
  })

  it('the over-the-free-time cell keeps warning text readable', () => {
    expect(contrast(COLORS.warning, TINTS.warning.bg)).toBeGreaterThanOrEqual(TEXT)
  })

  for (const [name, tint] of Object.entries(TINTS)) {
    it(`text on the ${name} tint is at least ${TEXT}:1`, () => {
      expect(contrast(tint.fg, tint.bg)).toBeGreaterThanOrEqual(TEXT)
    })
  }
})

describe('member colours', () => {
  it('has six distinct colours', () => {
    expect(new Set(MEMBER_COLORS.map((c) => c.solid)).size).toBe(6)
  })

  for (const c of MEMBER_COLORS) {
    for (const [bgName, bg] of Object.entries(BACKGROUNDS)) {
      it(`${c.name} as a shape on ${bgName} is at least ${SHAPE}:1`, () => {
        expect(contrast(c.solid, bg)).toBeGreaterThanOrEqual(SHAPE)
      })
    }
    it(`${c.name}: initials on the avatar are at least ${TEXT}:1`, () => {
      expect(contrast(c.on, c.solid)).toBeGreaterThanOrEqual(TEXT)
    })
    it(`${c.name}: text on its tint is at least ${TEXT}:1`, () => {
      expect(contrast(c.fg, c.tint)).toBeGreaterThanOrEqual(TEXT)
    })
  }

  it('wraps around after six members and never fails on odd indexes', () => {
    expect(memberColor(6)).toBe(MEMBER_COLORS[0])
    expect(memberColor(-1)).toBe(MEMBER_COLORS[5])
  })
})
