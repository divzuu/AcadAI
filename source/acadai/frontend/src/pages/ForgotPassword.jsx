import { useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { supabaseConfigured } from '../lib/supabase'
import { ErrorNote } from '../components/ui'
import AuthCard from '../components/AuthCard'

export default function ForgotPassword() {
  const { session, requestPasswordReset } = useAuth()
  const [email, setEmail] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [sent, setSent] = useState(false)

  if (session) return <Navigate to="/" replace />

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    const { error: err } = await requestPasswordReset(email.trim())
    setBusy(false)
    if (err) return setError(err.message)
    setSent(true)
  }

  if (sent) {
    return (
      <AuthCard title="Check your email">
        {/* Same message whether or not the address has an account, so this page can't be used to look up users. */}
        <p role="status" className="text-sm text-ink-soft">
          If an account exists for <strong>{email.trim()}</strong>, we sent a link to reset your password. It can take a
          minute to arrive, so check your spam folder too.
        </p>
        <div className="flex items-center justify-between text-sm">
          <button type="button" className="font-semibold text-brand underline" onClick={() => setSent(false)}>
            Use a different email
          </button>
          <Link to="/login" className="font-semibold text-brand underline">Back to sign in</Link>
        </div>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Forgot your password?">
      <form onSubmit={submit} className="space-y-4">
        <p className="text-sm text-ink-soft">Enter your account email and we will send you a link to choose a new password.</p>
        {!supabaseConfigured && <ErrorNote message="Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY." />}
        <ErrorNote message={error} />
        <div>
          <label className="label" htmlFor="reset-email">Email</label>
          <input
            id="reset-email"
            type="email"
            className="field"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <button type="submit" className="btn-primary w-full" disabled={busy || !supabaseConfigured}>
          Send reset link
        </button>
        <p className="text-center text-sm">
          <Link to="/login" className="font-semibold text-brand underline">Back to sign in</Link>
        </p>
      </form>
    </AuthCard>
  )
}
