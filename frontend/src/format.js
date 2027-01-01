// Small formatting helpers shared by the plan screens.

export const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
export const DAYS_LONG = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export const hours = (min) =>
  (min >= 60 ? `${Math.floor(min / 60)} h ${min % 60 ? `${min % 60} min` : ''}`.trim() : `${min} min`)

// "Monday 30 November" from an ISO date ("2026-11-30") or date-time.
export function formatDate(iso, options = { weekday: 'long', day: 'numeric', month: 'long' }) {
  if (!iso) return ''
  const date = iso.length === 10 ? new Date(`${iso}T00:00:00`) : new Date(iso)
  return date.toLocaleDateString(undefined, options)
}

// The date of a weekday (0 = Monday) of the week starting on `startIso`, e.g. "30 Nov".
export function dayDate(startIso, day, options = { day: 'numeric', month: 'short' }) {
  const d = new Date(`${startIso}T00:00:00`)
  d.setDate(d.getDate() + day)
  return d.toLocaleDateString(undefined, options)
}

// Which weekday today is in the week starting on `startIso`: 0-6, < 0 before it starts, > 6 after it ends.
export function todayIndex(startIso) {
  const start = new Date(`${startIso}T00:00:00`)
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((today - start) / 86400000)
}

// "52.5 %", with the decimal mark of the user's language (U10: "52,5 %" in Catalan or Spanish).
const pctFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })
export const pct = (value) => `${pctFormat.format(Math.round(Number(value) * 10) / 10)} %`
