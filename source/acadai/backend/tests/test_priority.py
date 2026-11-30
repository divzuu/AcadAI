from datetime import timedelta

from app.models import Subtask
from app.rules.priority import label_for, score_task
from tests.conftest import NOW, make_task
from uuid import uuid4


def test_done_tasks_score_zero():
    r = score_task(make_task(status="done"), NOW)
    assert r.score == 0 and r.label == "done"


def test_overdue_critical_exam_is_critical():
    t = make_task(due=NOW - timedelta(hours=5), category="exam", urgency="critical", hours=6)
    r = score_task(t, NOW)
    assert r.is_overdue
    assert r.label == "critical"
    assert r.score >= 90
    assert any("Overdue" in reason for reason in r.reasons)


def test_closer_deadline_scores_higher():
    soon = score_task(make_task(due=NOW + timedelta(hours=12)), NOW)
    later = score_task(make_task(due=NOW + timedelta(days=10)), NOW)
    assert soon.score > later.score


def test_urgency_and_category_raise_score():
    base = score_task(make_task(due=NOW + timedelta(days=5), category="other", urgency="low"), NOW)
    bumped = score_task(make_task(due=NOW + timedelta(days=5), category="exam", urgency="critical"), NOW)
    assert bumped.score > base.score + 25


def test_effort_pressure_uses_available_study_time():
    # 10h of work due tomorrow vs. 1h of work due tomorrow, 3h/day available
    heavy = score_task(make_task(due=NOW + timedelta(hours=20), hours=10), NOW, daily_study_hours=3)
    light = score_task(make_task(due=NOW + timedelta(hours=20), hours=1), NOW, daily_study_hours=3)
    assert heavy.score > light.score


def test_subtask_progress_reduces_effort():
    subs = [Subtask(id=uuid4(), title=f"s{i}", is_done=i < 3, position=i) for i in range(4)]
    t = make_task(hours=8, subtasks=subs)
    assert t.remaining_hours == 2.0


def test_scoring_is_deterministic_and_bounded():
    t = make_task(due=NOW + timedelta(hours=1), category="exam", urgency="critical", hours=100)
    assert score_task(t, NOW) == score_task(t, NOW)
    assert 0 <= score_task(t, NOW).score <= 100


def test_labels():
    assert label_for(80) == "critical"
    assert label_for(60) == "high"
    assert label_for(40) == "medium"
    assert label_for(10) == "low"
