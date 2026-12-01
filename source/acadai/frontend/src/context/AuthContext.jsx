import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { supabase } from '../lib/supabase'
import { api } from '../lib/api'
import { setTimezone } from '../lib/time'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [profileError, setProfileError] = useState(null)

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session)
      if (!data.session) setLoading(false)
    })
    const { data: sub } = supabase.auth.onAuthStateChange((_event, next) => {
      setSession(next)
      if (!next) {
        setProfile(null)
        setLoading(false)
      }
    })
    return () => sub.subscription.unsubscribe()
  }, [])

  const userId = session?.user?.id
  const loadProfile = useCallback(async () => {
    setLoading(true)
    try {
      const p = await api.profile.get()
      setTimezone(p.timezone)
      setProfile(p)
      setProfileError(null)
    } catch (e) {
      setProfileError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (userId) loadProfile()
  }, [userId, loadProfile])

  const value = useMemo(
    () => ({
      session,
      user: session?.user ?? null,
      profile,
      loading,
      profileError,
      retryProfile: loadProfile,
      signIn: (email, password) => supabase.auth.signInWithPassword({ email, password }),
      signUp: (email, password, fullName) =>
        supabase.auth.signUp({ email, password, options: { data: { full_name: fullName } } }),
      signOut: () => supabase.auth.signOut(),
      // Emails a reset link. The link opens /reset-password with a short-lived recovery session.
      requestPasswordReset: (email) =>
        supabase.auth.resetPasswordForEmail(email, { redirectTo: `${window.location.origin}/reset-password` }),
      // Used on /reset-password (recovery session) to save the new password.
      setNewPassword: (password) => supabase.auth.updateUser({ password }),
      // Used from Profile: re-checks the current password, then saves the new one.
      changePassword: async (currentPassword, newPassword) => {
        const email = session?.user?.email
        if (!email) return { error: new Error('You are not signed in.') }
        const { error: verifyError } = await supabase.auth.signInWithPassword({ email, password: currentPassword })
        if (verifyError) {
          const wrong = verifyError.code === 'invalid_credentials' || /invalid login credentials/i.test(verifyError.message)
          return { error: wrong ? new Error('Your current password is incorrect.') : verifyError }
        }
        return supabase.auth.updateUser({ password: newPassword })
      },
      updateProfile: async (patch) => {
        const next = await api.profile.update(patch)
        setTimezone(next.timezone)
        setProfile(next)
        return next
      },
    }),
    [session, profile, loading, profileError, loadProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
