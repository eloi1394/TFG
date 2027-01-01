import { defineStore } from 'pinia'
import { api } from '@/api'

// The household's open weeks, shared by every page. Since U2 the next week can be prepared (and confirmed)
// while the current one runs, so there can be several:
// - current: the week in course, the earliest open one (My tasks, ticking, closing)
// - preparing: the draft being prepared, if any (at most one)
// - selected: the week the planning pages (Tasks, free time, Plan) show; by default the one being prepared
// The week bar (U2) also needs each open week's setup and plan summary, and the last closed week.
export const STATUS_LABELS = {
  draft: 'Being prepared',
  confirmed: 'Plan confirmed',
  closed: 'Closed',
}

// The plan's numbers the week bar needs, from GET /weeks/{id}/plan.
export function summarisePlan(plan) {
  if (!plan || !['optimal', 'feasible'].includes(plan.status)) return null
  return {
    overloaded: !!plan.overloaded,
    total: plan.assignments.length,
    done: plan.assignments.filter((a) => a.done).length,
  }
}

export const useWeekStore = defineStore('week', {
  state: () => ({
    open: [], // open weeks, earliest first
    info: {}, // by week id: { setup, plan } (plan = summarisePlan() when it has one)
    selectedId: null, // chosen in the week picker; null = the default
    lastClosed: null, // the most recent closed week
    lastResults: null, // its results, while no week is open
    lastStart: null, // start date of the latest week of any status (the next one starts a week later)
    loaded: false,
    error: null,
  }),
  getters: {
    current: (state) => state.open[0] ?? null,
    preparing: (state) => state.open.find((w) => w.status === 'draft') ?? null,
    hasPreviousWeek: (state) => !!state.lastStart,
    selected() {
      return this.open.find((w) => w.id === this.selectedId) ?? this.preparing ?? this.current
    },
    // the current week's setup and plan summary (dashboard, bar)
    setup() {
      return this.info[this.current?.id]?.setup ?? null
    },
    plan() {
      return this.info[this.current?.id]?.plan ?? null
    },
    selectedSetup() {
      return this.info[this.selected?.id]?.setup ?? null
    },
    // a generated plan of the selected draft week: saving an edit there discards it (decision 5)
    hasDraftPlan() {
      return this.selected?.status === 'draft' && !!this.selected?.plan_generated_at
    },
    // audit B8: the split always applies to the week being prepared, whichever week is on screen
    preparingHasPlan() {
      return !!this.preparing?.plan_generated_at
    },
    statusLabel() {
      return this.current ? STATUS_LABELS[this.current.status] : 'Not started'
    },
  },
  actions: {
    select(weekId) {
      this.selectedId = weekId
    },
    async start(copyLastWeekTasks = false, thisWeek = false) {
      const week = await api.startWeek(copyLastWeekTasks, thisWeek)
      this.selectedId = week.id // the planning pages open on the new week
      await this.refresh()
    },
    // S6 → S9 (UC1 step 5): admins only; an overloaded plan needs acceptOverload ("Confirm anyway").
    async confirm(weekId, acceptOverload = false, revision = null) {
      await api.confirmPlan(weekId, acceptOverload, revision)
      await this.refresh()
    },
    // S12 (UC3 step 4): admins only.
    async close(weekId) {
      await api.closeWeek(weekId)
      await this.refresh()
      return weekId
    },
    async load() {
      if (!this.loaded) await this.refresh()
    },
    // Call after anything that changes a week (start, availability, tasks, generate, confirm, close).
    async refresh() {
      try {
        const weeks = await api.weeks() // newest first
        const open = weeks.filter((w) => w.status !== 'closed').sort((a, b) => a.start_date.localeCompare(b.start_date))
        const info = {}
        for (const w of open) {
          info[w.id] = {
            setup: await api.weekSetup(w.id),
            plan: w.plan_generated_at ? summarisePlan(await api.plan(w.id)) : null,
          }
        }
        this.open = open
        this.info = info
        if (!open.some((w) => w.id === this.selectedId)) this.selectedId = null
        this.lastStart = weeks[0]?.start_date ?? null
        this.lastClosed = weeks.find((w) => w.status === 'closed') ?? null
        this.lastResults = !open.length && this.lastClosed ? await api.results(this.lastClosed.id) : null
        this.error = null
      } catch (error) {
        this.error = error
      } finally {
        this.loaded = true
      }
    },
    // A task of the current week was ticked or unticked (My tasks): keeps the bar's count right.
    countTick(done) {
      const plan = this.info[this.current?.id]?.plan
      if (plan) plan.done += done ? 1 : -1
    },
  },
})
