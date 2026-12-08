import { useSessionStore } from '@/stores/session'
import { memberColor } from '@/theme'

// Each member's colour follows the order they joined the household (the order of session.household.members),
// so a person has the same colour on every page. Someone no longer in the household (e.g. in an old week's
// results) gets a stable colour from their id.
export function colorIndex(userId, members = []) {
  const i = members.findIndex((m) => m.user_id === userId)
  if (i >= 0) return i
  let hash = 0
  for (const ch of String(userId)) hash = (hash * 31 + ch.charCodeAt(0)) | 0
  return Math.abs(hash)
}

export function useMemberColors() {
  const session = useSessionStore()
  return (userId) => memberColor(colorIndex(userId, session.household?.members ?? []))
}

export const initials = (name = '') =>
  name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase() ?? '').join('') || '?'
