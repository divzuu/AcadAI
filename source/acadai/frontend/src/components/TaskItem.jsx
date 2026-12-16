import { useState } from 'react'
import { Check, ChevronDown, ChevronRight, Pencil, Sparkles, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import { TASK_TYPES, URGENCIES, labelOf } from '../lib/constants'
import { fmtDateTime, fmtHours, fmtSubtaskDuration } from '../lib/time'
import { Badge, ErrorNote } from './ui'

export default function TaskItem({ task, onChange, onEdit }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [newSubtask, setNewSubtask] = useState('')
  const done = task.status === 'done'
  const subDone = task.subtasks.filter((s) => s.is_done).length

  async function run(fn) {
    setBusy(true)
    setError(null)
    try {
      await fn()
      await onChange()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const toggleDone = () => run(() => api.tasks.update(task.id, { status: done ? 'todo' : 'done' }))
  const remove = () => window.confirm(`Delete "${task.title}"?`) && run(() => api.tasks.remove(task.id))
  const addSubtask = (e) => {
    e.preventDefault()
    const title = newSubtask.trim()
    if (!title) return
    setNewSubtask('')
    run(() => api.subtasks.add(task.id, [{ title }]))
  }

  return (
    <li className={`panel ${done ? 'opacity-70' : ''}`}>
      <div className="flex items-start gap-3 p-3">
        <button
          type="button"
          onClick={toggleDone}
          disabled={busy}
          aria-label={done ? 'Mark as not done' : 'Mark as done'}
          aria-pressed={done}
          className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border-2 ${done ? 'border-pine bg-pine text-white' : 'border-ink-mute hover:border-brand'}`}
        >
          {done && <Check className="h-3.5 w-3.5" aria-hidden="true" />}
        </button>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <p className={`font-semibold ${done ? 'line-through' : ''}`}>{task.title}</p>
            {task.course && <span className="text-sm text-ink-mute">{task.course}</span>}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-ink-soft">
            <Badge>{labelOf(TASK_TYPES, task.task_type)}</Badge>
            <Badge tone={task.urgency}>{labelOf(URGENCIES, task.urgency)} workload</Badge>
            {!done && (
              <Badge tone={task.priority_label === 'critical' ? 'high' : task.priority_label}>
                {task.priority_label === 'critical' ? 'High' : `${task.priority_label[0].toUpperCase()}${task.priority_label.slice(1)}`} priority
              </Badge>
            )}
            <span className={task.is_overdue && !done ? 'font-semibold text-pen' : ''}>
              {task.is_overdue && !done ? 'Overdue: ' : ''}
              {fmtDateTime(task.due_at)}
            </span>
            <span className="text-ink-mute">{fmtHours(task.estimated_hours)}</span>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-0.5">
          <button type="button" onClick={() => onEdit(task)} className="rounded p-1.5 text-ink-mute hover:bg-paper-sunk" aria-label={`Edit ${task.title}`}>
            <Pencil className="h-4 w-4" />
          </button>
          <button type="button" onClick={remove} className="rounded p-1.5 text-ink-mute hover:bg-pen-tint hover:text-pen" aria-label={`Delete ${task.title}`}>
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="border-t border-paper-line px-3 py-2">
        <button type="button" onClick={() => setOpen((v) => !v)} aria-expanded={open} className="flex items-center gap-1 text-sm font-medium text-ink-soft hover:text-ink">
          {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          Subtasks{task.subtasks.length > 0 && ` (${subDone}/${task.subtasks.length})`}
        </button>

        {open && (
          <div className="mt-2 space-y-2">
            <ErrorNote message={error} />
            {!done && task.priority_reasons.length > 0 && (
              <p className="text-sm text-ink-mute">Why this priority: {task.priority_reasons.join('. ')}.</p>
            )}
            {task.description && <p className="whitespace-pre-wrap text-sm text-ink-soft">{task.description}</p>}
            <ul className="space-y-1">
              {task.subtasks.map((s) => (
                <li key={s.id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={s.is_done}
                    disabled={busy}
                    onChange={() => run(() => api.subtasks.update(s.id, { is_done: !s.is_done }))}
                    className="h-4 w-4 accent-brand"
                    aria-label={s.title}
                  />
                  <span className={`flex-1 ${s.is_done ? 'text-ink-mute line-through' : ''}`}>{s.title}</span>
                  {s.estimated_hours != null && <span className="shrink-0 text-ink-mute">{fmtSubtaskDuration(s.estimated_hours)}</span>}
                  <button type="button" onClick={() => run(() => api.subtasks.remove(s.id))} className="rounded p-1 text-ink-mute hover:text-pen" aria-label={`Remove ${s.title}`}>
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </li>
              ))}
            </ul>
            <form onSubmit={addSubtask} className="flex gap-2">
              <input className="field" value={newSubtask} onChange={(e) => setNewSubtask(e.target.value)} placeholder="Add a subtask" maxLength={200} aria-label="New subtask" />
              <button type="submit" className="btn-ghost" disabled={busy}>Add</button>
            </form>
            {!done && task.subtasks.length === 0 && (
              <button type="button" className="btn-ghost" disabled={busy} onClick={() => run(() => api.ai.breakdown(task.id, true))}>
                <Sparkles className="h-4 w-4" aria-hidden="true" /> Break down with AI
              </button>
            )}
          </div>
        )}
      </div>
    </li>
  )
}
