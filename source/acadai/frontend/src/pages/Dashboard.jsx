import { Fragment, useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Sparkles } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { api } from '../lib/api'
import { CATEGORIES, labelOf } from '../lib/constants'
import { fmtDateTime, fmtDay, fmtHours, fmtTime } from '../lib/time'
import ConflictList from '../components/ConflictList'
import { Badge, EmptyState, ErrorNote, Spinner } from '../components/ui'
import References from '../components/References'

const short = (d) => fmtDay(d, { month: 'short', day: 'numeric' })
const COLORS = { pine: '#1F7A55', brand: '#3446D3', pen: '#D62839', line: '#D9DFEB', mute: '#667290' }

function StatStrip({ m }) {
  const items = [
    { label: 'Completion rate', value: `${Math.round(m.completion_rate)}%`, note: `${m.completed_tasks} of ${m.total_tasks} tasks`, bar: m.completion_rate },
    { label: 'Open tasks', value: m.open_tasks, note: `${fmtHours(m.hours_remaining)} of work left` },
    { label: 'Due in 7 days', value: m.due_next_7_days, note: m.completed_tasks ? `${Math.round(m.on_time_rate)}% finished on time` : 'Nothing finished yet' },
    { label: 'Overdue', value: m.overdue_tasks, note: m.overdue_tasks ? 'Needs attention now' : 'You are caught up', alert: m.overdue_tasks > 0 },
  ]
  return (
    <dl className="panel grid grid-cols-2 divide-paper-line md:grid-cols-4 md:divide-x">
      {items.map((s) => (
        <div key={s.label} className="border-b border-paper-line p-4 md:border-b-0 [&:nth-child(odd)]:border-r md:[&:nth-child(odd)]:border-r-0">
          <dt className="text-sm text-ink-soft">{s.label}</dt>
          <dd className={`mt-1 font-display text-3xl font-bold ${s.alert ? 'text-pen' : ''}`}>{s.value}</dd>
          {s.bar !== undefined && (
            <div className="mt-2 h-1.5 overflow-hidden rounded bg-paper-sunk" aria-hidden="true">
              <div className="h-full bg-pine" style={{ width: `${s.bar}%` }} />
            </div>
          )}
          <p className="mt-1 text-xs text-ink-mute">{s.note}</p>
        </div>
      ))}
    </dl>
  )
}

function TackleNext({ task, onDone }) {
  const [busy, setBusy] = useState(false)
  if (!task) {
    return (
      <EmptyState title="Nothing to tackle">
        You have no open tasks. <Link className="font-semibold text-brand underline" to="/tasks">Add one</Link> to get a priority.
      </EmptyState>
    )
  }
  return (
    <section className="panel p-5" aria-labelledby="next-heading">
      <p id="next-heading" className="text-sm font-medium text-ink-soft">Tackle next</p>
      <h2 className="mt-1 text-2xl font-bold leading-snug md:text-3xl">
        <span className="hl px-0.5">{task.title}</span>
      </h2>
      <p className={`mt-2 text-sm ${task.is_overdue ? 'font-semibold text-pen' : 'text-ink-soft'}`}>
        {task.course ? `${task.course}. ` : ''}{labelOf(CATEGORIES, task.category)}, {task.is_overdue ? 'overdue since' : 'due'} {fmtDateTime(task.due_at)}
      </p>
      <ul className="mt-3 list-disc space-y-0.5 pl-5 text-sm text-ink-soft">
        {task.priority_reasons.map((r) => <li key={r}>{r}</li>)}
      </ul>
      <div className="mt-4 flex gap-2">
        <button
          type="button"
          className="btn-primary"
          disabled={busy}
          onClick={async () => {
            setBusy(true)
            await onDone(task)
            setBusy(false)
          }}
        >
          Mark as done
        </button>
        <Link to="/tasks" className="btn-ghost">Open tasks</Link>
      </div>
    </section>
  )
}

