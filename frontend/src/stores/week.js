import { defineStore } from 'pinia'
import { api } from '@/api'

// The household's open week (draft or confirmed), shared by every screen that needs it.
export const STATUS_LABELS = {
  draft: 'Being prepared',
  confirmed: 'Plan confirmed',
  closed: 'Closed',
}

export const useWeekStore = defineStore('week', {
  state: () => ({ current: null, loaded: false, error: null }),
  getters: {
    status: (state) => state.current?.status ?? null,
    statusLabel: (state) => (state.current ? STATUS_LABELS[state.current.status] : 'Not started'),
  },
  actions: {
    async load() {
      if (!this.loaded) await this.refresh()
    },
    // Call after anything that changes the week (later blocks: start, generate, confirm, close).
    async refresh() {
      try {
        this.current = await api.currentWeek()
        this.error = null
      } catch (error) {
        this.error = error
      } finally {
        this.loaded = true
      }
    },
  },
})
