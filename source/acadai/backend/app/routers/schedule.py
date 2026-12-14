from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from ..db import SupabaseREST, get_db
from ..models import DashboardOut, ScheduleOut
from ..rules.analytics import category_breakdown, completion_series, compute_metrics
from ..rules.schedule import analyze
from ..security import CurrentUser, get_current_user
from ..services.planner import build_plan, build_study_plan, to_task_out
from ..services.snapshot import load_snapshot

router = APIRouter(prefix="/api", tags=["schedule"])

MAX_RANGE_DAYS = 62


@router.get("/schedule", response_model=ScheduleOut)
async def get_schedule(
    start: date = Query(..., description="First local date, YYYY-MM-DD"),
    end: date = Query(..., description="Last local date (inclusive), YYYY-MM-DD"),
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    """Class meetings, exams and deadlines for a date range, with flagged conflicts,
    daily workload vs. capacity, and heavy-workload weeks."""
    if end < start:
        raise HTTPException(status_code=400, detail="end must not be before start")
    if (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(status_code=400, detail=f"Range is limited to {MAX_RANGE_DAYS} days")

    snap = await load_snapshot(db, user)
    p = snap.profile
    result = analyze(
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
    return ScheduleOut(
        today=snap.today,
        timezone=p.timezone,
        study_start=p.study_start.strftime("%H:%M"),
        study_end=p.study_end.strftime("%H:%M"),
        events=result.events,
        conflicts=result.conflicts,
        daily_load=result.daily_load,
        heavy_weeks=result.heavy_weeks,
    )


@router.get("/dashboard", response_model=DashboardOut)
async def get_dashboard(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    snap = await load_snapshot(db, user)
    plan = build_plan(snap, days=28)
    today = snap.today
    analysis = plan.analysis

    scored_out = [to_task_out(t, r) for t, r in plan.scored]
    week_ahead = snap.now + timedelta(days=7)
    upcoming = sorted(
        (o for o in scored_out if o.due_at <= week_ahead), key=lambda o: o.due_at
    )[:8]

    return DashboardOut(
        today=today,
        timezone=snap.profile.timezone,
        metrics=compute_metrics(snap.tasks, snap.now),
        priorities=scored_out[:5],
        upcoming=upcoming,
        conflicts=[c for c in analysis.conflicts if c.date <= today + timedelta(days=14)],
        heavy_weeks=analysis.heavy_weeks,
        daily_load=[d for d in analysis.daily_load if d.date < today + timedelta(days=14)],
        completion_series=completion_series(snap.tasks, snap.tz, today),
        by_category=category_breakdown(snap.tasks),
        study_plan=build_study_plan(plan),
    )
