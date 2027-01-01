// The only module that talks to the backend. The login cookie is httpOnly, so JavaScript never sees it.

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : `Request failed (${status})`)
    this.status = status
    this.detail = detail
  }
}

async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, { credentials: 'same-origin', ...options })
  if (response.status === 204) return null
  const contentType = response.headers.get('content-type') || ''
  const body = contentType.includes('application/json') ? await response.json() : null
  if (!response.ok) throw new ApiError(response.status, body?.detail)
  return body
}

function sendJson(method, path, data) {
  return request(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
}

const postJson = (path, data) => sendJson('POST', path, data)

export const api = {
  register: (email, password, displayName) =>
    postJson('/auth/register', { email, password, display_name: displayName }),
  login: (email, password) =>
    request('/auth/cookie/login', {
      method: 'POST',
      body: new URLSearchParams({ username: email, password }),
    }),
  logout: () => request('/auth/cookie/logout', { method: 'POST' }),
  me: () => request('/users/me'),
  myHousehold: () => request('/households/me'),
  createHousehold: (name) => postJson('/households', { name }),
  joinHousehold: (code) => postJson('/households/join', { code }),
  setRole: (userId, role) => sendJson('PATCH', `/households/me/members/${userId}`, { role }),
  // U8: the household page
  renameHousehold: (name) => sendJson('PATCH', '/households/me', { name }),
  newJoinCode: () => request('/households/me/join-code', { method: 'POST' }),
  setMyColor: (colorIndex) => sendJson('PUT', '/households/me/color', { color_index: colorIndex }),
  removeMember: (userId) => request(`/households/me/members/${userId}`, { method: 'DELETE' }),
  leaveHousehold: () => request('/households/me/leave', { method: 'POST' }),
  deleteHousehold: (confirmName) => sendJson('DELETE', '/households/me', { confirm_name: confirmName }),
  updateMe: (displayName) => sendJson('PATCH', '/users/me', { display_name: displayName }),
  setSplit: (tolerancePct, shares) =>
    sendJson('PUT', '/households/me/split', { tolerance_pct: tolerancePct, shares }),
  currentWeek: () => request('/weeks/current'),
  week: (id) => request(`/weeks/${id}`),
  weeks: () => request('/weeks'),
  startWeek: (copyLastWeekTasks = false, thisWeek = false) =>
    postJson('/weeks', { copy_last_week_tasks: copyLastWeekTasks, this_week: thisWeek }),
  tasks: (weekId) => request(`/weeks/${weekId}/tasks`),
  createTask: (weekId, task) => postJson(`/weeks/${weekId}/tasks`, task),
  updateTask: (weekId, taskId, task) => sendJson('PUT', `/weeks/${weekId}/tasks/${taskId}`, task),
  deleteTask: (weekId, taskId) => request(`/weeks/${weekId}/tasks/${taskId}`, { method: 'DELETE' }),
  taskTemplates: () => request('/task-templates'),
  plan: (weekId) => request(`/weeks/${weekId}/plan`),
  generatePlan: (weekId) => request(`/weeks/${weekId}/plan`, { method: 'POST' }),
  // revision: the plan on screen (R1), so an outdated one is never confirmed
  confirmPlan: (weekId, acceptOverload = false, revision = null) =>
    postJson(`/weeks/${weekId}/confirm`, { accept_overload: acceptOverload, revision }),
  tick: (weekId, assignmentId, done) => sendJson('PUT', `/weeks/${weekId}/assignments/${assignmentId}`, { done }),
  closeWeek: (weekId) => request(`/weeks/${weekId}/close`, { method: 'POST' }),
  results: (weekId) => request(`/weeks/${weekId}/results`),
  history: () => request('/weeks/history'),
  weekSetup: (id) => request(`/weeks/${id}/setup`),
  myAvailability: (id) => request(`/weeks/${id}/availability/me`),
  everyoneAvailability: (weekId) => request(`/weeks/${weekId}/availability`),
  saveMyAvailability: (id, freeMin) => sendJson('PUT', `/weeks/${id}/availability/me`, { free_min: freeMin }),
}

// Turns an API error into a sentence for the person using the app.
const MESSAGES = {
  LOGIN_BAD_CREDENTIALS: 'That email and password do not match.',
  REGISTER_USER_ALREADY_EXISTS: 'There is already an account with that email.',
  INVALID_JOIN_CODE: 'No household has that code. Check it and try again.',
  ALREADY_IN_HOUSEHOLD: 'You are already in a household.',
  NOT_IN_HOUSEHOLD: 'Create or join a household first.',
  ADMIN_ONLY: 'Only an admin of the household can do this.',
  MEMBER_NOT_FOUND: 'That person is not a member of your household.',
  LAST_ADMIN: 'The household needs at least one admin. Make someone else admin first.',
  ONLY_MEMBER: "You're the only member: delete the household instead of leaving it.",
  NAME_DOES_NOT_MATCH: "That isn't the household's name. Type it exactly as it is shown.",
  SHARES_MUST_ADD_UP_TO_100: 'The shares must add up to 100 %.',
  SHARES_MUST_LIST_EVERY_MEMBER: 'Someone joined or left meanwhile. Reload the page and try again.',
  WEEK_ALREADY_OPEN: 'A week is already being prepared.',
  NOT_IN_THIS_WEEK: "You're not part of this week. Reload the page.",
  AVAILABILITY_MISSING: 'Everyone has to set their free time for this week before the plan is generated.',
  NO_TASKS: "Add the week's tasks before generating the plan.",
  WEEK_CHANGED: 'Someone changed the tasks, the free time or the split while the plan was being made. Generate it again.',
  USE_LEAVE: 'To leave the household yourself, use "Leave the household".',
  MEMBER_NOT_FOUND: 'That person is no longer in the household. Reload the page.',
  THIS_WEEK_TAKEN: 'The household already has a week there. Start the next one instead.',
  PLAN_CHANGED: 'The plan changed since you opened it (it was generated again or the week was edited). Here is the current one: check it and confirm again.',
  NO_PLAN_TO_CONFIRM: 'There is no plan to confirm. Generate the plan first.',
  OVERLOAD_NOT_ACCEPTED: 'This is a busy week: the tasks go over someone\'s free time. Use "Confirm anyway" if the household accepts it.',
  NOT_YOUR_TASK: 'You can only tick your own tasks.',
  ASSIGNMENT_NOT_FOUND: 'That task is not part of this week. Reload the page.',
  TASK_NOT_FOUND: 'That task no longer exists. Reload the page.',
  PINNED_MEMBER_NOT_IN_WEEK: 'That person is not part of this week, so the task can not be pinned to them.',
  WEEK_NOT_FOUND: 'That week does not exist.',
  WEEK_NOT_DRAFT: 'This week is already confirmed, so it can no longer be edited.',
  WEEK_NOT_CONFIRMED: 'The plan of this week has not been confirmed yet.',
  WEEK_CLOSED: 'This week is closed and can no longer change.',
  WEEK_STATUS_CHANGE_NOT_ALLOWED: 'The week can not move to that step from where it is now.',
}

export function errorMessage(error) {
  if (error?.detail?.code === 'REGISTER_INVALID_PASSWORD') return error.detail.reason
  if (error?.status === 422) return 'Please check the details you entered.'
  return MESSAGES[error?.detail] || 'Something went wrong. Please try again.'
}
