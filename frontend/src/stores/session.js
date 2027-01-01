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
    // Fetches the household again: members who joined, roles and the split may have changed since the page
    // loaded (the pages that show them call this when they open).
    async refreshHousehold() {
      this.household = await api.myHousehold()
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
    // U8: the household page
    async rename(name) {
      this.household = await api.renameHousehold(name)
    },
    async newJoinCode() {
      this.household = await api.newJoinCode()
    },
    async removeMember(userId) {
      this.household = await api.removeMember(userId)
      useWeekStore().refresh() // the week being prepared no longer has them
    },
    async setColor(colorIndex) {
      this.household = await api.setMyColor(colorIndex)
    },
    async setDisplayName(name) {
      this.user = await api.updateMe(name)
      await this.refreshHousehold() // the members list shows the new name
    },
    // leaving or deleting: the account stays, without a household (the setup screen)
    async leave() {
      await api.leaveHousehold()
      this.household = null
      useWeekStore().$reset()
    },
    async deleteHousehold(confirmName) {
      await api.deleteHousehold(confirmName)
      this.household = null
      useWeekStore().$reset()
    },
  },
})
