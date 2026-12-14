import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ErrorNote, Spinner } from './ui'

export default function ProtectedRoute() {
  const { session, loading, profile, profileError, retryProfile } = useAuth()
  if (loading) return <Spinner label="Loading your planner" />
  if (!session) return <Navigate to="/login" replace />
  if (!profile) {
    return (
      <div className="mx-auto max-w-md p-6">
        <ErrorNote message={profileError || 'Could not load your profile.'} onRetry={retryProfile} />
      </div>
    )
  }
  return <Outlet />
}
