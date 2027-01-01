// The agreed split's steppers (U5): logic kept apart from the page so it is tested on its own.

// Move one member's share by `delta` points, kept within 0-100. With two members the other one follows, so the
// total stays 100 %; with more, the rest stays as it is and the page shows what is still to assign.
// shares: { userId: pct }, order: the members' ids
export function stepShare(shares, order, userId, delta) {
  const next = { ...shares }
  next[userId] = Math.min(100, Math.max(0, (Number(next[userId]) || 0) + delta))
  if (order.length === 2) {
    const other = order.find((id) => id !== userId)
    next[other] = 100 - next[userId]
  }
  return next
}

// What is still to assign (positive) or over (negative)
export const remaining = (shares, order) => 100 - order.reduce((sum, id) => sum + (Number(shares[id]) || 0), 0)

export function remainingText(left) {
  if (left === 0) return 'Total 100 %'
  return left > 0 ? `Still to assign: ${left} %` : `${-left} % too much`
}
