// Design tokens of direction B (FNSH/ui-upgrade-plan.md, decided 2026-12-08): calm lavender and indigo with a
// warm amber accent. One source for the Vuetify theme (plugins/vuetify.js), the shared components and the
// contrast test (tests/theme.spec.js), so they can't drift apart.

export const COLORS = {
  background: '#F4F3FB', // lavender page background
  surface: '#FFFFFF', // cards
  primary: '#2F2A7A', // indigo: buttons, the current page, headings' accents
  'on-surface': '#1F1C4D', // body text
  secondary: '#5A5687', // muted text (6.1:1 on the background)
  accent: '#F2B84B', // amber: decoration only, never text or the only sign of something (1.8:1 on white)
  // status colours, all 4.5:1 or more as text on white and on the background (NF4)
  success: '#2E7D32',
  warning: '#9A4A00',
  error: '#B00020',
  info: '#2F2A7A',
}

// Tinted backgrounds for notes and banners, with the text colour that goes on them.
export const TINTS = {
  warning: { bg: '#FDF1D8', fg: '#4D3300' },
  success: { bg: '#E6F2E7', fg: '#1E4D21' },
  primary: { bg: '#E3E0F7', fg: '#2F2A7A' },
}

// Backgrounds of a task row (TaskCard): to do, and done. Status text (success, warning) goes on both.
export const TASK_BG = { todo: '#F7F6FC', done: '#F1F7F1' }

// One colour per member, in the order they joined the household (U8 lets people choose).
// - solid: avatars, bars and other shapes; 3:1 or more on white and on the background, and its text colour
//   (on) reaches 4.5:1 on it
// - tint + fg: task blocks and chips; fg reaches 4.5:1 on tint
export const MEMBER_COLORS = [
  { name: 'indigo', solid: '#5B52D6', on: '#FFFFFF', tint: '#E3E0F7', fg: '#2F2A7A' },
  { name: 'amber', solid: '#B45309', on: '#FFFFFF', tint: '#FDF1D8', fg: '#4D3300' },
  { name: 'teal', solid: '#0F7B8A', on: '#FFFFFF', tint: '#DDF1F3', fg: '#0B4F59' },
  { name: 'orchid', solid: '#8A3FB0', on: '#FFFFFF', tint: '#F1E4F7', fg: '#5A2575' },
  { name: 'rose', solid: '#BE185D', on: '#FFFFFF', tint: '#FBE3EE', fg: '#7A0F3B' },
  { name: 'olive', solid: '#4D7C0F', on: '#FFFFFF', tint: '#E9F2DA', fg: '#314F0A' },
]

export const memberColor = (index) => MEMBER_COLORS[((index % MEMBER_COLORS.length) + MEMBER_COLORS.length) % MEMBER_COLORS.length]

export const FONTS = {
  heading: "'Space Grotesk', 'Segoe UI', system-ui, sans-serif",
  body: "Inter, 'Segoe UI', system-ui, sans-serif",
}

// WCAG 2 contrast ratio between two #RRGGBB colours (1 to 21).
export function contrast(a, b) {
  const lum = (hex) => {
    const [r, g, bl] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl
  }
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}
