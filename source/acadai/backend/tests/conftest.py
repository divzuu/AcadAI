from datetime import datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.models import ClassRow, TaskRow

TZ = ZoneInfo("Asia/Manila")
# Monday 2026-11-30, 08:00 local (UTC+8) = 00:00 UTC
NOW = datetime(2026, 11, 30, 0, 0, tzinfo=timezone.utc)


def local(day: str, hhmm: str) -> datetime:
    """Local Manila wall time -> aware UTC datetime."""
    y, m, d = map(int, day.split("-"))
    h, mi = map(int, hhmm.split(":"))
    return datetime(y, m, d, h, mi, tzinfo=TZ).astimezone(timezone.utc)


def make_task(title="Task", *, due=None, category="assignment", urgency="medium", hours=2.0, status="todo", subtasks=None, completed_at=None):
    return TaskRow(
        id=uuid4(),
        title=title,
        category=category,
        urgency=urgency,
        due_at=due or NOW + timedelta(days=3),
        estimated_hours=hours,
        status=status,
        subtasks=subtasks or [],
        completed_at=completed_at,
    )


def make_class(title, day_of_week, start, end):
    h1, m1 = map(int, start.split(":"))
    h2, m2 = map(int, end.split(":"))
    return ClassRow(id=uuid4(), title=title, day_of_week=day_of_week, start_time=time(h1, m1), end_time=time(h2, m2))


@pytest.fixture
def now():
    return NOW
