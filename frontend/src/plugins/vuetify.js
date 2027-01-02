import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import { COLORS } from '@/theme'

// Vuetify with the direction B theme (theme.js) and component defaults, so pages get the look without
// repeating styles: flat rounded cards on the lavender background, pill buttons and chips, outlined fields.
export default createVuetify({
  components,
  directives,
  theme: {
    defaultTheme: 'light',
    themes: { light: { dark: false, colors: COLORS } },
  },
  defaults: {
    // audit (01-01): denser for desktop screens: smaller radius, compact fields, alerts and tables
    VCard: { rounded: 'lg', elevation: 0 },
    VBtn: { rounded: 'pill', class: 'text-none font-weight-semibold' },
    VChip: { rounded: 'pill' },
    VAlert: { rounded: 'lg', variant: 'tonal', density: 'compact' },
    VTextField: { variant: 'outlined', rounded: 'lg', color: 'primary', density: 'compact' },
    VSelect: { variant: 'outlined', rounded: 'lg', color: 'primary', density: 'compact' },
    VProgressLinear: { rounded: true },
    VList: { bgColor: 'transparent' },
    VTable: { class: 'bg-transparent', density: 'compact' },
    VTabs: { color: 'primary' },
  },
})
