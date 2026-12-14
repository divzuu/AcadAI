// Date/time helpers. Everything is computed in the student's profile timezone,
// which is the same timezone the backend uses for conflict and workload rules.
// Calendar dates travel as 'YYYY-MM-DD' strings so no browser-timezone math leaks in.

let activeTimezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'

export const setTimezone = (tz) => {
  activeTimezone = tz || activeTimezone
}
export const getTimezone = () => activeTimezone

const pad = (n) => String(n).padStart(2, '0')

function partsInTz(date, tz) {
  const fmt = new Intl.DateTimeFormat('en-CA', {
    timeZone: tz,
    hourCycle: 'h23',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
  const o = {}
  for (const p of fmt.formatToParts(date)) o[p.type] = p.value
  return { y: +o.year, mo: +o.month, d: +o.day, h: +o.hour, mi: +o.minute, s: +o.second }
}

function offsetMs(date, tz) {
  const p = partsInTz(date, tz)
  return Date.UTC(p.y, p.mo - 1, p.d, p.h, p.mi, p.s) - Math.floor(date.getTime() / 1000) * 1000
}

/** 'YYYY-MM-DDTHH:mm' wall time in `tz` -> UTC ISO string. */
export function wallToIso(value, tz = activeTimezone) {
  const [d, t] = value.split('T')
  const [y, mo, da] = d.split('-').map(Number)
  const [h, mi] = t.split(':').map(Number)
  const guess = Date.UTC(y, mo - 1, da, h, mi)
  let ts = guess - offsetMs(new Date(guess), tz)
  ts = guess - offsetMs(new Date(ts), tz) // second pass handles DST boundaries
  return new Date(ts).toISOString()
}

/** UTC ISO string -> 'YYYY-MM-DDTHH:mm' wall time in `tz` (for <input type="datetime-local">). */
export function isoToWall(iso, tz = activeTimezone) {
  const p = partsInTz(new Date(iso), tz)
  return `${p.y}-${pad(p.mo)}-${pad(p.d)}T${pad(p.h)}:${pad(p.mi)}`
}

export const todayStr = () => {
  const p = partsInTz(new Date(), activeTimezone)
  return `${p.y}-${pad(p.mo)}-${pad(p.d)}`
}

export const parseYmd = (s) => {
  const [y, m, d] = s.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d))
}
export const toYmd = (dt) => dt.toISOString().slice(0, 10)
export const addDays = (s, n) => {
  const d = parseYmd(s)
  d.setUTCDate(d.getUTCDate() + n)
  return toYmd(d)
}
export const weekStart = (s) => addDays(s, -((parseYmd(s).getUTCDay() + 6) % 7)) // Monday
export const shiftMonth = (s, n) => {
  const [y, m] = s.split('-').map(Number)
  return toYmd(new Date(Date.UTC(y, m - 1 + n, 1)))
}
export const monthRange = (s) => {
  const [y, m] = s.split('-').map(Number)
  const first = `${y}-${pad(m)}-01`
  const last = toYmd(new Date(Date.UTC(y, m, 0)))
  return { first, last, gridStart: weekStart(first), gridEnd: addDays(weekStart(last), 6) }
}
export const eachDay = (start, end) => {
  const out = []
  for (let d = start; d <= end; d = addDays(d, 1)) out.push(d)
  return out
}

export const fmtDay = (s, opts = { weekday: 'short', month: 'short', day: 'numeric' }) =>
  parseYmd(s).toLocaleDateString('en-US', { ...opts, timeZone: 'UTC' })

export const fmtDateTime = (iso) =>
  new Date(iso).toLocaleString('en-US', {
    timeZone: activeTimezone,
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })

export const fmtTime = (hhmm) => {
  const [h, m] = hhmm.split(':').map(Number)
  return `${h % 12 || 12}:${pad(m)} ${h < 12 ? 'AM' : 'PM'}`
}
export const toMinutes = (hhmm) => {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}
export const fmtHours = (h) => `${Math.round(h * 10) / 10} h`
export const fmtSubtaskDuration = (hours) =>
  hours < 1 ? `${Math.round(hours * 60)} min` : fmtHours(hours)
