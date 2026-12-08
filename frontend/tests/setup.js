import { config } from '@vue/test-utils'
import vuetify from '@/plugins/vuetify'

// jsdom has no ResizeObserver or matchMedia; Vuetify's layout and display code uses them.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.matchMedia ??= () => ({ matches: false, addEventListener() {}, removeEventListener() {} })

// Every mounted component gets the app's Vuetify (same theme and defaults).
config.global.plugins = [vuetify]

// jsdom has no visualViewport either; Vuetify's dialogs place themselves with it.
globalThis.visualViewport ??= Object.assign(new EventTarget(), { width: 1024, height: 768, scale: 1, offsetLeft: 0, offsetTop: 0 })
