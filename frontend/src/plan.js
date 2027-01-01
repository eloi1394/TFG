// The Plan page's logic (U6), kept apart from the page so it is tested on its own.
import { DAYS } from '@/format'

function dayList(days) {
  return days.length > 1 ? `${days.slice(0, -1).join(', ')} and ${days.at(-1)}` : days[0]
}

// "Gisela: 30 min over on Mon, Tue and Wed, 90 min in total"
export function overloadLines(members) {
  return members.filter((m) => m.overload_min > 0).map((m) => {
    const entries = Object.entries(m.overload_by_day).filter(([, v]) => v > 0).map(([d, v]) => [Number(d), v])
    entries.sort((a, b) => a[0] - b[0])
    const same = entries.every(([, v]) => v === entries[0][1])
    const days = same ? dayList(entries.map(([d]) => DAYS[d])) : dayList(entries.map(([d, v]) => `${DAYS[d]} (${v} min)`))
    const amount = same ? `${entries[0][1]} min over on ${days}` : `over on ${days}`
    return `${m.display_name}: ${amount}${entries.length > 1 ? `, ${m.overload_min} min in total` : ''}`
  })
}

// "Eloi: 20 min above the agreed range"
export function bandLines(members) {
  return members.filter((m) => m.band_deviation_min !== 0).map((m) => (m.band_deviation_min > 0
    ? `${m.display_name}: ${m.band_deviation_min} min above the agreed range`
    : `${m.display_name}: ${-m.band_deviation_min} min below the agreed range`))
}

// The fixes of a busy week (sketch 5.1 "Solutions")
export const OVERLOAD_FIXES = [
  'Add free time on the busy days',
  'Allow more days for some tasks',
  'Remove or shorten tasks',
  'Remove pins',
]
const SPLIT_FIXES = ['Allow more days for some tasks', 'Remove pins', 'Widen the tolerance or change the split']

// Audit B5: a busy week is either over someone's free time or only outside the agreed split; say which, and offer
// the fixes that apply.
export function busyWeek(members) {
  const overTime = members.some((m) => m.overload_min > 0)
  return overTime
    ? { headline: "A busy week: the tasks go over someone's free time.", fixes: OVERLOAD_FIXES }
    : { headline: "A busy week: the agreed split can't be kept this week.", fixes: SPLIT_FIXES }
}

// How the planner did (sketch 6 metrics): optimal = the fairest plan; feasible = the best found in the time limit
export function solveText(plan) {
  const time = plan.solve_ms == null ? '' : ` in ${plan.solve_ms < 1000 ? `${plan.solve_ms} ms` : `${(plan.solve_ms / 1000).toFixed(1)} s`}`
  if (plan.status === 'optimal') return `Fairest plan${time ? ` ·${time.replace(' in', '')}` : ''}`
  if (plan.status === 'feasible') return `The best plan found${time}; there may be a fairer one`
  return ''
}

// Minutes done vs planned per member, while the week runs (sketch 6 "Progression")
export function progressByMember(plan) {
  return plan.members.map((m) => {
    const mine = plan.assignments.filter((a) => a.user_id === m.user_id)
    const planned = mine.reduce((sum, a) => sum + a.duration_min, 0)
    const done = mine.filter((a) => a.done).reduce((sum, a) => sum + a.duration_min, 0)
    return { ...m, planned, done, value: planned ? (100 * done) / planned : 0 }
  })
}

// The donut's arcs: each member's share as a start and end angle (degrees, clockwise from the top)
export function donutArcs(shares) {
  const total = shares.reduce((sum, s) => sum + s.pct, 0) || 1
  let start = 0
  return shares.map((s) => {
    const sweep = (360 * s.pct) / total
    const arc = { ...s, start, end: start + sweep }
    start += sweep
    return arc
  })
}

// What the week still needs before generating (sketch 5), from GET /weeks/{id}/setup: the same two conditions as
// its ready_to_generate (the shares always add up to 100 %)
export function missingForPlan(setup) {
  const list = []
  if (!setup.task_count) list.push('Add the tasks of the week')
  if (setup.missing_availability.length) {
    list.push(`Free time still missing: ${setup.missing_availability.join(', ')}`)
  }
  return list
}
