import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { api } from '../lib/api'
import { addDays, eachDay, fmtDay, fmtHours, fmtTime, monthRange, shiftMonth, todayStr, toMinutes, weekStart } from '../lib/time'
import ConflictList from '../components/ConflictList'
import { ErrorNote, Spinner } from '../components/ui'

const HOUR_START = 6
const HOUR_END = 22
const PX = 52
const KIND_STYLE = {
  class: 'border-brand bg-brand-tint text-brand-dark',
  exam: 'border-pen bg-pen-tint text-pen',
  deadline: 'border-amberink bg-amberink-tint text-amberink',
}

function rangeFor(view, cursor) {
  if (view === 'day') return { start: cursor, end: cursor }
  if (view === 'week') return { start: weekStart(cursor), end: addDays(weekStart(cursor), 6) }
  const m = monthRange(cursor)
  return { start: m.gridStart, end: m.gridEnd }
}

function title(view, cursor) {
  if (view === 'day') return fmtDay(cursor, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
  if (view === 'week') {
    const s = weekStart(cursor)
    return `${fmtDay(s, { month: 'short', day: 'numeric' })} to ${fmtDay(addDays(s, 6), { month: 'short', day: 'numeric', year: 'numeric' })}`
  }
  return fmtDay(cursor, { month: 'long', year: 'numeric' })
}

function step(view, cursor, dir) {
  if (view === 'day') return addDays(cursor, dir)
  if (view === 'week') return addDays(cursor, 7 * dir)
  return shiftMonth(cursor, dir)
}

const eventLabel = (e) => {
  const semester = e.semester === 'mid_year' ? 'Mid Year' : e.semester ? `${e.semester} Semester` : ''
  const period = semester ? `, ${semester}${e.year_level ? `, Year ${e.year_level}` : ''}` : ''
  return e.kind === 'deadline' ? `Due ${fmtTime(e.start_time)}: ${e.title}${period}` : `${fmtTime(e.start_time)} ${e.course ? `${e.course} ` : ''}${e.title}${period}`
}

function Chip({ event, flagged, compact }) {
  return (
    <li
      className={`truncate rounded border-l-4 px-1.5 py-0.5 text-xs ${KIND_STYLE[event.kind]} ${event.status === 'done' ? 'line-through opacity-50' : ''} ${flagged ? 'ring-1 ring-pen' : ''}`}
      title={eventLabel(event)}
    >
      {compact ? event.title : eventLabel(event)}
    </li>
  )
}

function LoadBar({ load }) {
  if (!load || (load.capacity_hours === 0 && load.planned_hours === 0)) return null
  const pct = Math.min(100, Math.round(load.utilization * 100))
  const color = load.utilization > 1 ? 'bg-pen' : load.utilization > 0.85 ? 'bg-amberink' : 'bg-pine'
  return (
    <div title={`${fmtHours(load.planned_hours)} planned of ${fmtHours(load.capacity_hours)} available`}>
      <div className="h-1.5 overflow-hidden rounded bg-paper-sunk">
        <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function DayView({ data, day, flagged }) {
  const events = data.events.filter((e) => e.date === day)
  const load = data.daily_load.find((d) => d.date === day)
  const total = (HOUR_END - HOUR_START) * PX
  const y = (min) => Math.min(Math.max(((min - HOUR_START * 60) / 60) * PX, 0), total - 22)
  const winTop = y(toMinutes(data.study_start))
  const winHeight = y(toMinutes(data.study_end)) - winTop

  return (
    <div className="space-y-3">
      {load && (load.capacity_hours > 0 || load.planned_hours > 0) && (
        <div className="max-w-sm">
          <p className="mb-1 text-sm text-ink-soft">{fmtHours(load.planned_hours)} planned, {fmtHours(load.capacity_hours)} of free study time</p>
          <LoadBar load={load} />
        </div>
      )}
      <div className="relative ml-16 mr-1" style={{ height: total }}>
        <div className="absolute inset-x-0 rounded bg-pine-tint/60" style={{ top: winTop, height: winHeight }} aria-hidden="true" />
        {Array.from({ length: HOUR_END - HOUR_START + 1 }, (_, i) => HOUR_START + i).map((h) => (
          <div key={h} className="absolute inset-x-0 border-t border-paper-line" style={{ top: (h - HOUR_START) * PX }}>
            <span className="absolute -left-16 -top-2 w-14 pr-2 text-right text-xs text-ink-mute">{fmtTime(`${h}:00`)}</span>
          </div>
        ))}
        {events.map((e) => {
          const top = y(toMinutes(e.start_time))
          const height = e.kind === 'deadline' ? 24 : Math.max(26, ((toMinutes(e.end_time) - toMinutes(e.start_time)) / 60) * PX)
          return (
            <div
              key={e.id}
              className={`absolute inset-x-1 overflow-hidden rounded border-l-4 px-2 py-0.5 text-xs ${KIND_STYLE[e.kind]} ${e.status === 'done' ? 'opacity-50' : ''} ${flagged.has(e.id) ? 'ring-2 ring-pen' : ''}`}
              style={{ top, height }}
            >
              <p className="truncate font-semibold" title={eventLabel(e)}>{e.kind === 'deadline' ? `Due: ${e.title}` : `${e.course ? `${e.course} ` : ''}${e.title}`}</p>
              {height > 34 && (
                <p className="truncate">{fmtTime(e.start_time)} to {fmtTime(e.end_time)}{e.location ? `, ${e.location}` : ''}</p>
              )}
            </div>
          )
        })}
      </div>
      {events.length === 0 && <p className="text-sm text-ink-soft">Nothing scheduled. The shaded band is your study window.</p>}
    </div>
  )
}

function WeekView({ data, start, flagged, today, onPick }) {
  return (
    <div className="grid gap-2 md:grid-cols-7">
      {eachDay(start, addDays(start, 6)).map((d) => {
        const events = data.events.filter((e) => e.date === d)
        const hasConflict = data.conflicts.some((c) => c.date === d)
        return (
          <section key={d} className={`panel flex min-h-[8rem] flex-col gap-2 p-2 ${d === today ? 'ring-2 ring-brand' : ''}`} aria-label={fmtDay(d)}>
            <button type="button" onClick={() => onPick(d)} className="flex items-center justify-between text-left text-sm font-semibold hover:text-brand">
              {fmtDay(d, { weekday: 'short', day: 'numeric' })}
              {hasConflict && <span className="h-2 w-2 rounded-full bg-pen" title="Has a conflict" aria-label="Has a conflict" />}
            </button>
            <LoadBar load={data.daily_load.find((l) => l.date === d)} />
            <ul className="space-y-1">
              {events.map((e) => <Chip key={e.id} event={e} flagged={flagged.has(e.id)} />)}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

function MonthView({ data, cursor, today, onPick }) {
  const { first, last, gridStart, gridEnd } = monthRange(cursor)
  const days = eachDay(gridStart, gridEnd)
  const weeks = Array.from({ length: days.length / 7 }, (_, i) => days.slice(i * 7, i * 7 + 7))
  const heavy = new Map(data.heavy_weeks.map((w) => [w.week_start, w]))
  const conflictDays = new Set(data.conflicts.map((c) => c.date))
  const names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

  return (
    <div className="overflow-x-auto">
      <div className="min-w-[640px] space-y-1">
        <div className="grid grid-cols-7 gap-1 pl-1.5 text-xs font-semibold text-ink-mute">
          {names.map((n) => <div key={n} className="px-1">{n}</div>)}
        </div>
        {weeks.map((week) => {
          const hw = heavy.get(week[0])
          return (
            <div key={week[0]} className={`grid grid-cols-7 gap-1 border-l-4 pl-0.5 ${hw ? (hw.severity === 'high' ? 'border-pen' : 'border-amberink') : 'border-transparent'}`} title={hw ? `Heavy week: ${hw.reason}` : undefined}>
              {week.map((d) => {
                const events = data.events.filter((e) => e.date === d)
                const inMonth = d >= first && d <= last
                return (
                  <button
                    key={d}
                    type="button"
                    onClick={() => onPick(d)}
                    className={`min-h-[5.5rem] rounded border p-1 text-left align-top hover:border-brand ${inMonth ? 'bg-paper-card' : 'bg-paper-sunk/60 text-ink-mute'} ${d === today ? 'border-brand ring-1 ring-brand' : 'border-paper-line'}`}
                    aria-label={`${fmtDay(d)}, ${events.length} items${conflictDays.has(d) ? ', has a conflict' : ''}`}
                  >
                    <span className="flex items-center justify-between text-xs font-semibold">
                      {Number(d.slice(8))}
                      {conflictDays.has(d) && <span className="h-2 w-2 rounded-full bg-pen" aria-hidden="true" />}
                    </span>
                    <ul className="mt-1 space-y-0.5">
                      {events.slice(0, 3).map((e) => <Chip key={e.id} event={e} compact />)}
                    </ul>
                    {events.length > 3 && <span className="text-xs text-ink-mute">+{events.length - 3} more</span>}
                  </button>
                )
              })}
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default function CalendarPage() {
  const [view, setView] = useState('week')
  const [cursor, setCursor] = useState(() => todayStr())
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  const range = useMemo(() => rangeFor(view, cursor), [view, cursor])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    api
      .schedule(range.start, range.end)
      .then((d) => !cancelled && (setData(d), setError(null)))
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [range.start, range.end])

  const flagged = useMemo(() => new Set((data?.conflicts ?? []).flatMap((c) => c.event_ids)), [data])
  const today = data?.today ?? todayStr()
  const pick = (d) => {
    setCursor(d)
    setView('day')
  }
  const inView = (data?.conflicts ?? []).filter((c) => c.date >= range.start && c.date <= range.end)

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-bold">Calendar</h1>
        <div role="tablist" aria-label="Calendar view" className="flex rounded-md border border-paper-line bg-paper-card p-0.5">
          {['day', 'week', 'month'].map((v) => (
            <button key={v} role="tab" aria-selected={view === v} type="button" onClick={() => setView(v)} className={`rounded px-3 py-1.5 text-sm font-medium capitalize ${view === v ? 'bg-ink text-white' : 'text-ink-soft hover:bg-paper-sunk'}`}>
              {v}
            </button>
          ))}
        </div>
      </header>

      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className="btn-ghost px-2" onClick={() => setCursor(step(view, cursor, -1))} aria-label="Previous"><ChevronLeft className="h-4 w-4" /></button>
        <button type="button" className="btn-ghost px-2" onClick={() => setCursor(step(view, cursor, 1))} aria-label="Next"><ChevronRight className="h-4 w-4" /></button>
        <button type="button" className="btn-ghost" onClick={() => setCursor(todayStr())}>Today</button>
        <h2 className="ml-1 text-xl font-semibold" aria-live="polite">{title(view, cursor)}</h2>
      </div>

      <ErrorNote message={error} />
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft" aria-label="Legend">
        <li><span className="mr-1 inline-block h-2.5 w-2.5 rounded-sm bg-brand" />Class</li>
        <li><span className="mr-1 inline-block h-2.5 w-2.5 rounded-sm bg-pen" />Exam or quiz</li>
        <li><span className="mr-1 inline-block h-2.5 w-2.5 rounded-sm bg-amberink" />Deadline</li>
        <li><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full bg-pen" />Conflict</li>
        <li>Bar under a date: planned work versus free study time</li>
      </ul>

      {!data ? (
        error ? null : <Spinner label="Loading calendar" />
      ) : (
        <div className={loading ? 'opacity-60 transition-opacity' : ''}>
          {view === 'day' && <div className="panel p-4"><DayView data={data} day={cursor} flagged={flagged} /></div>}
          {view === 'week' && <WeekView data={data} start={range.start} flagged={flagged} today={today} onPick={pick} />}
          {view === 'month' && <MonthView data={data} cursor={cursor} today={today} onPick={pick} />}

          <section className="panel mt-5 p-5" aria-labelledby="heads-up">
            <h2 id="heads-up" className="mb-3 text-xl font-semibold">Heads-up for this {view}</h2>
            <ConflictList
              conflicts={inView}
              heavyWeeks={data.heavy_weeks}
              emptyText="No overlaps, tight deadlines or overloaded days in this range."
            />
          </section>
        </div>
      )}
    </div>
  )
}
