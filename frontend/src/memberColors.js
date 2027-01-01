import { useSessionStore } from '@/stores/session'
import { memberColor } from '@/theme'

// Each member's colour: the one they chose (U8, member.color_index, which the server fills in by order of joining
// for those who haven't chosen), so a person has the same colour on every page. Someone no longer in the
// household (e.g. in an old week's results) gets a stable colour from their id.
export function colorIndex(userId, members = []) {
  const i = members.findIndex((m) => m.user_id === userId)
  if (i >= 0) return members[i].color_index ?? i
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
