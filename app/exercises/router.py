"""Read-only access to the curated exercise catalog."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.core.models import Exercise, ExerciseGoalTag
from app.exercises.schemas import Difficulty, Equipment, ExerciseView, ProgressionView
from app.goals.schemas import GoalType

router = APIRouter(prefix="/v1/exercises", tags=["exercises"])


@router.get("", response_model=list[ExerciseView])
def list_exercises(
    db: Annotated[Session, Depends(get_db)],
    goal_type: GoalType | None = None,
    equipment: Annotated[list[Equipment] | None, Query()] = None,
    difficulty: Difficulty | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[ExerciseView]:
    """Search the catalog by key or name and filter by exact equipment requirements."""
    query = select(Exercise).options(
        selectinload(Exercise.goal_tags),
        selectinload(Exercise.progressions),
        selectinload(Exercise.regressions),
    ).order_by(Exercise.name, Exercise.key)
    if goal_type is not None:
        query = query.where(Exercise.goal_tags.any(ExerciseGoalTag.goal_type == goal_type))
    if equipment is not None:
        query = query.where(Exercise.equipment.in_(equipment))
    if difficulty is not None:
        query = query.where(Exercise.difficulty == difficulty)
    if q and (term := q.strip()):
        query = query.where(or_(
            Exercise.name.icontains(term, autoescape=True),
            Exercise.key.icontains(term, autoescape=True),
        ))

    return [
        ExerciseView(
            key=exercise.key,
            name=exercise.name,
            description=exercise.description,
            muscle_groups=exercise.muscle_groups,
            equipment=exercise.equipment,
            difficulty=exercise.difficulty,
            prerequisites=exercise.prerequisites,
            goal_tags=[tag.goal_type for tag in exercise.goal_tags],
            progressions=[
                ProgressionView(exercise_key=edge.to_key, advancement_criteria=edge.advancement_criteria)
                for edge in exercise.progressions
            ],
            regressions=[edge.from_key for edge in exercise.regressions],
        )
        for exercise in db.scalars(query)
    ]
