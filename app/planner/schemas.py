"""Response contracts for the first weekly push-up planner."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.availability.schemas import Weekday
from app.exercises.schemas import Equipment
from app.feasibility.schemas import FeasibilityResponse

BlockReason = Literal[
    "unsupported_goal", "feasibility_blocked", "availability_missing",
    "no_eligible_exercise", "no_session_fits", "workout_discomfort",
]


class PlannedExercise(BaseModel):
    key: str
    name: str
    equipment: Equipment
    sets: int
    reps_per_set: int
    rest_seconds_between_sets: int


class PlannedSession(BaseModel):
    weekday: Weekday
    available_minutes: int
    planned_minutes: int
    exercise: PlannedExercise
    plan_revision: str | None = None


class ProgressionDecision(BaseModel):
    action: Literal["progress", "hold", "regress", "paused"]
    reason: str
    workout_dates: list[date]


class WeeklyPlan(BaseModel):
    assessment_id: str
    policy_version: str
    status: Literal["ready", "blocked"]
    reason: BlockReason | None = None
    revision: str | None = None
    progression: ProgressionDecision | None = None
    feasibility: FeasibilityResponse
    sessions: list[PlannedSession] = Field(default_factory=list)
