import { useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { supabaseConfigured } from '../lib/supabase'
import { MIN_PASSWORD_LENGTH } from '../lib/constants'
import { ErrorNote } from '../components/ui'

export default function Login() {
  const { session, signIn, signUp } = useAuth()
  const [mode, setMode] = useState('signin')
  const [form, setForm] = useState({ firstName: '', lastName: '', email: '', password: '', confirm: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [notice, setNotice] = useState(null)
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)

  if (session) return <Navigate to="/" replace />
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))
  const signingUp = mode === 'signup'

  async function submit(e) {
    e.preventDefault()
    setError(null)
    setNotice(null)
    if (signingUp && form.password !== form.confirm) {
      return setError('Passwords do not match.')
    }
    setBusy(true)
    const { data, error: err } = signingUp
      ? await signUp(form.email.trim(), form.password, `${form.firstName.trim()} ${form.lastName.trim()}`.trim())
      : await signIn(form.email.trim(), form.password)
    setBusy(false)
    if (err) return setError(err.message)
    if (signingUp && !data.session) {
      setNotice('Check your email to confirm your account, then sign in.')
      setForm((f) => ({ ...f, confirm: '' }))
      setMode('signin')
    }
  }

  return (
    <div className="grid min-h-screen md:grid-cols-2">
      <section className="flex flex-col justify-between bg-ink p-8 text-white md:p-12">
        <p className="font-display text-2xl font-bold">AcadAI</p>
        <div className="my-12 max-w-md">
          <h1 className="text-4xl font-bold leading-tight md:text-5xl">Know what to study next, and when you can fit it in.</h1>
          <p className="mt-4 text-white/75">
            Track every assignment, quiz and exam, see where your classes and deadlines collide, and get a plan built from your
            real schedule.
          </p>
        </div>
        <p className="text-sm text-white/50">Scores and conflict checks are rule-based and predictable. AI writes the advice.</p>
      </section>

      <section className="flex items-center justify-center p-6 md:p-12">
        <form onSubmit={submit} className="w-full max-w-sm space-y-4">
          <h2 className="text-2xl font-semibold">{signingUp ? 'Create your account' : 'Sign in'}</h2>
          {!supabaseConfigured && <ErrorNote message="Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY." />}
          <ErrorNote message={error} />
          {notice && <p role="status" className="rounded-md bg-pine-tint px-3 py-2 text-sm text-pine">{notice}</p>}
          {signingUp && (
            <div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="label" htmlFor="first-name">First name</label>
                  <input id="first-name" className="field" required maxLength={60} autoComplete="given-name" value={form.firstName} onChange={set('firstName')} />
                </div>
                <div>
                  <label className="label" htmlFor="last-name">Last name</label>
                  <input id="last-name" className="field" required maxLength={60} autoComplete="family-name" value={form.lastName} onChange={set('lastName')} />
                </div>
              </div>
            </div>
          )}
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" type="email" className="field" required autoComplete="email" value={form.email} onChange={set('email')} />
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <div className="relative">
            <input
              id="password"
              type={showPassword ? 'text' : 'password'}
              className="field pr-16"
              required
              minLength={MIN_PASSWORD_LENGTH}
              autoComplete={signingUp ? 'new-password' : 'current-password'}
              value={form.password}
              onChange={set('password')}
            />
            <button type="button" className="absolute inset-y-0 right-3 text-sm font-semibold text-brand" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword}>{showPassword ? 'Hide' : 'Show'}</button>
            </div>
            {signingUp && <p className="mt-1 text-xs text-ink-mute">At least {MIN_PASSWORD_LENGTH} characters.</p>}
            {!signingUp && (
              <p className="mt-1 text-right text-sm">
                <Link to="/forgot-password" className="font-semibold text-brand underline">Forgot password?</Link>
              </p>
            )}
          </div>
          {signingUp && (
            <div>
              <label className="label" htmlFor="confirm">Confirm password</label>
              <div className="relative">
              <input
                id="confirm"
                type={showConfirm ? 'text' : 'password'}
                className="field pr-16"
                required
                autoComplete="new-password"
                aria-invalid={form.confirm !== '' && form.confirm !== form.password}
                value={form.confirm}
                onChange={set('confirm')}
              />
              <button type="button" className="absolute inset-y-0 right-3 text-sm font-semibold text-brand" onClick={() => setShowConfirm((v) => !v)} aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'} aria-pressed={showConfirm}>{showConfirm ? 'Hide' : 'Show'}</button>
              </div>
              {form.confirm !== '' && form.confirm !== form.password && (
                <p className="mt-1 text-xs text-pen">Passwords do not match.</p>
              )}
            </div>
          )}
          <button type="submit" className="btn-primary w-full" disabled={busy || !supabaseConfigured}>
            {signingUp ? 'Create account' : 'Sign in'}
          </button>
          <p className="text-center text-sm text-ink-soft">
            {signingUp ? 'Already have an account?' : 'New to AcadAI?'}{' '}
            <button type="button" className="font-semibold text-brand underline" onClick={() => { setMode(signingUp ? 'signin' : 'signup'); setError(null); setForm((f) => ({ ...f, confirm: '' })) }}>
              {signingUp ? 'Sign in' : 'Create an account'}
            </button>
          </p>
        </form>
      </section>
    </div>
  )
}
