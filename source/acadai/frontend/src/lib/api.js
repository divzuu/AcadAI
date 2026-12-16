import { supabase } from './supabase'

const BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

function describe(detail, fallback) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length) {
    // FastAPI validation errors: [{ loc, msg }, ...]
    return detail.map((d) => `${(d.loc || []).slice(1).join('.')}: ${d.msg}`).join('; ')
  }
  return fallback
}

async function request(path, { method = 'GET', body, params } = {}) {
  const {
    data: { session },
  } = await supabase.auth.getSession()
  if (!session) throw new ApiError(401, 'You are signed out. Sign in again.')

  const url = new URL(`${BASE}${path}`)
  Object.entries(params || {}).forEach(([k, v]) => v != null && url.searchParams.set(k, v))

  let res
  try {
    res = await fetch(url, {
      method,
      signal: AbortSignal.timeout(path.startsWith('/api/ai/') ? 180000 : 60000),
      headers: {
        Authorization: `Bearer ${session.access_token}`,
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch (e) {
    if (e?.name === 'TimeoutError') throw new ApiError(0, 'The server took too long to respond. Try again.')
    throw new ApiError(0, 'Cannot reach the AcadAI server. Check your connection and try again.')
  }

  if (res.status === 204) return null
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, describe(data?.detail, `Request failed (${res.status})`))
  return data
}

export const api = {
  profile: {
    get: () => request('/api/profile'),
    update: (patch) => request('/api/profile', { method: 'PATCH', body: patch }),
  },
  tasks: {
    list: (status) => request('/api/tasks', { params: { status } }),
    create: (task) => request('/api/tasks', { method: 'POST', body: task }),
    update: (id, patch) => request(`/api/tasks/${id}`, { method: 'PATCH', body: patch }),
    remove: (id) => request(`/api/tasks/${id}`, { method: 'DELETE' }),
  },
  subtasks: {
    add: (taskId, items) => request(`/api/tasks/${taskId}/subtasks`, { method: 'POST', body: { items } }),
    update: (id, patch) => request(`/api/subtasks/${id}`, { method: 'PATCH', body: patch }),
    remove: (id) => request(`/api/subtasks/${id}`, { method: 'DELETE' }),
  },
  classes: {
    list: () => request('/api/classes'),
    create: (c) => request('/api/classes', { method: 'POST', body: c }),
    update: (id, c) => request(`/api/classes/${id}`, { method: 'PATCH', body: c }),
    remove: (id) => request(`/api/classes/${id}`, { method: 'DELETE' }),
    clearSemester: (semester, yearLevel) => request(`/api/classes/semester/${semester}/${yearLevel}`, { method: 'DELETE' }),
  },
  schedule: (start, end) => request('/api/schedule', { params: { start, end } }),
  dashboard: () => request('/api/dashboard'),
  ai: {
    references: () => request('/api/ai/references'),
    recommendations: () => request('/api/ai/recommendations', { method: 'POST' }),
    chat: (message) => request('/api/ai/chat', { method: 'POST', body: { message } }),
    history: () => request('/api/ai/chat/history'),
    clearHistory: () => request('/api/ai/chat/history', { method: 'DELETE' }),
    breakdown: (taskId, save = false) =>
      request('/api/ai/breakdown', { method: 'POST', body: { task_id: taskId, save } }),
  },
}
