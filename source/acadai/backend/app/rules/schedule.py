"""Deterministic schedule analysis: events, overlaps, free time, workload and heavy weeks.

All datetimes handled here are *naive local* datetimes in the student's timezone.

Defaults chosen where the proposal is silent (all tunable constants below):
* Quizzes/exams are timed events that start at the task's due time (60 / 120 minutes).
  Assignments and projects are point-in-time deadlines.
* Remaining work for a task is spread evenly over the days from today to its due date.
* Daily capacity = free time inside the student's study window (minus classes and
  exams), capped at their preferred daily study hours.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..models import ClassRow, Conflict, DailyLoad, HeavyWeek, ScheduleEvent, TaskRow

EXAM_MINUTES = 120
QUIZ_MINUTES = 60
TIGHT_WINDOW = timedelta(hours=24)
HEAVY_WEEK_UTILIZATION = 0.85
HEAVY_WEEK_MIN_HOURS = 2.0
HEAVY_WEEK_DEADLINES = 4
MIN_SLOT_MINUTES = 30

Slot = tuple[datetime, datetime]


@dataclass
class Analysis:
    events: list[ScheduleEvent]
    conflicts: list[Conflict]
    daily_load: list[DailyLoad]
    heavy_weeks: list[HeavyWeek]
    slots: dict[date, list[Slot]] = field(default_factory=dict)


def daterange(start: date, end: date):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())  # weeks start on Monday


def _fmt_day(day: date) -> str:
    return day.strftime("%a %b %d").replace(" 0", " ")


def _hhmm(value: datetime) -> str:
    return value.strftime("%H:%M")


# --------------------------------------------------------------------------- events
def build_events(
    classes: list[ClassRow], tasks: list[TaskRow], tz: ZoneInfo, start: date, end: date
) -> list[ScheduleEvent]:
    events: list[ScheduleEvent] = []
    for day in daterange(start, end):
        for c in classes:
            if c.day_of_week == day.weekday():
                events.append(
                    ScheduleEvent(
                        id=f"class:{c.id}:{day.isoformat()}",
                        kind="class",
                        title=c.title,
                        start=datetime.combine(day, c.start_time),
                        end=datetime.combine(day, c.end_time),
                        course=c.course_code,
                        location=c.location,
                        semester=c.semester,
                        year_level=c.year_level,
                    )
                )
    for t in tasks:
        local = t.due_at.astimezone(tz).replace(tzinfo=None)
        if not (start <= local.date() <= end):
            continue
        if t.category in ("exam", "quiz"):
            kind, minutes = "exam", EXAM_MINUTES if t.category == "exam" else QUIZ_MINUTES
        else:
            kind, minutes = "deadline", 0
        events.append(
            ScheduleEvent(
                id=f"task:{t.id}",
                kind=kind,  # type: ignore[arg-type]
                title=t.title,
                start=local,
                end=local + timedelta(minutes=minutes),
                course=t.course,
                task_id=str(t.id),
                category=t.category,
                urgency=t.urgency,
                status=t.status,
                semester=t.semester,
                year_level=t.year_level,
            )
        )
    events.sort(key=lambda e: (e.start, e.end))
    return events


# --------------------------------------------------------------------------- conflicts
def detect_overlaps(events: list[ScheduleEvent]) -> list[Conflict]:
    """Classes/exams that overlap in time. Expects `events` sorted by start."""
    timed = [e for e in events if e.kind in ("class", "exam") and e.status != "done"]
    found: list[Conflict] = []
    for i, a in enumerate(timed):
        for b in timed[i + 1 :]:
            if b.start >= a.end:
                break  # sorted by start: nothing later can overlap `a`
            both_classes = a.kind == "class" and b.kind == "class"
            overlap_from = max(a.start, b.start)
            overlap_to = min(a.end, b.end)
            found.append(
                Conflict(
                    type="class_overlap" if both_classes else "exam_overlap",
                    severity="medium" if both_classes else "high",
                    date=overlap_from.date(),
                    message=(
                        f"{a.title} overlaps with {b.title} on {_fmt_day(overlap_from.date())} "
                        f"({_hhmm(overlap_from)}-{_hhmm(overlap_to)})"
                    ),
                    event_ids=[a.id, b.id],
                )
            )
    return found


def detect_tight_turnarounds(events: list[ScheduleEvent]) -> list[Conflict]:
    """Two or more open deadlines/exams starting within 24h of the first one in a group."""
    points = [e for e in events if e.kind in ("deadline", "exam") and e.status != "done"]
    found: list[Conflict] = []
    i = 0
    while i < len(points):
        j = i + 1
        while j < len(points) and points[j].start - points[i].start < TIGHT_WINDOW:
            j += 1
        group = points[i:j]
        if len(group) >= 2:
            names = ", ".join(e.title for e in group[:3])
            if len(group) > 3:
                names += f" +{len(group) - 3} more"
            found.append(
                Conflict(
                    type="tight_turnaround",
                    severity="high" if len(group) >= 3 or any(e.kind == "exam" for e in group) else "medium",
                    date=group[0].start.date(),
                    message=f"{len(group)} items due within 24 hours starting {_fmt_day(group[0].start.date())}: {names}",
                    event_ids=[e.id for e in group],
                )
            )
            i = j
        else:
            i += 1
    return found


# --------------------------------------------------------------------------- free time & load
def free_slots(
    day: date,
    window_start: time,
    window_end: time,
    busy: list[Slot],
    earliest: datetime | None = None,
    min_minutes: int = MIN_SLOT_MINUTES,
) -> list[Slot]:
    """Free intervals inside the study window after removing busy intervals."""
    cursor = datetime.combine(day, window_start)
    stop = datetime.combine(day, window_end)
    if earliest and earliest > cursor:
        cursor = earliest
    slots: list[Slot] = []
    for b_start, b_end in sorted(busy):
        if b_end <= cursor:
            continue
        if b_start >= stop:
            break
        if b_start > cursor:
            slots.append((cursor, b_start))
        cursor = max(cursor, b_end)
        if cursor >= stop:
            break
    if cursor < stop:
        slots.append((cursor, stop))
    minimum = timedelta(minutes=min_minutes)
    return [s for s in slots if s[1] - s[0] >= minimum]


def compute_daily_load(
    tasks: list[TaskRow], tz: ZoneInfo, today: date, start: date, end: date
) -> dict[date, float]:
    """Spread each open task's remaining hours evenly from today through its due date."""
    load: dict[date, float] = defaultdict(float)
    for t in tasks:
        remaining = t.remaining_hours
        if t.status == "done" or remaining <= 0:
            continue
        due_day = t.due_at.astimezone(tz).date()
        if due_day <= today:  # due today or overdue: all of it lands on today
            days, per_day = [today], remaining
        else:
            span = (due_day - today).days + 1
            per_day = remaining / span
            days = [today + timedelta(days=i) for i in range(span)]
        for d in days:
            if start <= d <= end:
                load[d] += per_day
    return load


