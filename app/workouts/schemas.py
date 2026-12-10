"""One logged outcome for the single exercise in a planned push-up session."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.planner.schemas import PlannedSession

Rating = Annotated[int, Field(strict=True, ge=0, le=10)]
Repetitions = Annotated[int, Field(strict=True, gt=0)]
ExerciseKey = Annotated[str, StringConstraints(min_length=1, max_length=60)]


class WorkoutOutcome(BaseModel):
    exercise_key: ExerciseKey
    status: Literal["performed", "skipped"]
    reps_by_set: list[Repetitions] = Field(default_factory=list)
    exertion: Rating | None = None
    discomfort: Rating | None = None

    @model_validator(mode="after")
    def validate_outcome(self) -> "WorkoutOutcome":
        if self.status == "performed" and not self.reps_by_set:
            raise ValueError("A performed exercise requires at least one completed set")
        if self.status == "skipped" and (self.reps_by_set or self.exertion is not None):
            raise ValueError("A skipped exercise cannot have completed sets or exertion")
        return self


class WorkoutLogView(BaseModel):
    assessment_id: str
    workout_date: date
    plan_policy_version: str
    planned_session: PlannedSession
    outcome: WorkoutOutcome
