"""Load the persisted inputs for an owned assessment's weekly plan."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessments.engine import AssessmentSession
from app.availability.schemas import WeeklyAvailability
from app.core.models import Exercise, ExerciseGoalTag, WeeklyAvailabilityProfile, WorkoutLog
from app.feasibility.service import evaluate_feasibility
from app.planner.progression import apply_progression
from app.planner.schemas import WeeklyPlan
from app.planner.service import PUSHUP_EXERCISE_KEYS, build_weekly_plan


def plan_for_assessment(db: Session, assessment: AssessmentSession, owner_id: str, as_of: date) -> WeeklyPlan:
    feasibility = evaluate_feasibility(assessment)
    if feasibility.goal.goal_type != "pushup_repetitions" or feasibility.status != "conditional":
        return build_weekly_plan(feasibility, None, [])

    profile = db.get(WeeklyAvailabilityProfile, owner_id)
    if profile is None:
        return build_weekly_plan(feasibility, None, [])

    availability = WeeklyAvailability(days=profile.days, equipment=profile.equipment)
    catalog = list(db.scalars(select(Exercise).where(
        Exercise.key.in_(PUSHUP_EXERCISE_KEYS),
        Exercise.goal_tags.any(ExerciseGoalTag.goal_type == "pushup_repetitions"),
    )))
    plan = build_weekly_plan(feasibility, availability, catalog)
    if plan.status != "ready":
        return plan
    history = select(WorkoutLog).where(
        WorkoutLog.assessment_id == assessment.id, WorkoutLog.workout_date < as_of,
    )
    latest = db.scalar(history.order_by(WorkoutLog.workout_date.desc()).limit(1))
    matching = list(db.scalars(history.where(
        WorkoutLog.exercise_key == plan.sessions[0].exercise.key,
    ).order_by(WorkoutLog.workout_date.desc()).limit(2)))
    logs = matching if latest is None or latest in matching else [latest, *matching]
    return apply_progression(plan, logs, as_of)
