"""Deterministic task priority scoring (0-100). No ML, no randomness.

score = deadline proximity (0-45) + urgency (0-20) + category (0-15) + effort pressure (0-20)

* Deadline proximity decays exponentially (half-life 48h); overdue tasks get the maximum.
* Effort pressure compares the work still needed with the study hours available before the
  deadline (days left x the student's daily study hours).
"""
from __future__ import annotations

import math
from datetime import datetime

from ..models import PriorityResult, TaskRow

W_DEADLINE = 45.0
W_EFFORT = 20.0
DEADLINE_HALF_LIFE_HOURS = 48.0

URGENCY_POINTS = {"low": 0.0, "medium": 7.0, "high": 14.0, "critical": 20.0}
CATEGORY_POINTS = {"exam": 15.0, "project": 12.0, "quiz": 10.0, "assignment": 8.0, "other": 3.0}
CATEGORY_LABEL = {
    "exam": "Exam",
    "project": "Project",
    "quiz": "Quiz",
    "assignment": "Assignment",
    "other": "Task",
}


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
    urgency = URGENCY_POINTS[task.urgency]
    category = CATEGORY_POINTS[task.category]

    remaining = task.remaining_hours
    days_left = 1 if overdue else max(1, math.ceil(hours_left / 24))
    available = days_left * max(daily_study_hours, 0.5)
    ratio = remaining / available
    effort = W_EFFORT * min(1.0, ratio)

    score = round(min(100.0, deadline + urgency + category + effort), 1)

    reasons: list[str] = []
    if overdue:
        reasons.append(f"Overdue by {humanize_hours(hours_left)}")
    else:
        reasons.append(f"Due in {humanize_hours(hours_left)}")
    if task.urgency in ("high", "critical"):
        reasons.append(f"Marked {task.urgency} urgency")
    if task.category in ("exam", "project", "quiz"):
        reasons.append(f"{CATEGORY_LABEL[task.category]} carries extra weight")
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
