"""Read or replace the authenticated user's weekly availability."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.auth.security import get_current_user
from app.availability.schemas import WeeklyAvailability
from app.core.db import get_db
from app.core.models import User, WeeklyAvailabilityProfile

router = APIRouter(prefix="/v1/availability", tags=["availability"])


@router.get("", response_model=WeeklyAvailability)
def read_availability(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> WeeklyAvailability:
    profile = db.get(WeeklyAvailabilityProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Weekly availability has not been set")
    return WeeklyAvailability(days=profile.days, equipment=profile.equipment)


@router.put("", response_model=WeeklyAvailability)
def replace_availability(
    availability: WeeklyAvailability,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> WeeklyAvailability:
    # An atomic upsert also handles concurrent first writes for the same user.
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgresql_insert
    values = availability.model_dump()
    statement = insert(WeeklyAvailabilityProfile).values(user_id=user.id, **values)
    db.execute(statement.on_conflict_do_update(index_elements=["user_id"], set_=values))
    db.commit()
    return availability
