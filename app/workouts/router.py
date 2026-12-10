"""Record and retrieve owner-scoped workout history."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.assessments.store import load_assessment
from app.auth.security import get_current_user
from app.core.db import get_db
from app.core.models import User, WorkoutLog
from app.planner.service import WEEKDAYS
from app.planner.store import plan_for_assessment
from app.workouts.schemas import WorkoutLogView, WorkoutOutcome

router = APIRouter(prefix="/v1/assessments", tags=["workouts"])


def workout_view(log: WorkoutLog) -> WorkoutLogView:
    return WorkoutLogView.model_validate(log, from_attributes=True)


@router.get("/{assessment_id}/workouts", response_model=list[WorkoutLogView])
def list_workouts(
    assessment_id: str,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    before: date | None = None,
) -> list[WorkoutLogView]:
    if load_assessment(db, assessment_id, user.id) is None:
        raise HTTPException(status_code=404, detail="Assessment session not found")
    query = select(WorkoutLog).where(WorkoutLog.assessment_id == assessment_id)
    if before is not None:
        query = query.where(WorkoutLog.workout_date < before)
    query = query.order_by(WorkoutLog.workout_date.desc()).limit(limit)
    return [workout_view(log) for log in db.scalars(query)]


@router.put("/{assessment_id}/workouts/{workout_date}", response_model=WorkoutLogView)
def save_workout(
    assessment_id: str,
    workout_date: date,
    outcome: WorkoutOutcome,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> WorkoutLogView:
    saved = load_assessment(db, assessment_id, user.id)
    if saved is None:
        raise HTTPException(status_code=404, detail="Assessment session not found")

    existing = db.get(WorkoutLog, (assessment_id, workout_date))
    if existing is not None:
        policy_version = existing.plan_policy_version
        snapshot = existing.planned_session
    else:
        plan = plan_for_assessment(db, saved[1], user.id, workout_date)
        if plan.status != "ready":
            raise HTTPException(status_code=409, detail={"reason": plan.reason})
        weekday = WEEKDAYS[workout_date.weekday()]
        session = next((session for session in plan.sessions if session.weekday == weekday), None)
        if session is None:
            raise HTTPException(status_code=409, detail="No session is planned for this weekday")
        policy_version = plan.policy_version
        snapshot = session.model_dump()

    if outcome.exercise_key != snapshot["exercise"]["key"]:
        raise HTTPException(status_code=409, detail="Exercise does not match the planned session")

    # Concurrent first writes retain the first snapshot and may only replace
    # the outcome when it still refers to the same exercise.
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgresql_insert
    statement = insert(WorkoutLog).values(
        assessment_id=assessment_id, workout_date=workout_date,
        exercise_key=outcome.exercise_key, plan_policy_version=policy_version,
        planned_session=snapshot, outcome=outcome.model_dump(),
    )
    statement = statement.on_conflict_do_update(
        index_elements=["assessment_id", "workout_date"],
        set_={"outcome": statement.excluded.outcome},
        where=WorkoutLog.exercise_key == statement.excluded.exercise_key,
    ).returning(WorkoutLog)
    log = db.scalar(statement.execution_options(populate_existing=True))
    if log is None:
        raise HTTPException(status_code=409, detail="Exercise does not match the logged session")
    db.commit()
    return workout_view(log)
