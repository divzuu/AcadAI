from datetime import date, time, timedelta
from uuid import uuid4

from app.models import Profile
from app.rules.recommend import block_fits, plan_study_blocks
from app.rules.schedule import analyze, build_events, free_slots, week_start
from app.services.planner import build_plan, build_study_plan
from app.services.snapshot import Snapshot
from tests.conftest import NOW, TZ, local, make_class, make_task

MON = date(2026, 11, 30)


def run(tasks=(), classes=(), start=MON, end=MON + timedelta(days=13), daily=3.0, study=(time(16, 0), time(22, 0))):
    return analyze(
        tasks=list(tasks), classes=list(classes), tz=TZ, now=NOW, start=start, end=end,
        study_start=study[0], study_end=study[1], daily_study_hours=daily,
    )


def test_class_expansion_is_weekly():
    events = build_events([make_class("Calc", 0, "09:00", "10:30")], [], TZ, MON, MON + timedelta(days=14))
    assert [e.start.date() for e in events] == [MON, MON + timedelta(days=7), MON + timedelta(days=14)]


def test_overlapping_classes_are_flagged():
    result = run(classes=[make_class("A", 1, "09:00", "10:30"), make_class("B", 1, "10:00", "11:00")], end=MON + timedelta(days=6))
    types = [c.type for c in result.conflicts]
    assert types == ["class_overlap"]
    assert "10:00-10:30" in result.conflicts[0].message


def test_back_to_back_classes_do_not_conflict():
    result = run(classes=[make_class("A", 1, "09:00", "10:00"), make_class("B", 1, "10:00", "11:00")], end=MON + timedelta(days=6))
    assert result.conflicts == []


def test_exam_during_class_is_high_severity():
    exam = make_task("Midterm", category="exam", due=local("2026-12-01", "09:30"))
    result = run(tasks=[exam], classes=[make_class("Calc", 1, "09:00", "10:30")], end=MON + timedelta(days=6))
    conflict = next(c for c in result.conflicts if c.type == "exam_overlap")
    assert conflict.severity == "high"


def test_tight_turnaround_groups_deadlines_within_24h():
    a = make_task("Essay", due=local("2026-12-02", "17:00"))
    b = make_task("Lab report", due=local("2026-12-03", "09:00"))
    c = make_task("Far away", due=local("2026-12-09", "09:00"))
    result = run(tasks=[a, b, c], end=MON + timedelta(days=13))
    tight = [x for x in result.conflicts if x.type == "tight_turnaround"]
    assert len(tight) == 1
    assert len(tight[0].event_ids) == 2


def test_done_tasks_do_not_conflict():
    a = make_task("Essay", due=local("2026-12-02", "17:00"), status="done")
    b = make_task("Lab", due=local("2026-12-02", "18:00"))
    assert [c for c in run(tasks=[a, b]).conflicts if c.type == "tight_turnaround"] == []


def test_free_slots_subtract_busy_time():
    from datetime import datetime
    busy = [(datetime(2026, 12, 1, 17, 0), datetime(2026, 12, 1, 18, 30))]
    slots = free_slots(date(2026, 12, 1), time(16, 0), time(22, 0), busy)
    assert [(a.strftime("%H:%M"), b.strftime("%H:%M")) for a, b in slots] == [("16:00", "17:00"), ("18:30", "22:00")]


def test_free_slots_drop_short_gaps():
    from datetime import datetime
    busy = [(datetime(2026, 12, 1, 16, 20), datetime(2026, 12, 1, 22, 0))]
    assert free_slots(date(2026, 12, 1), time(16, 0), time(22, 0), busy) == []


def test_overloaded_day_flagged_when_work_exceeds_capacity():
    big = make_task("Thesis chapter", due=local("2026-12-01", "23:00"), hours=12)
    result = run(tasks=[big], end=MON + timedelta(days=6))
    flagged = [c for c in result.conflicts if c.type == "overloaded_day"]
    assert flagged and flagged[0].date == MON  # due tomorrow => spread over today and tomorrow


def test_capacity_is_capped_by_preferred_study_hours():
    result = run(daily=2.0, end=MON + timedelta(days=1))
    # Today (08:00 local) the whole 16:00-22:00 window is free, but capped at 2h.
    assert result.daily_load[0].capacity_hours == 2.0


def test_heavy_week_by_deadline_count():
    tasks = [make_task(f"T{i}", due=local("2026-12-0%d" % (1 + i), "12:00"), hours=0.5) for i in range(4)]
    result = run(tasks=tasks, end=MON + timedelta(days=6))
    assert len(result.heavy_weeks) == 1
    assert result.heavy_weeks[0].week_start == week_start(MON)
    assert result.heavy_weeks[0].deadline_count == 4


def test_light_week_is_not_heavy():
    result = run(tasks=[make_task("Small", due=local("2026-12-04", "12:00"), hours=1)], end=MON + timedelta(days=6))
    assert result.heavy_weeks == []


def test_study_blocks_fit_free_slots_and_respect_due_dates():
    urgent = make_task("Urgent", due=local("2026-12-01", "20:00"), hours=3)
    other = make_task("Other", due=local("2026-12-05", "20:00"), hours=2)
    result = run(tasks=[urgent, other], classes=[make_class("Calc", 0, "16:30", "18:00")], end=MON + timedelta(days=6))
    blocks = plan_study_blocks([urgent, other], result.slots, TZ)
    assert blocks, "expected at least one block"
    for task, start, end in blocks:
        assert block_fits(start.date(), start, end, result.slots)
        assert start.date() <= task.due_at.astimezone(TZ).date()
    assert blocks[0][0].title == "Urgent"


def test_study_plan_labels_a_scheduled_break_only_when_the_gap_is_free():
    task = make_task("Project", hours=2)
    profile = Profile(id=uuid4())
    overlapping_class = make_class("Class", 0, "17:30", "17:45")

    for classes, expected_break in [([], 15), ([overlapping_class], 0)]:
        snap = Snapshot(profile=profile, classes=classes, tasks=[task], now=NOW)
        first, second = build_study_plan(build_plan(snap)).study_blocks
        assert first.end == "17:30" and second.start == "17:45"
        assert first.break_before_minutes == 0
        assert second.break_before_minutes == expected_break
