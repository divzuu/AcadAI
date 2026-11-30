import { useCallback, useEffect, useMemo, useState } from 'react'
import { Plus } from 'lucide-react'
import { api } from '../lib/api'
import { CATEGORIES } from '../lib/constants'
import TasksEmpty from '../components/TasksEmpty'
import TaskForm from '../components/TaskForm'
import TaskItem from '../components/TaskItem'
import { ErrorNote, Modal, Spinner } from '../components/ui'

const TABS = [
  { id: 'open', label: 'Open' },
  { id: 'done', label: 'Completed' },
  { id: 'all', label: 'All' },
]

export default function Tasks() {
  const [tasks, setTasks] = useState(null)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('open')
  const [category, setCategory] = useState('')
  const [sort, setSort] = useState('priority')
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState(null) // null | 'new' | task

  const load = useCallback(async () => {
    try {
      setTasks(await api.tasks.list())
      setError(null)
    } catch (e) {
      setError(e.message)
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])

  const visible = useMemo(() => {
    if (!tasks) return []
    const q = query.trim().toLowerCase()
    const list = tasks.filter(
      (t) =>
        (tab === 'all' || (tab === 'done') === (t.status === 'done')) &&
        (!category || t.category === category) &&
        (!q || `${t.title} ${t.course ?? ''}`.toLowerCase().includes(q)),
    )
    const byDue = (a, b) => new Date(a.due_at) - new Date(b.due_at)
    return list.sort(sort === 'priority' && tab === 'open' ? (a, b) => b.priority_score - a.priority_score : byDue)
  }, [tasks, tab, category, sort, query])

  async function save(payload) {
    if (editing === 'new') await api.tasks.create(payload)
    else await api.tasks.update(editing.id, payload)
    setEditing(null)
    await load()
  }

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-bold">Tasks</h1>
        <button type="button" className="btn-primary" onClick={() => setEditing('new')}>
          <Plus className="h-4 w-4" aria-hidden="true" /> New task
        </button>
      </header>

      <div className="flex flex-wrap items-center gap-3">
        <div role="tablist" aria-label="Task status" className="flex rounded-md border border-paper-line bg-paper-card p-0.5">
          {TABS.map((t) => (
            <button
              key={t.id}
              role="tab"
              aria-selected={tab === t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`rounded px-3 py-1.5 text-sm font-medium ${tab === t.id ? 'bg-ink text-white' : 'text-ink-soft hover:bg-paper-sunk'}`}
            >
              {t.label}
            </button>
          ))}
        </div>
        <select className="field w-auto" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Filter by category">
          <option value="">All categories</option>
          {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
        </select>
        <select className="field w-auto" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort tasks">
          <option value="priority">Sort by priority</option>
          <option value="due">Sort by due date</option>
        </select>
        <input className="field w-auto min-w-[10rem] flex-1 sm:max-w-xs" type="search" placeholder="Search title or course" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search tasks" />
      </div>

      <ErrorNote message={error} onRetry={load} />
      {!tasks && !error ? (
        <Spinner label="Loading tasks" />
      ) : (
        tasks && (
          <>
            {visible.length === 0 ? (
              <TasksEmpty hasTasks={tasks.length > 0} onAdd={() => setEditing('new')} />
            ) : (
              <ul className="space-y-3">
                {visible.map((t) => (
                  <TaskItem key={t.id} task={t} onChange={load} onEdit={setEditing} />
                ))}
              </ul>
            )}
          </>
        )
      )}

      {editing && (
        <Modal title={editing === 'new' ? 'New task' : 'Edit task'} onClose={() => setEditing(null)}>
          <TaskForm task={editing === 'new' ? null : editing} onSave={save} onCancel={() => setEditing(null)} />
        </Modal>
      )}
    </div>
  )
}
