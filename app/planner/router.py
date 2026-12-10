"""Preview a weekly workout plan for an assessment owned by the caller."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessments.store import load_assessment
from app.auth.security import get_current_user
from app.availability.schemas import WeeklyAvailability
from app.core.db import get_db
from app.core.models import Exercise, ExerciseGoalTag, User, WeeklyAvailabilityProfile
from app.feasibility.service import evaluate_feasibility
from app.planner.schemas import WeeklyPlan
from app.planner.service import PUSHUP_EXERCISE_KEYS, build_weekly_plan

router = APIRouter(prefix="/v1/assessments", tags=["planner"])


@router.get("/{assessment_id}/weekly-plan", response_model=WeeklyPlan)
def get_weekly_plan(
    assessment_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> WeeklyPlan:
    saved = load_assessment(db, assessment_id, user.id)
    if saved is None:
        raise HTTPException(status_code=404, detail="Assessment session not found")

    feasibility = evaluate_feasibility(saved[1])
    if feasibility.goal.goal_type != "pushup_repetitions" or feasibility.status != "conditional":
        return build_weekly_plan(feasibility, None, [])

    profile = db.get(WeeklyAvailabilityProfile, user.id)
    if profile is None:
        return build_weekly_plan(feasibility, None, [])

    availability = WeeklyAvailability(days=profile.days, equipment=profile.equipment)
    catalog = list(db.scalars(select(Exercise).where(
        Exercise.key.in_(PUSHUP_EXERCISE_KEYS),
        Exercise.goal_tags.any(ExerciseGoalTag.goal_type == "pushup_repetitions"),
    )))
    return build_weekly_plan(feasibility, availability, catalog)
