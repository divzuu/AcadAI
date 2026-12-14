import { useCallback, useEffect, useMemo, useState } from 'react'
import { Pencil, Trash2 } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { api } from '../lib/api'
import { MIN_PASSWORD_LENGTH, WEEKDAYS } from '../lib/constants'
import { fmtTime } from '../lib/time'
import { EmptyState, ErrorNote } from '../components/ui'

const hhmm = (t) => (t ? t.slice(0, 5) : '')

function ProfileForm() {
  const { profile, updateProfile } = useAuth()
  const zones = useMemo(() => {
    const all = typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone') : ['Asia/Manila', 'UTC']
    return all.includes(profile.timezone) ? all : [profile.timezone, ...all]
  }, [profile.timezone])
  const [form, setForm] = useState({
    first_name: (profile.full_name ?? '').trim().split(/\s+/)[0] ?? '',
    last_name: (profile.full_name ?? '').trim().split(/\s+/).slice(1).join(' '),
    program: profile.program ?? '',
    year_level: profile.year_level ?? '',
    timezone: profile.timezone,
    study_start: hhmm(profile.study_start),
    study_end: hhmm(profile.study_end),
    daily_study_hours: profile.daily_study_hours,
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)
  const set = (key) => (e) => {
    setSaved(false)
    setForm((f) => ({ ...f, [key]: e.target.value }))
  }

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await updateProfile({
        full_name: `${form.first_name.trim()} ${form.last_name.trim()}`.trim(),
        program: form.program.trim() || null,
        year_level: form.year_level === '' ? null : Number(form.year_level),
        timezone: form.timezone,
        study_start: form.study_start,
        study_end: form.study_end,
        daily_study_hours: Number(form.daily_study_hours),
      })
      setSaved(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="panel space-y-4 p-5">
      <h2 className="text-xl font-semibold">Academic profile</h2>
      <ErrorNote message={error} />
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="p-first-name">First name</label>
          <input id="p-first-name" className="field" required maxLength={60} autoComplete="given-name" value={form.first_name} onChange={set('first_name')} />
        </div>
        <div>
          <label className="label" htmlFor="p-last-name">Last name</label>
          <input id="p-last-name" className="field" required maxLength={60} autoComplete="family-name" value={form.last_name} onChange={set('last_name')} />
        </div>
        <div>
          <label className="label" htmlFor="p-prog">Program</label>
          <input id="p-prog" className="field" maxLength={120} value={form.program} onChange={set('program')} placeholder="BS Computer Science" />
        </div>
        <div>
          <label className="label" htmlFor="p-year">Year level</label>
          <input id="p-year" className="field" type="number" min="1" max="10" value={form.year_level} onChange={set('year_level')} />
        </div>
        <div>
          <label className="label" htmlFor="p-tz">Timezone</label>
          <select id="p-tz" className="field" value={form.timezone} onChange={set('timezone')}>
            {zones.map((z) => <option key={z} value={z}>{z}</option>)}
          </select>
        </div>
      </div>

      <fieldset className="rounded-md border border-paper-line p-3">
        <legend className="px-1 text-sm font-medium text-ink-soft">Preferred study hours</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          <div>
            <label className="label" htmlFor="p-start">Window starts</label>
            <input id="p-start" className="field" type="time" required value={form.study_start} onChange={set('study_start')} />
          </div>
          <div>
            <label className="label" htmlFor="p-end">Window ends</label>
            <input id="p-end" className="field" type="time" required value={form.study_end} onChange={set('study_end')} />
          </div>
          <div>
            <label className="label" htmlFor="p-hours">Hours per day</label>
            <input id="p-hours" className="field" type="number" min="0.5" max="16" step="0.5" required value={form.daily_study_hours} onChange={set('daily_study_hours')} />
          </div>
        </div>
        <p className="mt-2 text-sm text-ink-mute">
          Free time inside this window, minus classes and exams, is what the planner treats as available, up to your daily hours.
        </p>
      </fieldset>

      <div className="flex items-center gap-3">
        <button type="submit" className="btn-primary" disabled={busy}>Save profile</button>
        {saved && <span role="status" className="text-sm text-pine">Saved</span>}
      </div>
    </form>
  )
}

function ClassSchedule() {
  const [classes, setClasses] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [semester, setSemester] = useState('1st')
  const [yearLevel, setYearLevel] = useState(1)
  const [form, setForm] = useState({ title: '', course_code: '', days: [0], start_time: '09:00', end_time: '10:30', location: '' })
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))
  const toggleDay = (day) => setForm((f) => ({
    ...f,
    days: f.days.includes(day) ? f.days.filter((d) => d !== day) : [...f.days, day].sort((a, b) => a - b),
  }))

  const load = useCallback(async () => {
    try {
      setClasses(await api.classes.list())
    } catch (e) {
      setError(e.message)
    }
  }, [])
  useEffect(() => {
    load()
  }, [load])

  async function add(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const start = form.start_time
      const end = form.end_time
      const conflict = (classes || []).find((c) => c.semester === semester && c.year_level === Number(yearLevel) && form.days.includes(c.day_of_week)
        && start < hhmm(c.end_time) && end > hhmm(c.start_time))
      if (conflict) {
        const day = WEEKDAYS[conflict.day_of_week]
        throw new Error(`${day} already has a class scheduled from ${fmtTime(hhmm(conflict.start_time))} to ${fmtTime(hhmm(conflict.end_time))}. Choose another time or day.`)
      }
      for (const day of form.days) await api.classes.create({
        title: form.title.trim(),
        course_code: form.course_code.trim() || null,
        semester,
        year_level: Number(yearLevel),
        day_of_week: day,
        start_time: form.start_time,
        end_time: form.end_time,
        location: form.location.trim() || null,
      })
      setForm((f) => ({ ...f, title: '', course_code: '', days: [0], location: '' }))
      await load()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function edit(c) {
    setError(null)
    setEditingId(c.id)
    setSemester(c.semester || '1st'); setYearLevel(c.year_level || 1)
    setForm({ title: c.title, course_code: c.course_code || '', days: [c.day_of_week], start_time: hhmm(c.start_time), end_time: hhmm(c.end_time), location: c.location || '' })
  }

  function cancelEdit() {
    setEditingId(null)
    setForm({ title: '', course_code: '', days: [0], start_time: '09:00', end_time: '10:30', location: '' })
  }

  async function saveEdit(e) {
    e.preventDefault()
    const [day] = form.days
    setBusy(true)
    setError(null)
    try {
      const conflict = (classes || []).find((c) => c.id !== editingId && c.semester === semester && c.year_level === Number(yearLevel) && c.day_of_week === day
        && form.start_time < hhmm(c.end_time) && form.end_time > hhmm(c.start_time))
      if (conflict) throw new Error(`${WEEKDAYS[day]} already has a class scheduled from ${fmtTime(hhmm(conflict.start_time))} to ${fmtTime(hhmm(conflict.end_time))}. Choose another time or day.`)
      await api.classes.update(editingId, {
        title: form.title.trim(), course_code: form.course_code.trim() || null, semester, year_level: Number(yearLevel), day_of_week: day,
        start_time: form.start_time, end_time: form.end_time, location: form.location.trim() || null,
      })
      cancelEdit()
      await load()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function remove(c) {
    try {
      await api.classes.remove(c.id)
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  async function clearSemester() {
    if (!window.confirm(`Clear all classes in ${semester} Semester, Year ${yearLevel}? This cannot be undone.`)) return
    try { await api.classes.clearSemester(semester, yearLevel); setEditingId(null); await load() } catch (err) { setError(err.message) }
  }

  return (
    <section className="panel space-y-4 p-5">
      <div>
        <h2 className="text-xl font-semibold">Class schedule</h2>
        <p className="text-sm text-ink-mute">Weekly meetings repeat on the calendar and count as busy time.</p>
      </div>
      <ErrorNote message={error} />

      <div className="flex flex-wrap items-end gap-3">
        <div><label className="label" htmlFor="c-semester">Semester</label><select id="c-semester" className="field" value={semester} onChange={e => setSemester(e.target.value)}><option value="1st">1st Semester</option><option value="2nd">2nd Semester</option><option value="mid_year">Mid Year</option></select></div>
        <div><label className="label" htmlFor="c-year">Year level</label><select id="c-year" className="field" value={yearLevel} onChange={e => setYearLevel(Number(e.target.value))}>{[1,2,3,4,5,6,7,8,9,10].map(y => <option key={y} value={y}>Year {y}</option>)}</select></div>
        <button type="button" className="btn-ghost text-pen" onClick={clearSemester}>Clear schedule</button>
      </div>

      <form onSubmit={editingId ? saveEdit : add} className="grid gap-3 rounded-md bg-paper p-3 sm:grid-cols-6">
        <div className="sm:col-span-3">
          <label className="label" htmlFor="c-title">Class</label>
          <input id="c-title" className="field" required maxLength={120} value={form.title} onChange={set('title')} placeholder="Data Structures" />
        </div>
        <div className="sm:col-span-3">
          <label className="label" htmlFor="c-code">Course code</label>
          <input id="c-code" className="field" maxLength={30} value={form.course_code} onChange={set('course_code')} placeholder="CS 201" />
        </div>
        <fieldset className="sm:col-span-6">
          <legend className="label">Days</legend>
          <div className="flex flex-wrap gap-2">
            {WEEKDAYS.map((day, i) => (
              <label key={day} className={`cursor-pointer rounded-md border px-3 py-2 text-sm ${form.days.includes(i) ? 'border-pine bg-pine-tint text-pine' : 'border-paper-line'}`}>
                <input className="sr-only" type="checkbox" checked={form.days.includes(i)} onChange={() => toggleDay(i)} />
                {day}
              </label>
            ))}
          </div>
        </fieldset>
        <div>
          <label className="label" htmlFor="c-start">Starts</label>
          <input id="c-start" className="field" type="time" required value={form.start_time} onChange={set('start_time')} />
        </div>
        <div>
          <label className="label" htmlFor="c-end">Ends</label>
          <input id="c-end" className="field" type="time" required value={form.end_time} onChange={set('end_time')} />
        </div>
        <div className="sm:col-span-2">
          <label className="label" htmlFor="c-loc">Room</label>
          <input id="c-loc" className="field" maxLength={120} value={form.location} onChange={set('location')} />
        </div>
        <div className="sm:col-span-6">
          <button type="submit" className="btn-primary" disabled={busy || form.days.length === 0}>{editingId ? 'Save changes' : 'Add class'}</button>
          {editingId && <button type="button" className="btn-ghost" onClick={cancelEdit} disabled={busy}>Cancel</button>}
        </div>
      </form>

      {!classes ? null : classes.length === 0 ? (
        <EmptyState title="No classes added">Add your weekly classes so the calendar can flag overlaps and free time.</EmptyState>
      ) : (
        <div className="space-y-4">
          {['1st', '2nd', 'mid_year'].map((term) => {
            const termClasses = classes.filter(c => (c.semester || '1st') === term)
            const years = [...new Set(termClasses.map(c => Number(c.year_level) || 1))].sort((a, b) => a - b)
            return <section key={term} className="rounded-md border border-paper-line p-3">
            <h3 className="mb-2 font-semibold">{{ '1st': '1st Semester', '2nd': '2nd Semester', mid_year: 'Mid Year' }[term]}</h3>
            {years.map(year => <div key={year} className="mb-3">
            <h4 className="mb-2 text-sm font-medium text-ink-soft">Year {year}</h4>
            {WEEKDAYS.map((day, i) => {
              const todays = termClasses.filter(c => (Number(c.year_level) || 1) === year && c.day_of_week === i)
              if (!todays.length) return null
              return <div key={day} className="mb-2">
                <h4 className="text-sm font-semibold text-ink-soft">{day}</h4>
                <ul className="mt-1 divide-y divide-paper-line rounded-md border border-paper-line">{todays.map(c => <li key={c.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                  <span className="w-36 shrink-0 text-ink-soft">{fmtTime(hhmm(c.start_time))} to {fmtTime(hhmm(c.end_time))}</span>
                  <span className="min-w-0 flex-1 truncate"><strong>{c.course_code ? `${c.course_code} ` : ''}{c.title}</strong>{c.location && <span className="text-ink-mute"> in {c.location}</span>}</span>
                  <button type="button" onClick={() => edit(c)} className="rounded p-1.5 text-ink-mute hover:bg-paper" aria-label={`Edit ${c.title}`}><Pencil className="h-4 w-4" /></button>
                  <button type="button" onClick={() => remove(c)} className="rounded p-1.5 text-ink-mute hover:bg-pen-tint hover:text-pen" aria-label={`Delete ${c.title}`}><Trash2 className="h-4 w-4" /></button>
                </li>)}</ul>
              </div>
            })}
            </div>)}
            {!termClasses.length && <p className="text-sm text-ink-mute">No classes in this semester.</p>}
          </section>})}
        </div>
      )}
    </section>
  )
}

function PasswordForm() {
  const { changePassword } = useAuth()
  const [form, setForm] = useState({ current: '', next: '', confirm: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)
  const set = (key) => (e) => {
    setSaved(false)
    setForm((f) => ({ ...f, [key]: e.target.value }))
  }
  const mismatch = form.confirm !== '' && form.confirm !== form.next

  async function submit(e) {
    e.preventDefault()
    setError(null)
    if (form.next.length < MIN_PASSWORD_LENGTH) {
      return setError(`New password must be at least ${MIN_PASSWORD_LENGTH} characters.`)
    }
    if (form.next !== form.confirm) return setError('New passwords do not match.')
    if (form.next === form.current) return setError('New password must be different from your current one.')
    setBusy(true)
    const { error: err } = await changePassword(form.current, form.next)
    setBusy(false)
    if (err) return setError(err.message)
    setForm({ current: '', next: '', confirm: '' })
    setSaved(true)
  }

  return (
    <form onSubmit={submit} className="panel space-y-4 p-5">
      <div>
        <h2 className="text-xl font-semibold">Change password</h2>
        <p className="text-sm text-ink-mute">Enter your current password to confirm it is you.</p>
      </div>
      <ErrorNote message={error} />
      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label className="label" htmlFor="pw-current">Current password</label>
          <input id="pw-current" type="password" className="field" required autoComplete="current-password" value={form.current} onChange={set('current')} />
        </div>
        <div>
          <label className="label" htmlFor="pw-new">New password</label>
          <input id="pw-new" type="password" className="field" required minLength={MIN_PASSWORD_LENGTH} autoComplete="new-password" value={form.next} onChange={set('next')} />
          <p className="mt-1 text-xs text-ink-mute">At least {MIN_PASSWORD_LENGTH} characters.</p>
        </div>
        <div>
          <label className="label" htmlFor="pw-confirm">Confirm new password</label>
          <input id="pw-confirm" type="password" className="field" required autoComplete="new-password" aria-invalid={mismatch} value={form.confirm} onChange={set('confirm')} />
          {mismatch && <p className="mt-1 text-xs text-pen">Passwords do not match.</p>}
        </div>
      </div>
      <div className="flex items-center gap-3">
        <button type="submit" className="btn-primary" disabled={busy}>Update password</button>
        {saved && <span role="status" className="text-sm text-pine">Password updated</span>}
      </div>
    </form>
  )
}

export default function Profile() {
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-bold">Profile</h1>
      <ProfileForm />
      <ClassSchedule />
      <PasswordForm />
    </div>
  )
}
