// The Tasks page's logic (U4), kept apart from the page so it is tested on its own.
import { DAYS } from '@/format'

const sameName = (a, b) => a.trim().toLowerCase() === b.trim().toLowerCase()

// The recommended tasks not in the week yet (matched by name), in the catalogue's order.
export function recommended(templates, tasks) {
  return templates.filter((t) => !tasks.some((task) => sameName(task.name, t.name)))
}

// "Start with a typical home": the starter set, without what the week already has.
export function starterSet(templates, tasks = []) {
  return recommended(templates.filter((t) => t.starter), tasks)
}

// A recommended task as the body of POST /weeks/{id}/tasks: added as it is, edited afterwards.
export function taskBody(template) {
  const { name, duration_min, frequency, days } = template
  return { name, duration_min, frequency, days: [...days], pinned_user_id: null }
}

// The starter is offered on the household's first week only: no week closed before, and no other open week.
export function isFirstWeek(openWeeks, lastClosed) {
  return openWeeks.length === 1 && !lastClosed
}

// "Every day", "Every Sat, Sun", "Once, any day", "Once, on Mon, Thu"
export function whenText(task) {
  const all = task.days.length === 7
  const days = task.days.map((d) => DAYS[d]).join(', ')
  if (task.frequency === 'each_day') return all ? 'Every day' : `Every ${days}`
  return all ? 'Once, any day' : `Once, on ${days}`
}

export const totalMinutes = (tasks) => tasks.reduce((sum, t) => sum + t.minutes_per_week, 0)

// minutes a recommended task adds to the week (as minutes_per_week does on the server)
export const templateMinutes = (t) => (t.frequency === 'each_day' ? t.duration_min * t.days.length : t.duration_min)
