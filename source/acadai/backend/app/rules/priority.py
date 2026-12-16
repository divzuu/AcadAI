"""Deterministic task priority scoring (0-100). No ML, no randomness.

score = deadline (0-40) + task type (0-20) + grade weight (0-15) + workload (0-10) + effort pressure (0-15)

* Deadline proximity decays exponentially (half-life 48h); overdue tasks get the maximum.
* Effort pressure compares the work still needed with the study hours available before the
  deadline (days left x the student's daily study hours).
"""
from __future__ import annotations

import math
from datetime import datetime

from ..models import PriorityResult, TaskRow

W_DEADLINE = 40.0
W_EFFORT = 15.0
DEADLINE_HALF_LIFE_HOURS = 48.0

URGENCY_POINTS = {"low": 0.0, "medium": 5.0, "high": 10.0, "critical": 15.0}
TYPE_POINTS = {"exam": 20.0, "project_submission": 18.0, "quiz": 17.0, "presentation": 16.0,
               "lab": 15.0, "assignment": 13.0, "discussion": 8.0, "reading": 5.0, "other": 10.0}


def label_for(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 35:
        return "medium"
    return "low"


def humanize_hours(hours: float) -> str:
    hours = abs(hours)
    if hours < 1:
        return f"{max(1, round(hours * 60))} min"
    if hours < 48:
        return f"{round(hours)} h"
    return f"{round(hours / 24)} days"


def score_task(task: TaskRow, now: datetime, daily_study_hours: float = 3.0) -> PriorityResult:
    if task.status == "done":
        return PriorityResult(score=0.0, label="done", reasons=["Completed"])

    hours_left = (task.due_at - now).total_seconds() / 3600
    overdue = hours_left <= 0

    deadline = W_DEADLINE if overdue else W_DEADLINE * 0.5 ** (hours_left / DEADLINE_HALF_LIFE_HOURS)
    workload = URGENCY_POINTS[task.urgency] * (10.0 / 15.0)
    task_type = TYPE_POINTS[task.task_type]
    grade_weight = 7.5 if task.grade_weight is None else 15.0 * task.grade_weight / 100.0

    remaining = task.remaining_hours
    days_left = 1 if overdue else max(1, math.ceil(hours_left / 24))
    available = days_left * max(daily_study_hours, 0.5)
    ratio = remaining / available
    effort = W_EFFORT * min(1.0, ratio)

    score = round(min(100.0, deadline + task_type + grade_weight + workload + effort), 1)

    reasons: list[str] = []
    if overdue:
        reasons.append(f"Overdue by {humanize_hours(hours_left)}")
    else:
        reasons.append(f"Due in {humanize_hours(hours_left)}")
    if task.urgency in ("high", "critical"):
        workload = "heavy" if task.urgency == "high" else "critical"
        reasons.append(f"Marked {workload} workload")
    if task.task_type in ("exam", "project_submission", "quiz"):
        reasons.append(f"{task.task_type.replace('_', ' ').title()} has higher assessment impact")
    if task.grade_weight is not None:
        reasons.append(f"Counts for {task.grade_weight:g}% of the course grade")
    if ratio >= 0.5:
        reasons.append(
            f"About {remaining:g} h of work left with roughly {available:g} h of study time available"
        )

    return PriorityResult(
        score=score,
        label=label_for(score),  # type: ignore[arg-type]
        reasons=reasons,
        is_overdue=overdue,
        hours_left=round(hours_left, 1),
    )
