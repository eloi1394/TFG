// The main navigation (U1, sketches 0 and 1): the sketch's pages in its order, plus Results (CA2 requires it).
// `phone: true` entries go in the phone's bottom bar; the others are under "More".
// `match` lists the route names that count as this page (for the highlighted entry).
export const NAV_LINKS = [
  { title: 'Dashboard', name: 'dashboard', icon: 'mdi-view-dashboard-outline', phone: true, match: ['dashboard'] },
  { title: 'Household', name: 'household', icon: 'mdi-home-outline', phone: false, match: ['household'] },
  { title: 'Members & free time', short: 'Members', name: 'members', icon: 'mdi-account-clock-outline', phone: true,
    match: ['members'] },
  { title: 'Tasks', name: 'tasks', icon: 'mdi-format-list-checks', phone: true, match: ['tasks'] },
  { title: 'Plan', name: 'plan', icon: 'mdi-calendar-check-outline', phone: true, match: ['plan'] },
  { title: 'Results', name: 'results', icon: 'mdi-chart-donut', phone: false, match: ['results', 'week-results'] },
]

export const isCurrent = (link, routeName) => link.match.includes(routeName)
