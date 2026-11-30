import { AlertTriangle, CalendarClock, Layers } from 'lucide-react'
import { fmtDay } from '../lib/time'

const SEVERITY = {
  high: 'border-pen bg-pen-tint',
  medium: 'border-amberink bg-amberink-tint',
  low: 'border-paper-line bg-paper-sunk',
}
const ICONS = {
  class_overlap: CalendarClock,
  exam_overlap: AlertTriangle,
  tight_turnaround: CalendarClock,
  overloaded_day: Layers,
}

export default function ConflictList({ conflicts, heavyWeeks = [], emptyText = 'No conflicts or heavy weeks ahead.' }) {
  if (!conflicts.length && !heavyWeeks.length) return <p className="text-sm text-ink-soft">{emptyText}</p>
  return (
    <ul className="space-y-2">
      {heavyWeeks.map((w) => (
        <li key={w.week_start} className={`flex gap-2 rounded border-l-4 px-3 py-2 text-sm ${SEVERITY[w.severity]}`}>
          <Layers className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            <strong>Heavy week of {fmtDay(w.week_start)}.</strong> {w.reason}.
          </span>
        </li>
      ))}
      {conflicts.map((c, i) => {
        const Icon = ICONS[c.type] ?? AlertTriangle
        return (
          <li key={`${c.type}-${c.date}-${i}`} className={`flex gap-2 rounded border-l-4 px-3 py-2 text-sm ${SEVERITY[c.severity]}`}>
            <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{c.message}</span>
          </li>
        )
      })}
    </ul>
  )
}
