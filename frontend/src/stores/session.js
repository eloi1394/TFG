import { defineStore } from 'pinia'
import { api, ApiError } from '@/api'
import { useWeekStore } from '@/stores/week'

export const useSessionStore = defineStore('session', {
  state: () => ({ user: null, household: null, loaded: false }),
  getters: {
    isAdmin: (state) => state.household?.my_role === 'admin',
  },
  actions: {
    // Runs once on page load: asks the backend who is logged in (the cookie decides).
    async load() {
      if (this.loaded) return
      await this.refresh()
      this.loaded = true
    },
    async refresh() {
      try {
        this.user = await api.me()
        this.household = await api.myHousehold()
      } catch (error) {
        if (!(error instanceof ApiError) || error.status !== 401) throw error
        this.user = null
        this.household = null
      }
    },
    async login(email, password) {
      await api.login(email, password)
      await this.refresh()
    },
    async register(email, password, displayName) {
      await api.register(email, password, displayName)
      await this.login(email, password)
    },
    async logout() {
      await api.logout()
      this.user = null
      this.household = null
      useWeekStore().$reset()
    },
    async createHousehold(name) {
      this.household = await api.createHousehold(name)
    },
    async joinHousehold(code) {
      this.household = await api.joinHousehold(code)
    },
    async setRole(userId, role) {
      this.household = await api.setRole(userId, role)
    },
    async setSplit(tolerancePct, shares) {
      this.household = await api.setSplit(tolerancePct, shares)
    },
  },
})