function Recommendations({ plan }) {
  const [request, setRequest] = useState(null)
  const current = request?.plan === plan ? request : null
  const data = current?.data ?? plan

  async function generate() {
    setRequest({ plan, pending: true, data: current?.data })
    try {
      setRequest({ plan, data: await api.ai.recommendations() })
    } catch (e) {
      setRequest({ plan, data: current?.data, error: e.message })
    }
  }

  const byDate = data.study_blocks.reduce((acc, b) => ((acc[b.date] ||= []).push(b), acc), {})

  return (
    <section className="panel p-5" aria-labelledby="rec-heading">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="rec-heading" className="text-xl font-semibold">Study plan</h2>
        {data.priorities.length > 0 && (
          <button type="button" className="btn-primary" onClick={generate} disabled={request?.pending}>
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {current?.pending ? 'Getting advice...' : data.advice ? 'Refresh AI advice' : 'Get AI advice'}
          </button>
        )}
      </div>
      <div className="mt-3 space-y-4">
        <ErrorNote message={current?.error} />
        <p className="text-sm">{data.summary}</p>
        <div aria-live="polite" className="empty:hidden">
          {data.advice && (
            <div className="rounded bg-brand-tint px-3 py-2 text-sm">
              <p className="font-semibold">AI advice</p>
              <p>{data.advice}</p>
            </div>
          )}
          {!current?.pending && data.advice_status === 'timeout' && (
            <p className="text-sm text-ink-soft">AI advice took too long. Your study plan is ready.</p>
          )}
          {!current?.pending && data.advice_status === 'unavailable' && (
            <p className="text-sm text-ink-soft">AI advice is temporarily unavailable.</p>
          )}
        </div>
        {data.priorities.length > 0 && (
          <>
            {data.warnings.length > 0 && (
              <ul className="space-y-1 text-sm text-amberink">{data.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
            )}
            <ol className="space-y-2">
              {data.priorities.map((p) => (
                <li key={p.task_id} className="flex gap-3 text-sm">
                  <span className="w-5 shrink-0 font-display font-bold text-ink-mute">{p.rank}</span>
                  <span className="flex-1">
                    <strong>{p.title}</strong>{' '}
                    <Badge tone={p.label === 'critical' ? 'high' : p.label}>
                      {p.label === 'critical' ? 'High' : `${p.label[0].toUpperCase()}${p.label.slice(1)}`} priority
                    </Badge>
                    <span className="block text-ink-soft">{p.reason}</span>
                  </span>
                </li>
              ))}
            </ol>
            {Object.keys(byDate).length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-ink-soft">Suggested study blocks</h3>
                {Object.entries(byDate).map(([day, blocks]) => (
                  <div key={day} className="mt-2">
                    <p className="text-sm font-medium">{fmtDay(day)}</p>
                    <ul className="mt-1 space-y-1">
                      {blocks.map((b, index) => (
                        <Fragment key={`${b.task_id}-${b.start}`}>
                          {index > 0 && b.break_before_minutes > 0 && (
                            <li className="rounded bg-paper px-3 py-1.5 text-sm text-ink-soft">
                              <strong>Break · {b.break_before_minutes} min</strong>
                              {' '}{fmtTime(blocks[index - 1].end)} to {fmtTime(b.start)}
                            </li>
                          )}
                          <li className="rounded bg-brand-tint px-3 py-1.5 text-sm">
                            <strong>{fmtTime(b.start)} to {fmtTime(b.end)}</strong> {b.task_title}
                          </li>
                        </Fragment>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </section>
  )
}

export default function Dashboard() {
  const { profile } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [references, setReferences] = useState([])

  const load = useCallback(async () => {
    try {
      setData(await api.dashboard())
      setError(null)
    } catch (e) {
      setError(e.message)
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])
  useEffect(() => {
    api.ai.references().then(setReferences).catch(() => setReferences([]))
  }, [])

  async function markDone(task) {
    try {
      await api.tasks.update(task.id, { status: 'done' })
      await load()
    } catch (e) {
      setError(e.message)
    }
  }

  if (!data) return error ? <ErrorNote message={error} onRetry={load} /> : <Spinner label="Loading dashboard" />

  const first = (profile.full_name || '').split(' ')[0]
  const load14 = data.daily_load.map((d) => ({ ...d, label: short(d.date) }))
  const series = data.completion_series.map((d) => ({ ...d, label: short(d.date) }))
  const categories = data.by_category.map((c) => ({
    name: labelOf(CATEGORIES, c.category),
    Completed: c.completed,
    Remaining: c.total - c.completed,
  }))

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-bold">{first ? `Hi ${first}, here is your week` : 'Your week'}</h1>
        <p className="text-sm text-ink-soft">{fmtDay(data.today, { weekday: 'long', month: 'long', day: 'numeric' })}</p>
      </header>
      <ErrorNote message={error} onRetry={load} />

      <StatStrip m={data.metrics} />

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="space-y-5 lg:col-span-3">
          <TackleNext task={data.priorities[0]} onDone={markDone} />
          <Recommendations plan={data.study_plan} />
        </div>

        <div className="space-y-5 lg:col-span-2">
          <section className="panel p-5" aria-labelledby="alerts-heading">
            <h2 id="alerts-heading" className="mb-3 text-xl font-semibold">Conflict alerts</h2>
            <ConflictList conflicts={data.conflicts.slice(0, 6)} heavyWeeks={data.heavy_weeks.slice(0, 3)} emptyText="No overlaps, tight deadlines or overloaded days in the next two weeks." />
            {data.conflicts.length > 6 && <p className="mt-2 text-sm text-ink-mute">And {data.conflicts.length - 6} more on the <Link to="/calendar" className="underline">calendar</Link>.</p>}
          </section>

          <section className="panel p-5" aria-labelledby="deadlines-heading">
            <h2 id="deadlines-heading" className="mb-3 text-xl font-semibold">Priority deadlines</h2>
            {data.priorities.length === 0 ? (
              <p className="text-sm text-ink-soft">No open tasks.</p>
            ) : (
              <ul className="divide-y divide-paper-line">
                {data.priorities.map((t) => (
                  <li key={t.id} className="flex items-start justify-between gap-3 py-2 text-sm">
                    <span className="min-w-0">
                      <span className="block truncate font-semibold">{t.title}</span>
                      <span className={t.is_overdue ? 'text-pen' : 'text-ink-soft'}>{fmtDateTime(t.due_at)}</span>
                    </span>
                    <Badge tone={t.priority_label === 'critical' ? 'high' : t.priority_label}>
                      {t.priority_label === 'critical' ? 'High' : `${t.priority_label[0].toUpperCase()}${t.priority_label.slice(1)}`} priority
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="panel p-5" aria-labelledby="load-heading">
          <h2 id="load-heading" className="text-xl font-semibold">Workload vs free study time</h2>
          <p className="mb-3 text-sm text-ink-soft">Next 14 days, in hours. Bars above the line mean more work than time.</p>
          <div className="h-64" role="img" aria-label="Chart of planned hours versus available study hours per day for the next 14 days">
            <ResponsiveContainer>
              <ComposedChart data={load14} margin={{ left: -16, right: 8 }}>
                <CartesianGrid stroke={COLORS.line} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} interval={1} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="planned_hours" name="Planned" fill={COLORS.brand} radius={[3, 3, 0, 0]} />
                <Line dataKey="capacity_hours" name="Available" type="stepAfter" stroke={COLORS.pen} strokeWidth={2} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="panel p-5" aria-labelledby="done-heading">
          <h2 id="done-heading" className="text-xl font-semibold">Last 14 days</h2>
          <p className="mb-3 text-sm text-ink-soft">Tasks you completed each day versus tasks that fell due.</p>
          <div className="h-64" role="img" aria-label="Chart of tasks completed and tasks due per day for the last 14 days">
            <ResponsiveContainer>
              <BarChart data={series} margin={{ left: -16, right: 8 }}>
                <CartesianGrid stroke={COLORS.line} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} interval={1} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="completed" name="Completed" fill={COLORS.pine} radius={[3, 3, 0, 0]} />
                <Bar dataKey="due" name="Due" fill={COLORS.line} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {categories.length > 0 && (
        <section className="panel p-5" aria-labelledby="cat-heading">
          <h2 id="cat-heading" className="mb-3 text-xl font-semibold">Progress by category</h2>
          <div style={{ height: Math.max(140, categories.length * 44) }} role="img" aria-label="Completed and remaining tasks by category">
            <ResponsiveContainer>
              <BarChart data={categories} layout="vertical" margin={{ left: 8, right: 8 }}>
                <CartesianGrid stroke={COLORS.line} horizontal={false} />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={84} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="Completed" stackId="a" fill={COLORS.pine} />
                <Bar dataKey="Remaining" stackId="a" fill={COLORS.brand} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      <References title="Academic planning references" items={references} />
    </div>
  )
}
