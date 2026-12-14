from fastapi import APIRouter, Depends, HTTPException

from ..db import SupabaseREST, get_db
from ..models import Profile, ProfileUpdate
from ..security import CurrentUser, get_current_user
from ..services.snapshot import get_or_create_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=Profile)
async def read_profile(user: CurrentUser = Depends(get_current_user), db: SupabaseREST = Depends(get_db)):
    return await get_or_create_profile(db, user)


@router.patch("", response_model=Profile)
async def update_profile(
    body: ProfileUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: SupabaseREST = Depends(get_db),
):
    values = body.model_dump(mode="json", exclude_unset=True)
    if not values:
        raise HTTPException(status_code=400, detail="Nothing to update")
    await get_or_create_profile(db, user)  # make sure the row exists
    rows = await db.update("profiles", user.token, {"id": user.id}, values)
    if not rows:
        raise HTTPException(status_code=404, detail="Profile not found")
    return Profile.model_validate(rows[0])
