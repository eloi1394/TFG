import { defineStore } from 'pinia'
import { api } from '@/api'

// The household's open week (draft or confirmed), shared by every screen that needs it.
export const STATUS_LABELS = {
  draft: 'Being prepared',
  confirmed: 'Plan confirmed',
  closed: 'Closed',
}

export const useWeekStore = defineStore('week', {
  state: () => ({ current: null, setup: null, loaded: false, error: null }),
  getters: {
    // a generated plan of a draft week: saving an edit discards it (decision 5)
    hasDraftPlan: (state) => state.current?.status === 'draft' && !!state.current?.plan_generated_at,
    status: (state) => state.current?.status ?? null,
    statusLabel: (state) => (state.current ? STATUS_LABELS[state.current.status] : 'Not started'),
  },
  actions: {
    async start(copyLastWeekTasks = false) {
      await api.startWeek(copyLastWeekTasks)
      await this.refresh()
    },
    // S6 → S9 (UC1 step 5): admins only; an overloaded plan needs acceptOverload ("Confirm anyway").
    async confirm(acceptOverload = false) {
      await api.confirmPlan(this.current.id, acceptOverload)
      await this.refresh()
    },
    // S12 (UC3 step 4): admins only; afterwards there's no open week until the next one is started.
    async close() {
      const id = this.current.id
      await api.closeWeek(id)
      await this.refresh()
      return id
    },
    async load() {
      if (!this.loaded) await this.refresh()
    },
    // Call after anything that changes the week (start, availability, later: tasks, generate, confirm, close).
    async refresh() {
      try {
        this.current = await api.currentWeek()
        this.setup = this.current ? await api.weekSetup(this.current.id) : null
        this.error = null
      } catch (error) {
        this.error = error
      } finally {
        this.loaded = true
      }
    },
  },
})

