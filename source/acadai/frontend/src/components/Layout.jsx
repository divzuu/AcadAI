import { NavLink, Outlet } from 'react-router-dom'
import { CalendarDays, LayoutDashboard, ListChecks, LogOut, MessageSquareText, UserRound } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/tasks', label: 'Tasks', icon: ListChecks },
  { to: '/calendar', label: 'Calendar', icon: CalendarDays },
  { to: '/assistant', label: 'Assistant', icon: MessageSquareText },
  { to: '/profile', label: 'Profile', icon: UserRound },
]

export default function Layout() {
  const { profile, user, signOut } = useAuth()
  const name = profile?.full_name || user?.email

  return (
    <div className="min-h-screen md:flex">
      <aside className="bg-ink text-white md:fixed md:inset-y-0 md:flex md:w-56 md:flex-col">
        <div className="flex items-center justify-between px-4 py-3 md:block md:px-5 md:py-6">
          <p className="font-display text-xl font-bold">AcadAI</p>
          <button type="button" onClick={signOut} className="flex items-center gap-1.5 text-sm text-white/70 hover:text-white md:hidden">
            <LogOut className="h-4 w-4" aria-hidden="true" /> Sign out
          </button>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-1 md:flex-col md:overflow-visible md:pb-0">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex shrink-0 items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                  isActive ? 'bg-white/15 text-white' : 'text-white/70 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="hidden border-t border-white/10 p-4 md:block">
          <p className="truncate text-sm text-white/80">{name}</p>
          <button type="button" onClick={signOut} className="mt-2 flex items-center gap-1.5 text-sm text-white/60 hover:text-white">
            <LogOut className="h-4 w-4" aria-hidden="true" /> Sign out
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-4 py-6 md:ml-56 md:px-8 md:py-8">
        <div className="mx-auto max-w-6xl">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
