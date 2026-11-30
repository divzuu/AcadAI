"""Combines the snapshot with the rules engine and renders compact context for Gemini."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from zoneinfo import ZoneInfo

from ..models import PriorityResult, TaskOut, TaskRow
from ..rules.priority import score_task
from ..rules.schedule import Analysis, analyze
from .snapshot import Snapshot


@dataclass
class Plan:
    snapshot: Snapshot
    analysis: Analysis
    scored: list[tuple[TaskRow, PriorityResult]]  # open tasks, highest priority first


def to_task_out(task: TaskRow, result: PriorityResult) -> TaskOut:
    return TaskOut.model_validate(
        {
            **task.model_dump(),
            "priority_score": result.score,
            "priority_label": result.label,
            "priority_reasons": result.reasons,
            "is_overdue": result.is_overdue,
        }
    )


def build_plan(snap: Snapshot, days: int = 14) -> Plan:
    start = snap.today
    end = start + timedelta(days=days - 1)
    p = snap.profile
    analysis = analyze(
        tasks=snap.tasks,
        classes=snap.classes,
        tz=snap.tz,
        now=snap.now,
        start=start,
        end=end,
        study_start=p.study_start,
        study_end=p.study_end,
        daily_study_hours=p.daily_study_hours,
    )
    scored = [
        (t, score_task(t, snap.now, p.daily_study_hours)) for t in snap.tasks if t.status != "done"
    ]
    scored.sort(key=lambda pair: (-pair[1].score, pair[0].due_at))
    return Plan(snapshot=snap, analysis=analysis, scored=scored)


def task_brief(task: TaskRow, result: PriorityResult, tz: ZoneInfo) -> dict:
    local = task.due_at.astimezone(tz)
    done = sum(1 for s in task.subtasks if s.is_done)
    return {
        "id": str(task.id),
        "title": task.title,
        "category": task.category,
        "urgency": task.urgency,
        "course": task.course,
        "status": task.status,
        "due_local": local.strftime("%a %Y-%m-%d %H:%M"),
        "estimated_hours": task.estimated_hours,
        "remaining_hours": task.remaining_hours,
        "subtasks_done": f"{done}/{len(task.subtasks)}" if task.subtasks else None,
        "priority_score": result.score,
        "priority_label": result.label,
        "priority_reasons": result.reasons,
    }


def free_slot_strings(plan: Plan, days: int = 7) -> dict[str, list[str]]:
    today = plan.snapshot.today
    out: dict[str, list[str]] = {}
    for day, slots in sorted(plan.analysis.slots.items()):
        if (day - today).days >= days:
            break
        out[day.isoformat()] = [f"{a:%H:%M}-{b:%H:%M}" for a, b in slots]
    return out


def build_context(plan: Plan, max_tasks: int = 15, days: int = 7) -> dict:
    """JSON-serialisable view of the student's real data. Treated strictly as data by the prompts."""
    snap = plan.snapshot
    p = snap.profile
    today = snap.today
    classes = [
        f"{e.start:%a %Y-%m-%d} {e.start_time}-{e.end_time} {e.course + ' ' if e.course else ''}{e.title}"
        + (f" ({e.location})" if e.location else "")
        for e in plan.analysis.events
        if e.kind == "class" and (e.start.date() - today).days < days
    ]
    return {
        "today": f"{today:%a %Y-%m-%d}",
        "now_local": snap.now.astimezone(snap.tz).strftime("%H:%M"),
        "timezone": p.timezone,
        "student": {
            "name": p.full_name or None,
            "program": p.program,
            "year_level": p.year_level,
            "study_window": f"{p.study_start:%H:%M}-{p.study_end:%H:%M}",
            "preferred_daily_study_hours": p.daily_study_hours,
        },
        "open_tasks": [task_brief(t, r, snap.tz) for t, r in plan.scored[:max_tasks]],
        "open_task_count": len(plan.scored),
        "classes_next_days": classes,
        "free_study_slots": free_slot_strings(plan, days),
        "schedule_conflicts": [f"[{c.severity}] {c.message}" for c in plan.analysis.conflicts[:12]],
        "heavy_weeks": [
            f"Week of {w.week_start}: {w.reason}" for w in plan.analysis.heavy_weeks
        ],
    }
