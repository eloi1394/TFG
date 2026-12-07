import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'

import App from './App.vue'
import router from './router'

const vuetify = createVuetify({
  components,
  directives,
  theme: {
    defaultTheme: 'light',
    // success and warning darker than Vuetify's defaults (#4CAF50, #FB8C00): 4.5:1 as text on white (NF4)
    themes: { light: { colors: { primary: '#1F4E79', secondary: '#4C7A5A', success: '#2E7D32', warning: '#9A4A00' } } },
  },
})

createApp(App).use(createPinia()).use(router).use(vuetify).mount('#app')
