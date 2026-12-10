"""Deterministic first-week push-up planning policy."""

from itertools import combinations
from typing import get_args

from app.availability.schemas import Weekday, WeeklyAvailability
from app.core.models import Exercise
from app.feasibility.schemas import FeasibilityResponse
from app.planner.schemas import PlannedExercise, PlannedSession, WeeklyPlan

POLICY_VERSION = "pushup-weekly-v1"
SESSION_MINUTES = 10
MAX_WEEKLY_SESSIONS = 3
WEEKDAYS = get_args(Weekday)
PUSHUP_EXERCISE_KEYS = ("floor_pushup", "wall_pushup")


def select_exercise(
    feasibility: FeasibilityResponse, availability: WeeklyAvailability, catalog: list[Exercise]
) -> PlannedExercise | None:
    evidence = {item.metric: item.value for item in feasibility.baseline}
    baseline = evidence.get("pu_baseline_reps")
    floor_reps = baseline if type(baseline) is int and evidence.get("pu_technique") == "controlled" else 0
    exercises = {exercise.key: exercise for exercise in catalog}
    for key in PUSHUP_EXERCISE_KEYS:
        exercise = exercises.get(key)
        if exercise is None or (
            exercise.equipment != "none" and exercise.equipment not in availability.equipment
        ):
            continue
        if key == "floor_pushup":
            # Direct evidence at the floor variation covers this specific precursor.
            if floor_reps < 2 or exercise.prerequisites != ["Controlled incline or knee push-up"]:
                continue
            reps = min(5, floor_reps // 2)
        else:
            if exercise.prerequisites:
                continue
            reps = 3

        return PlannedExercise(
            key=key, name=exercise.name, equipment=exercise.equipment,
            sets=2, reps_per_set=reps, rest_seconds_between_sets=90,
        )
    return None


def build_weekly_plan(
    feasibility: FeasibilityResponse, availability: WeeklyAvailability | None, catalog: list[Exercise]
) -> WeeklyPlan:
    context = dict(
        assessment_id=feasibility.assessment_id,
        policy_version=POLICY_VERSION,
        feasibility=feasibility,
    )
    if feasibility.goal.goal_type != "pushup_repetitions":
        return WeeklyPlan(**context, status="blocked", reason="unsupported_goal")
    if feasibility.status != "conditional":
        return WeeklyPlan(**context, status="blocked", reason="feasibility_blocked")
    if availability is None:
        return WeeklyPlan(**context, status="blocked", reason="availability_missing")

    exercise = select_exercise(feasibility, availability, catalog)
    if exercise is None:
        return WeeklyPlan(**context, status="blocked", reason="no_eligible_exercise")

    minutes_by_day = {day.weekday: day.session_minutes for day in availability.days}
    eligible = [
        index for index, day in enumerate(WEEKDAYS)
        if minutes_by_day.get(day, 0) >= SESSION_MINUTES
    ]
    if not eligible:
        return WeeklyPlan(**context, status="blocked", reason="no_session_fits")

    # Maximize the number of sessions, taking the earliest combination on ties.
    # Treat Sunday and Monday as adjacent in the recurring schedule.
    for count in range(min(MAX_WEEKLY_SESSIONS, len(eligible)), 0, -1):
        for selected in combinations(eligible, count):
            if any((second - first) in (1, 6) for first, second in combinations(selected, 2)):
                continue
            sessions = [
                PlannedSession(
                    weekday=WEEKDAYS[index], available_minutes=minutes_by_day[WEEKDAYS[index]],
                    planned_minutes=SESSION_MINUTES, exercise=exercise,
                )
                for index in selected
            ]
            return WeeklyPlan(**context, status="ready", sessions=sessions)
    raise AssertionError("An eligible weekday can always accommodate a single session")
