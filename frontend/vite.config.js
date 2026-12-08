import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // In development the API runs separately; in production FastAPI serves everything from one origin.
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // Component tests (npm test): jsdom, with Vuetify compiled by Vite so its CSS imports work.
  test: {
    environment: 'jsdom',
    include: ['tests/**/*.spec.js'],
    setupFiles: ['tests/setup.js'],
    server: { deps: { inline: ['vuetify'] } },
  },
})
