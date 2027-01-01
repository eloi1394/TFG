// What the week bar (U2) says and offers, from the week store and the person's role. A plain function, so every
// state × role is tested without the page (tests/weekBar.spec.js).
//
// Called once per open week (the week in course, then each later one; `isCurrent` tells which), or once with
// week = null when none is open. Returns { state, text, tone, progress, actions, note }:
// - state: none | closed | setup | ready | review | running | upcoming (a later week, already confirmed)
// - tone: neutral | warning | success (the bar's icon and colour; the text always says the same in words)
// - progress: { done, total } while the week runs
// - actions: [{ id, label, to?, primary, weekId? }]; `id` start / close open a dialog, the others are links;
//   `weekId` is the week the link is about (the planning pages switch to it)
// - note: what a member who can't act reads instead (no greyed-out buttons)

const listNames = (names) =>
  names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names.at(-1)}` : names[0]

export function weekBarState({ week, setup, plan, lastClosed, lastResults, isAdmin, myId, isCurrent = true,
  canStartNext = false }) {
  // no open week: just closed, or nothing yet
  if (!week) {
    const start = isAdmin
      ? [{ id: 'start', label: lastClosed ? 'Start the next week' : 'Start the week', primary: true }]
      : []
    if (lastClosed) {
      const pct = lastResults?.completion_pct
      return {
        state: 'closed',
        text: pct === null || pct === undefined ? 'Last week is closed' : `Last week: ${Math.round(pct)} % done`,
        tone: 'neutral',
        actions: [
          { id: 'results', label: 'See the results', to: { name: 'week-results', params: { weekId: lastClosed.id } },
            primary: !isAdmin },
          ...start,
        ],
        note: isAdmin ? '' : 'An admin starts the next week',
      }
    }
    return {
      state: 'none',
      text: 'No week planned yet',
      tone: 'neutral',
      actions: start,
      note: isAdmin ? '' : 'An admin starts the week',
    }
  }

  const withWeek = (bar) => ({ ...bar, actions: bar.actions.map((x) => (x.to ? { ...x, weekId: week.id } : x)) })

  if (week.status === 'draft') return withWeek(draftState({ week, setup, plan, isAdmin, myId }))

  // a later week confirmed early: nothing to do until it starts
  const next = canStartNext ? [{ id: 'start', label: 'Plan next week', primary: false }] : []
  if (!isCurrent) {
    return { state: 'upcoming', text: 'Plan confirmed', tone: 'success', actions: next, note: '' }
  }

  // confirmed: the week runs
  const progress = { done: plan?.done ?? 0, total: plan?.total ?? 0 }
  const actions = [...(isAdmin ? [{ id: 'close', label: 'Close week', primary: false }] : []), ...next]
  return {
    state: 'running',
    text: `${progress.done} of ${progress.total} tasks done`,
    tone: progress.total && progress.done === progress.total ? 'success' : 'neutral',
    progress,
    actions,
    note: '',
  }
}

function draftState({ setup, plan, isAdmin, myId }) {
  // a generated plan waits for an admin
  if (plan) {
    return {
      state: 'review',
      text: plan.overloaded ? 'Plan ready · a busy week' : 'Plan ready',
      tone: plan.overloaded ? 'warning' : 'success',
      actions: [{ id: 'plan', label: isAdmin ? 'Review and confirm' : 'See the plan', to: { name: 'plan' },
        primary: isAdmin }],
      note: isAdmin ? '' : 'Waiting for an admin to confirm',
    }
  }
  if (setup?.ready_to_generate) {
    return {
      state: 'ready',
      text: 'Being prepared · ready to generate the plan',
      tone: 'neutral',
      actions: isAdmin
        ? [{ id: 'generate', label: 'Generate plan', to: { name: 'plan', query: { generate: 1 } }, primary: true }]
        : [],
      note: isAdmin ? '' : 'An admin will generate the plan',
    }
  }
  // setup incomplete: the first thing missing, and the step that fixes it when this person can take it
  const missing = (setup?.members ?? []).filter((m) => !m.availability_set)
  const meMissing = missing.some((m) => m.user_id === myId)
  const others = missing.filter((m) => m.user_id !== myId).map((m) => m.display_name)
  let reason
  let actions = []
  // audit B7: one wording for one person or several, including "you"
  if (meMissing || others.length) reason = `free time missing: ${listNames(meMissing ? ['you', ...others] : others)}`
  if (meMissing) {
    actions = [{ id: 'free-time', label: 'Set my free time', to: { name: 'members', hash: '#free-time' }, primary: true }]
  }
  if (setup && !setup.task_count) {
    reason = reason ? `${reason}; no tasks yet` : 'no tasks yet'
    if (isAdmin) actions = [...actions, { id: 'tasks', label: 'Add tasks', to: { name: 'tasks' }, primary: !actions.length }]
  }
  return {
    state: 'setup',
    text: `Being prepared · ${reason ?? 'loading'}`,
    tone: 'neutral',
    actions,
    note: '',
  }
}

// The Monday the next week will start on: the coming Monday (today if it's Monday), or the Monday after the
// last week if that one is later. The same rule as the server (services/weeks.py, start_week).
// Audit B1: the Monday of the week under way, if it can still be started (today isn't Monday, and no week of the
// household starts on or after it); otherwise null. Lets a household that sets up mid-week start at once.
export function thisWeekStart(today = new Date(), lastStartIso = null) {
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  if (d.getDay() === 1) return null // a Monday: the next week starts today anyway
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7))
  if (lastStartIso && new Date(`${lastStartIso}T00:00:00`) >= d) return null
  return d
}

export function nextStartDate(today = new Date(), lastStartIso = null) {
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  d.setDate(d.getDate() + ((8 - d.getDay()) % 7)) // getDay: Sunday 0, Monday 1
  if (lastStartIso) {
    const last = new Date(`${lastStartIso}T00:00:00`)
    if (d <= last) {
      d.setTime(last.getTime())
      d.setDate(d.getDate() + 7)
    }
  }
  return d
}
