"""Public exercise catalog contracts."""

from typing import Literal

from pydantic import BaseModel

from app.goals.schemas import GoalType

Equipment = Literal["none", "wall", "stable_surface", "spotter"]
Difficulty = Literal["beginner", "intermediate", "advanced"]


class ProgressionView(BaseModel):
    exercise_key: str
    advancement_criteria: str


class ExerciseView(BaseModel):
    key: str
    name: str
    description: str
    muscle_groups: list[str]
    equipment: Equipment
    difficulty: Difficulty
    prerequisites: list[str]
    goal_tags: list[GoalType]
    progressions: list[ProgressionView]
    regressions: list[str]
