"""Loads one student's data (as that student, so RLS applies) into a single snapshot."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from ..db import SupabaseREST
from ..models import ClassRow, Profile, TaskRow
from ..security import CurrentUser

# PostgREST resource embedding: one query returns each task with its subtasks.
TASK_SELECT = "*,subtasks(id,task_id,title,is_done,position,estimated_hours)"
TASK_LIMIT = 1000


@dataclass
class Snapshot:
    profile: Profile
    classes: list[ClassRow]
    tasks: list[TaskRow]
    now: datetime  # timezone-aware UTC

    @property
    def tz(self) -> ZoneInfo:
        return self.profile.tz

    @property
    def today(self) -> date:
        return self.now.astimezone(self.tz).date()


async def get_or_create_profile(db: SupabaseREST, user: CurrentUser) -> Profile:
    params = {"select": "*", "id": f"eq.{user.id}"}
    rows = await db.select("profiles", user.token, params)
    if not rows:
        # Normally created by the auth trigger; this covers accounts that pre-date it.
        await db.insert("profiles", user.token, {"id": user.id}, ignore_duplicates=True)
        rows = await db.select("profiles", user.token, params)
    return Profile.model_validate(rows[0])


async def fetch_tasks(db: SupabaseREST, user: CurrentUser, extra: dict[str, str] | None = None) -> list[TaskRow]:
    params = {
        "select": TASK_SELECT,
        "subtasks.order": "position.asc",
        "order": "due_at.asc",
        "limit": str(TASK_LIMIT),
        **(extra or {}),
    }
    rows = await db.select("tasks", user.token, params)
    return [TaskRow.model_validate(r) for r in rows]


async def load_snapshot(db: SupabaseREST, user: CurrentUser) -> Snapshot:
    profile, class_rows, tasks = await asyncio.gather(
        get_or_create_profile(db, user),
        db.select(
            "class_schedules",
            user.token,
            {"select": "*", "order": "day_of_week.asc,start_time.asc"},
        ),
        fetch_tasks(db, user),
    )
    return Snapshot(
        profile=profile,
        classes=[ClassRow.model_validate(r) for r in class_rows],
        tasks=tasks,
        now=datetime.now(timezone.utc),
    )
