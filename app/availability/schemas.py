"""Weekly availability shared by the profile API and future planner."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from app.exercises.schemas import Equipment

Weekday = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


class AvailableDay(BaseModel):
    weekday: Weekday
    session_minutes: Annotated[int, Field(strict=True, gt=0, le=1440)]


class WeeklyAvailability(BaseModel):
    days: Annotated[list[AvailableDay], Field(max_length=7)]
    equipment: Annotated[list[Equipment], Field(max_length=4)]

    @field_validator("days")
    @classmethod
    def unique_weekdays(cls, days: list[AvailableDay]) -> list[AvailableDay]:
        if len({day.weekday for day in days}) != len(days):
            raise ValueError("Each weekday may appear only once")
        return days

    @field_validator("equipment")
    @classmethod
    def unique_equipment(cls, equipment: list[Equipment]) -> list[Equipment]:
        if len(set(equipment)) != len(equipment):
            raise ValueError("Each equipment value may appear only once")
        return equipment
