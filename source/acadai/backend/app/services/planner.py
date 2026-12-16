"""Combines the snapshot with the rules engine and renders compact context for Ollama."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from zoneinfo import ZoneInfo

from ..models import PriorityItem, PriorityResult, RecommendationsOut, StudyBlockOut, TaskOut, TaskRow
from ..rules.priority import score_task
from ..rules.recommend import STUDY_BREAK_MINUTES, block_fits, plan_study_blocks
from ..rules.schedule import Analysis, analyze
from .snapshot import Snapshot

STUDY_PLAN_DAYS = 14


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


def build_plan(snap: Snapshot, days: int = STUDY_PLAN_DAYS) -> Plan:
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


def build_study_plan(plan: Plan) -> RecommendationsOut:
    top_tasks = plan.scored[:8]
    priorities = [
        PriorityItem(
            task_id=str(task.id), title=task.title, rank=rank,
            score=result.score, label=result.label, reason="; ".join(result.reasons[:2]),
        )
        for rank, (task, result) in enumerate(top_tasks, start=1)
    ]
    end = plan.snapshot.today + timedelta(days=STUDY_PLAN_DAYS)
    slots = {day: free for day, free in plan.analysis.slots.items() if day < end}
    blocks: list[StudyBlockOut] = []
    previous_end = None
    break_duration = timedelta(minutes=STUDY_BREAK_MINUTES)
    for task, start, finish in plan_study_blocks([task for task, _ in top_tasks], slots, plan.snapshot.tz):
        break_before_minutes = 0
        if (
            previous_end is not None
            and start - previous_end == break_duration
            and block_fits(start.date(), previous_end, start, slots)
        ):
            break_before_minutes = STUDY_BREAK_MINUTES
        blocks.append(
            StudyBlockOut(
                task_id=str(task.id), task_title=task.title, date=start.date(),
                start=f"{start:%H:%M}", end=f"{finish:%H:%M}", focus=f"Work on {task.title}",
                break_before_minutes=break_before_minutes,
            )
        )
        previous_end = finish
    warnings = [conflict.message for conflict in plan.analysis.conflicts if conflict.date < end][:3]
    summary = "You have no open tasks. Add a task to get recommendations."
    if priorities:
        first = priorities[0]
        summary = f"Start with {first.title}: {first.reason}."
    return RecommendationsOut(source="rules", summary=summary, priorities=priorities, study_blocks=blocks, warnings=warnings)


def task_brief(task: TaskRow, result: PriorityResult, tz: ZoneInfo) -> dict:
    local = task.due_at.astimezone(tz)
    done = sum(1 for s in task.subtasks if s.is_done)
    return {
        "id": str(task.id),
        "title": task.title,
        "category": task.category,
        "task_type": task.task_type,
        "grade_weight": task.grade_weight,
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


def build_chat_context(plan: Plan) -> dict:
    """Share task field names once to shorten the chat prompt."""
    context = build_context(plan)
    tasks = context["open_tasks"]
    columns = [key for key in tasks[0] if key != "id"] if tasks else []
    context["open_tasks"] = {
        "columns": columns,
        "rows": [[task[column] for column in columns] for task in tasks],
    }
    return context
