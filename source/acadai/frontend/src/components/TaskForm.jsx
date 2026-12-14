import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { CATEGORIES, URGENCIES } from '../lib/constants'
import { addDays, getTimezone, isoToWall, todayStr, wallToIso } from '../lib/time'
import { ErrorNote } from './ui'

export default function TaskForm({ task, onSave, onCancel }) {
  const [form, setForm] = useState(() => ({
    title: task?.title ?? '',
    course: task?.course ?? '',
    semester: task?.semester ?? '1st',
    year_level: task?.year_level ?? '',
    category: task?.category ?? 'assignment',
    urgency: task?.urgency ?? 'medium',
    due: task ? isoToWall(task.due_at) : `${addDays(todayStr(), 1)}T23:59`,
    hours: task?.estimated_hours ?? 2,
    description: task?.description ?? '',
  }))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [classes, setClasses] = useState([])
  useEffect(() => { api.classes.list().then(setClasses).catch(() => setClasses([])) }, [])
  const courses = useMemo(() => [...new Map(classes.filter(c => c.semester === form.semester).map(c => {
    const value = c.course_code || c.title
    return [value, { value, label: c.course_code ? `${c.course_code} — ${c.title}` : c.title, year_level: c.year_level }]
  })).values()], [classes, form.semester])
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await onSave({
        title: form.title.trim(),
        course: form.course.trim() || null,
        semester: form.course ? form.semester : null,
        year_level: form.course && form.year_level ? Number(form.year_level) : null,
        category: form.category,
        urgency: form.urgency,
        due_at: wallToIso(form.due),
        estimated_hours: Number(form.hours),
        description: form.description.trim() || null,
      })
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <ErrorNote message={error} />
      <div>
        <label className="label" htmlFor="t-title">Title</label>
        <input id="t-title" className="field" required maxLength={200} value={form.title} onChange={set('title')} placeholder="Problem set 4" />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label" htmlFor="t-cat">Category</label>
          <select id="t-cat" className="field" value={form.category} onChange={set('category')}>
            {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="t-urg">Urgency</label>
          <select id="t-urg" className="field" value={form.urgency} onChange={set('urgency')}>
            {URGENCIES.map((u) => <option key={u.value} value={u.value}>{u.label}</option>)}
          </select>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label" htmlFor="t-semester">Semester</label>
          <select id="t-semester" className="field" value={form.semester} onChange={(e) => setForm(f => ({ ...f, semester: e.target.value, course: '' }))}>
            <option value="1st">1st Semester</option><option value="2nd">2nd Semester</option><option value="mid_year">Mid Year</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="t-course">Course</label>
          <select id="t-course" className="field" value={form.course} onChange={(e) => {
            const course = courses.find(c => c.value === e.target.value)
            setForm(f => ({ ...f, course: e.target.value, year_level: course?.year_level ?? '' }))
          }}>
            <option value="">No course</option>
            {form.course && !courses.some(c => c.value === form.course) && <option value={form.course}>{form.course} (existing task)</option>}
            {courses.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
          {courses.length === 0 && <p className="mt-1 text-xs text-ink-mute">No courses for this semester. Add classes in <Link className="underline" to="/profile">Profile → Class Schedule</Link>.</p>}
        </div>
        <div>
          <label className="label" htmlFor="t-hours">Estimated hours</label>
          <input id="t-hours" className="field" type="number" min="0.25" max="200" step="0.25" required value={form.hours} onChange={set('hours')} />
        </div>
      </div>
      <div>
        <label className="label" htmlFor="t-due">
          {form.category === 'exam' || form.category === 'quiz' ? 'Starts at' : 'Due'} <span className="font-normal text-ink-mute">({getTimezone()})</span>
        </label>
        <input id="t-due" className="field" type="datetime-local" required value={form.due} onChange={set('due')} />
      </div>
      <div>
        <label className="label" htmlFor="t-desc">Notes</label>
        <textarea id="t-desc" className="field" rows={3} maxLength={5000} value={form.description} onChange={set('description')} placeholder="Scope, rubric, links" />
      </div>
      <div className="flex justify-end gap-2 pt-1">
        <button type="button" className="btn-ghost" onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn-primary" disabled={busy}>{task ? 'Save changes' : 'Add task'}</button>
      </div>
    </form>
  )
}
