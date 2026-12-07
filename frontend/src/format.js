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

export const pct = (value) => `${Number(value).toFixed(value % 1 ? 1 : 0)} %`
