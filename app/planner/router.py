"""Preview a weekly workout plan for an assessment owned by the caller."""

from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.assessments.store import load_assessment
from app.auth.security import get_current_user
from app.core.db import get_db
from app.core.models import User
from app.planner.schemas import WeeklyPlan
from app.planner.store import plan_for_assessment

router = APIRouter(prefix="/v1/assessments", tags=["planner"])


@router.get("/{assessment_id}/weekly-plan", response_model=WeeklyPlan)
def get_weekly_plan(
    assessment_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    as_of: date | None = None,
) -> WeeklyPlan:
    saved = load_assessment(db, assessment_id, user.id)
    if saved is None:
        raise HTTPException(status_code=404, detail="Assessment session not found")

    return plan_for_assessment(db, saved[1], user.id, as_of or datetime.now(timezone.utc).date())
