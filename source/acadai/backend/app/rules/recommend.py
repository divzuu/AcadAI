"""Rule-based study block planner that fits sessions into the student's free time."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ..models import TaskRow
from .schedule import Slot

BLOCK_STEP_MINUTES = 15
STUDY_BREAK_MINUTES = 15


def plan_study_blocks(
    ranked: list[TaskRow],
    slots: dict[date, list[Slot]],
    tz: ZoneInfo,
    *,
    max_block_minutes: int = 90,
    break_minutes: int = STUDY_BREAK_MINUTES,
    max_blocks: int = 10,
    max_hours_per_task: float = 4.0,
) -> list[tuple[TaskRow, datetime, datetime]]:
    """Greedy: fill free slots in date order with the highest-ranked task that still needs
    time and is not yet past its due date."""
    need = {t.id: min(t.remaining_hours, max_hours_per_task) * 60 for t in ranked}
    due = {t.id: t.due_at.astimezone(tz).replace(tzinfo=None) for t in ranked}
    blocks: list[tuple[TaskRow, datetime, datetime]] = []

    for day in sorted(slots):
        for slot_start, slot_end in slots[day]:
            cursor = _round_up(slot_start)
            while len(blocks) < max_blocks:
                room = int((slot_end - cursor).total_seconds() // 60)
                if room < BLOCK_STEP_MINUTES * 2:
                    break
                task = next((t for t in ranked if need[t.id] >= BLOCK_STEP_MINUTES
                             and due[t.id] >= cursor + timedelta(minutes=BLOCK_STEP_MINUTES)), None)
                if task is None:
                    return blocks
                due_room = int((due[task.id] - cursor).total_seconds() // 60)
                length = min(max_block_minutes, room, due_room, int(need[task.id]))
                length = max(BLOCK_STEP_MINUTES, length // BLOCK_STEP_MINUTES * BLOCK_STEP_MINUTES)
                end = cursor + timedelta(minutes=length)
                blocks.append((task, cursor, end))
                need[task.id] -= length
                cursor = end + timedelta(minutes=break_minutes)
    return blocks


def _round_up(value: datetime) -> datetime:
    value = value.replace(second=0, microsecond=0)
    extra = (-value.minute) % BLOCK_STEP_MINUTES
    return value + timedelta(minutes=extra)


def block_fits(day: date, start: datetime, end: datetime, slots: dict[date, list[Slot]]) -> bool:
    """True when [start, end] lies entirely inside one free slot on `day`."""
    if end <= start:
        return False
    return any(s <= start and end <= e for s, e in slots.get(day, []))
