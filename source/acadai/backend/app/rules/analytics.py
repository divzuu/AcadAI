"""Deterministic productivity metrics for the dashboard."""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ..models import CategoryStat, Metrics, SeriesPoint, TaskRow


def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def compute_metrics(tasks: list[TaskRow], now: datetime) -> Metrics:
    done = [t for t in tasks if t.status == "done"]
    open_ = [t for t in tasks if t.status != "done"]
    horizon = now + timedelta(days=7)
    on_time = sum(1 for t in done if t.completed_at and t.completed_at <= t.due_at)
    return Metrics(
        total_tasks=len(tasks),
        completed_tasks=len(done),
        open_tasks=len(open_),
        overdue_tasks=sum(1 for t in open_ if t.due_at < now),
        due_next_7_days=sum(1 for t in open_ if now <= t.due_at <= horizon),
        completion_rate=_pct(len(done), len(tasks)),
        on_time_rate=_pct(on_time, len(done)),
        hours_completed=round(sum(t.estimated_hours for t in done), 1),
        hours_remaining=round(sum(t.remaining_hours for t in open_), 1),
    )


def completion_series(tasks: list[TaskRow], tz: ZoneInfo, today: date, days: int = 14) -> list[SeriesPoint]:
    completed = Counter(t.completed_at.astimezone(tz).date() for t in tasks if t.completed_at)
    due = Counter(t.due_at.astimezone(tz).date() for t in tasks)
    return [
        SeriesPoint(date=d, completed=completed.get(d, 0), due=due.get(d, 0))
        for d in (today - timedelta(days=i) for i in range(days - 1, -1, -1))
    ]


def category_breakdown(tasks: list[TaskRow]) -> list[CategoryStat]:
    totals: Counter[str] = Counter(t.category for t in tasks)
    done: Counter[str] = Counter(t.category for t in tasks if t.status == "done")
    return [
        CategoryStat(category=c, total=n, completed=done.get(c, 0))  # type: ignore[arg-type]
        for c, n in sorted(totals.items(), key=lambda kv: -kv[1])
    ]