def detect_heavy_weeks(
    tasks: list[TaskRow], tz: ZoneInfo, daily: list[DailyLoad], start: date, end: date, today: date
) -> list[HeavyWeek]:
    by_day = {d.date: d for d in daily}
    open_due = [t.due_at.astimezone(tz).date() for t in tasks if t.status != "done"]
    weeks: list[HeavyWeek] = []
    week = week_start(start)
    while week <= end:
        week_end = week + timedelta(days=6)
        counted = [by_day[d] for d in daterange(week, week_end) if d in by_day and d >= today]
        if counted:
            hours = sum(x.planned_hours for x in counted)
            capacity = sum(x.capacity_hours for x in counted)
            deadlines = sum(1 for d in open_due if week <= d <= week_end)
            overloaded = hours >= HEAVY_WEEK_MIN_HOURS and hours > capacity * HEAVY_WEEK_UTILIZATION
            crowded = deadlines >= HEAVY_WEEK_DEADLINES
            if overloaded or crowded:
                parts = []
                if overloaded:
                    parts.append(f"{hours:.1f} h of work planned vs {capacity:.1f} h of study time")
                if crowded:
                    parts.append(f"{deadlines} deadlines this week")
                weeks.append(
                    HeavyWeek(
                        week_start=week,
                        week_end=week_end,
                        planned_hours=round(hours, 1),
                        capacity_hours=round(capacity, 1),
                        deadline_count=deadlines,
                        severity="high" if hours > capacity or deadlines >= 6 else "medium",
                        reason="; ".join(parts),
                    )
                )
        week += timedelta(days=7)
    return weeks


# --------------------------------------------------------------------------- orchestration
def analyze(
    *,
    tasks: list[TaskRow],
    classes: list[ClassRow],
    tz: ZoneInfo,
    now: datetime,
    start: date,
    end: date,
    study_start: time,
    study_end: time,
    daily_study_hours: float,
) -> Analysis:
    now_local = now.astimezone(tz).replace(tzinfo=None)
    today = now_local.date()

    events = build_events(classes, tasks, tz, start, end)
    conflicts = detect_overlaps(events) + detect_tight_turnarounds(events)

    busy: dict[date, list[Slot]] = defaultdict(list)
    for e in events:
        if e.kind in ("class", "exam") and e.status != "done":
            busy[e.start.date()].append((e.start, e.end))

    load = compute_daily_load(tasks, tz, today, start, end)
    slots: dict[date, list[Slot]] = {}
    daily: list[DailyLoad] = []

    for day in daterange(start, end):
        if day < today:
            daily.append(DailyLoad(date=day, planned_hours=0, capacity_hours=0, utilization=0))
            continue
        earliest = now_local if day == today else None
        day_slots = free_slots(day, study_start, study_end, busy.get(day, []), earliest)
        slots[day] = day_slots
        free_hours = sum((b - a).total_seconds() for a, b in day_slots) / 3600
        capacity = round(min(free_hours, daily_study_hours), 2)
        planned = round(load.get(day, 0.0), 2)
        if capacity > 0:
            utilization = round(planned / capacity, 2)
        else:
            utilization = 9.99 if planned > 0 else 0.0
        daily.append(
            DailyLoad(date=day, planned_hours=planned, capacity_hours=capacity, utilization=utilization)
        )

        window_over_today = day == today and now_local.time() >= study_end
        if planned >= 0.5 and planned > capacity + 1e-9 and not (window_over_today and capacity == 0):
            if capacity == 0:
                message = f"{planned:.1f} h of work planned on {_fmt_day(day)} but no free study time"
            else:
                message = (
                    f"{planned:.1f} h of work planned on {_fmt_day(day)} "
                    f"vs {capacity:.1f} h of free study time"
                )
            conflicts.append(
                Conflict(
                    type="overloaded_day",
                    severity="high" if capacity == 0 or planned > capacity * 1.5 else "medium",
                    date=day,
                    message=message,
                )
            )

    conflicts.sort(key=lambda c: (c.date, c.type, c.message))
    heavy = detect_heavy_weeks(tasks, tz, daily, start, end, today)
    return Analysis(events=events, conflicts=conflicts, daily_load=daily, heavy_weeks=heavy, slots=slots)
