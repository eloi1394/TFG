// What the dashboard (U3, sketch 1) shows while a week runs, from the week's plan (GET /weeks/{id}/plan).
// Plain functions, so the grouping is tested without the page (tests/dashboard.spec.js).

// My tasks of the week in the dashboard's groups. `today` is the weekday index of today in the week
// (0-6; < 0 before the week starts, > 6 after it ends: format.todayIndex).
// - today: today's tasks, done or not
// - pending: tasks of earlier days that aren't ticked ("not done yet"); they can still be ticked until the week
//   is closed (the current rule; F1 / F2 may change it)
// - later: tasks of the days after today
// - earlierDone: tasks of earlier days already ticked
// Each group is in weekday order, then by name.
export function myTaskGroups(assignments, myId, today) {
  const mine = assignments
    .filter((a) => a.user_id === myId)
    .sort((a, b) => a.weekday - b.weekday || a.task_name.localeCompare(b.task_name))
  return {
    today: mine.filter((a) => a.weekday === today),
    pending: mine.filter((a) => a.weekday < today && !a.done),
    later: mine.filter((a) => a.weekday > today),
    earlierDone: mine.filter((a) => a.weekday < today && a.done),
  }
}

// Minutes and tasks done of a list of assignments: { doneMin, plannedMin, done, total, pct }.
export function progressOf(assignments) {
  const done = assignments.filter((a) => a.done)
  const doneMin = done.reduce((sum, a) => sum + a.duration_min, 0)
  const plannedMin = assignments.reduce((sum, a) => sum + a.duration_min, 0)
  return {
    doneMin,
    plannedMin,
    done: done.length,
    total: assignments.length,
    pct: plannedMin ? Math.round((100 * doneMin) / plannedMin) : 0,
  }
}

// The household week: one row per member shown (everyone, or only me), seven day cells with their tasks.
// `show` is 'all' or 'me'. Members keep the plan's order; with 'all' I come first.
export function householdWeek(plan, myId, show = 'all') {
  const members = [...plan.members].sort((a, b) => (b.user_id === myId) - (a.user_id === myId))
  return members
    .filter((m) => show === 'all' || m.user_id === myId)
    .map((m) => {
      const tasks = plan.assignments.filter((a) => a.user_id === m.user_id)
      return {
        member: m,
        isMe: m.user_id === myId,
        days: [0, 1, 2, 3, 4, 5, 6].map((d) =>
          tasks.filter((a) => a.weekday === d).sort((a, b) => a.task_name.localeCompare(b.task_name))),
        progress: progressOf(tasks),
      }
    })
}

// "Good morning" / "Good afternoon" / "Good evening" by the hour (0-23).
export function greeting(hour) {
  if (hour < 5 || hour >= 20) return 'Good evening'
  if (hour < 12) return 'Good morning'
  return 'Good afternoon'
}
