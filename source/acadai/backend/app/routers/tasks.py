import asyncio
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response

from ..db import SupabaseREST, get_db
from ..models import (
    Status,
    Subtask,
    SubtaskUpdate,
    SubtasksCreate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from ..rules.priority import score_task
from ..security import CurrentUser, get_current_user
from ..services.planner import to_task_out
from ..services.snapshot import fetch_tasks, get_or_create_profile

router = APIRouter(prefix="/api", tags=["tasks"])


async def _get_task_out(db: SupabaseREST, user: CurrentUser, task_id: UUID) -> TaskOut:
    profile = await get_or_create_profile(db, user)
    tasks = await fetch_tasks(db, user, {"id": f"eq.{task_id}"})
    if not tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    now = datetime.now(timezone.utc)
    return to_task_out(tasks[0], score_task(tasks[0], now, profile.daily_study_hours))


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(
    status: Status | None = None,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    extra = {"status": f"eq.{status}"} if status else None
    profile, tasks = await asyncio.gather(
        get_or_create_profile(db, user), fetch_tasks(db, user, extra)
    )
    now = datetime.now(timezone.utc)
    return [to_task_out(t, score_task(t, now, profile.daily_study_hours)) for t in tasks]


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def create_task(
    body: TaskCreate, user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)
):
    payload = {**body.model_dump(mode="json"), "user_id": user.id}
    rows = await db.insert("tasks", user.token, payload)
    return await _get_task_out(db, user, UUID(rows[0]["id"]))


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: UUID,
    body: TaskUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    values = body.model_dump(mode="json", exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Nothing to update")
    if "status" in values:
        # Completion time feeds the productivity metrics, so keep it in sync with status.
        values["completed_at"] = (
            datetime.now(timezone.utc).isoformat() if values["status"] == "done" else None
        )
    rows = await db.update("tasks", user.token, {"id": str(task_id)}, values)
    if not rows:
        raise HTTPException(status_code=404, detail="Task not found")
    return await _get_task_out(db, user, task_id)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(
    task_id: UUID, user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)
):
    rows = await db.delete("tasks", user.token, {"id": str(task_id)})
    if not rows:
        raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)


# --------------------------------------------------------------------------- subtasks
@router.post("/tasks/{task_id}/subtasks", response_model=list[Subtask], status_code=201)
async def add_subtasks(
    task_id: UUID,
    body: SubtasksCreate,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    owned = await db.select("tasks", user.token, {"select": "id", "id": f"eq.{task_id}"})
    if not owned:
        raise HTTPException(status_code=404, detail="Task not found")
    last = await db.select(
        "subtasks",
        user.token,
        {"select": "position", "task_id": f"eq.{task_id}", "order": "position.desc", "limit": "1"},
    )
    next_position = last[0]["position"] + 1 if last else 0
    payload = [
        {
            **item.model_dump(mode="json", exclude_none=True),
            "task_id": str(task_id),
            "user_id": user.id,
            "position": next_position + i,
        }
        for i, item in enumerate(body.items)
    ]
    rows = await db.insert("subtasks", user.token, payload)
    return [Subtask.model_validate(r) for r in rows]


@router.patch("/subtasks/{subtask_id}", response_model=Subtask)
async def update_subtask(
    subtask_id: UUID,
    body: SubtaskUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    values = body.model_dump(mode="json", exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Nothing to update")
    rows = await db.update("subtasks", user.token, {"id": str(subtask_id)}, values)
    if not rows:
        raise HTTPException(status_code=404, detail="Subtask not found")
    return Subtask.model_validate(rows[0])


@router.delete("/subtasks/{subtask_id}", status_code=204)
async def delete_subtask(
    subtask_id: UUID, user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)
):
    rows = await db.delete("subtasks", user.token, {"id": str(subtask_id)})
    if not rows:
        raise HTTPException(status_code=404, detail="Subtask not found")
    return Response(status_code=204)
