from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response

from ..db import SupabaseREST, get_db
from ..models import ClassCreate, ClassRow
from ..security import CurrentUser, get_current_user

router = APIRouter(prefix="/api/classes", tags=["classes"])


@router.get("", response_model=list[ClassRow])
async def list_classes(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    rows = await db.select(
        "class_schedules", user.token, {"select": "*", "order": "day_of_week.asc,start_time.asc"}
    )
    return [ClassRow.model_validate(r) for r in rows]


@router.delete("/semester/{semester}/{year_level}", status_code=204)
async def clear_semester(semester: str, year_level: int, user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    if semester not in ("1st", "2nd", "mid_year"):
        raise HTTPException(status_code=422, detail="Semester must be 1st, 2nd, or mid year")
    if not 1 <= year_level <= 10:
        raise HTTPException(status_code=422, detail="Year level must be between 1 and 10")
    await db.delete("class_schedules", user.token, {"semester": semester, "year_level": str(year_level)})
    return Response(status_code=204)


@router.post("", response_model=ClassRow, status_code=201)
async def create_class(
    body: ClassCreate, user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)
):
    payload = {**body.model_dump(mode="json"), "user_id": user.id}
    rows = await db.insert("class_schedules", user.token, payload)
    return ClassRow.model_validate(rows[0])


@router.patch("/{class_id}", response_model=ClassRow)
async def update_class(
    class_id: UUID,
    body: ClassCreate,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    rows = await db.update(
        "class_schedules", user.token, {"id": str(class_id)}, body.model_dump(mode="json")
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Class not found")
    return ClassRow.model_validate(rows[0])


@router.delete("/{class_id}", status_code=204)
async def delete_class(
    class_id: UUID, user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)
):
    rows = await db.delete("class_schedules", user.token, {"id": str(class_id)})
    if not rows:
        raise HTTPException(status_code=404, detail="Class not found")
    return Response(status_code=204)
