import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { supabase } from '../lib/supabase'
import { MIN_PASSWORD_LENGTH } from '../lib/constants'
import { ErrorNote, Spinner } from '../components/ui'
import AuthCard from '../components/AuthCard'

// Opened from the link in the reset email. Supabase turns the link into a short-lived session,
// so the page only needs to check that a session exists before showing the form.
export default function ResetPassword() {
  const { setNewPassword } = useAuth()
  const [status, setStatus] = useState('checking') // checking | ready | invalid | done
  const [form, setForm] = useState({ password: '', confirm: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    let active = true
    // getSession() waits for supabase-js to finish reading the link from the URL.
    supabase.auth.getSession().then(({ data }) => {
      if (active) setStatus((s) => (s === 'checking' ? (data.session ? 'ready' : 'invalid') : s))
    })
    return () => {
      active = false
    }
  }, [])

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  async function submit(e) {
    e.preventDefault()
    setError(null)
    if (form.password.length < MIN_PASSWORD_LENGTH) {
      return setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters.`)
    }
    if (form.password !== form.confirm) return setError('Passwords do not match.')
    setBusy(true)
    const { error: err } = await setNewPassword(form.password)
    setBusy(false)
    if (err) return setError(err.message)
    setStatus('done')
  }

  if (status === 'checking') {
    return (
      <AuthCard title="Reset password">
        <Spinner label="Checking your link" />
      </AuthCard>
    )
  }

  if (status === 'invalid') {
    return (
      <AuthCard title="Link expired">
        <p className="text-sm text-ink-soft">
          This reset link is invalid or has expired. Reset links work once and only for a short time.
        </p>
        <Link to="/forgot-password" className="btn-primary w-full">Send a new link</Link>
      </AuthCard>
    )
  }

  if (status === 'done') {
    return (
      <AuthCard title="Password updated">
        <p role="status" className="text-sm text-ink-soft">Your password has been changed and you are signed in.</p>
        <Link to="/" className="btn-primary w-full">Continue to AcadAI</Link>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Choose a new password">
      <form onSubmit={submit} className="space-y-4">
        <ErrorNote message={error} />
        <div>
          <label className="label" htmlFor="new-password">New password</label>
          <input
            id="new-password"
            type="password"
            className="field"
            required
            minLength={MIN_PASSWORD_LENGTH}
            autoComplete="new-password"
            value={form.password}
            onChange={set('password')}
          />
          <p className="mt-1 text-xs text-ink-mute">At least {MIN_PASSWORD_LENGTH} characters.</p>
        </div>
        <div>
          <label className="label" htmlFor="confirm-new-password">Confirm new password</label>
          <input
            id="confirm-new-password"
            type="password"
            className="field"
            required
            autoComplete="new-password"
            aria-invalid={form.confirm !== '' && form.confirm !== form.password}
            value={form.confirm}
            onChange={set('confirm')}
          />
          {form.confirm !== '' && form.confirm !== form.password && (
            <p className="mt-1 text-xs text-pen">Passwords do not match.</p>
          )}
        </div>
        <button type="submit" className="btn-primary w-full" disabled={busy}>Update password</button>
      </form>
    </AuthCard>
  )
}
