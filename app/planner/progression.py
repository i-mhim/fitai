"""Adapt the starter push-up prescription using prior dated workout logs."""

from datetime import date, timedelta
from hashlib import sha256

from app.core.models import WorkoutLog
from app.planner.schemas import PlannedExercise, PlannedSession, ProgressionDecision, WeeklyPlan
from app.workouts.schemas import WorkoutOutcome

ADAPTIVE_POLICY_VERSION = "pushup-weekly-v2"
LOOKBACK_DAYS = 14


def apply_progression(plan: WeeklyPlan, logs: list[WorkoutLog], as_of: date) -> WeeklyPlan:
    exercise = plan.sessions[0].exercise
    if logs:
        latest = WorkoutOutcome.model_validate(logs[0].outcome)
        if latest.discomfort is not None and latest.discomfort >= 4:
            return revised_plan(plan, "paused", "reported_discomfort", logs[:1], exercise)

    recent = [
        log for log in logs
        if log.workout_date >= as_of - timedelta(days=LOOKBACK_DAYS)
        and log.exercise_key == exercise.key
    ][:2]
    if not recent:
        return revised_plan(plan, "hold", "insufficient_history", [], exercise)

    previous = PlannedSession.model_validate(recent[0].planned_session).exercise
    floor_baseline = next(
        (item.value for item in plan.feasibility.baseline if item.metric == "pu_baseline_reps"), None
    )
    cap = min(8, floor_baseline // 2) if exercise.key == "floor_pushup" and type(floor_baseline) is int else 5
    exercise = exercise.model_copy(update={
        "sets": min(exercise.sets, previous.sets),
        "reps_per_set": min(cap, previous.reps_per_set),
    })
    comparable = [
        log for log in recent
        if prescription(PlannedSession.model_validate(log.planned_session).exercise) == prescription(exercise)
    ]
    outcomes = [WorkoutOutcome.model_validate(log.outcome) for log in comparable]
    if not outcomes:
        return revised_plan(plan, "hold", "prescription_changed", recent[:1], exercise)

    latest = outcomes[0]
    if latest.discomfort and latest.discomfort > 0:
        return regress(plan, exercise, comparable[:1], "reported_discomfort")
    if latest.exertion is not None and latest.exertion >= 8:
        return regress(plan, exercise, comparable[:1], "high_exertion")
    if all(outcome.status == "skipped" for outcome in outcomes):
        if len(outcomes) == 2:
            return regress(plan, exercise, comparable, "repeated_skips")
        return revised_plan(plan, "hold", "skipped_session", comparable, exercise)
    if latest.status == "performed" and not completed(latest, exercise):
        return regress(plan, exercise, comparable[:1], "prescribed_reps_missed")

    if len(outcomes) == 2 and all(
        completed(outcome, exercise)
        and outcome.exertion is not None and outcome.exertion <= 5
        and outcome.discomfort == 0
        for outcome in outcomes
    ):
        if exercise.sets < 2:
            return revised_plan(plan, "progress", "two_easy_completions", comparable,
                                exercise.model_copy(update={"sets": 2}))
        if exercise.reps_per_set < cap:
            return revised_plan(plan, "progress", "two_easy_completions", comparable,
                                exercise.model_copy(update={"reps_per_set": exercise.reps_per_set + 1}))
        return revised_plan(plan, "hold", "volume_cap", comparable, exercise)
    return revised_plan(plan, "hold", "more_feedback_needed", comparable, exercise)


def prescription(exercise: PlannedExercise) -> tuple[int, int]:
    return exercise.sets, exercise.reps_per_set


def completed(outcome: WorkoutOutcome, exercise: PlannedExercise) -> bool:
    return (
        outcome.status == "performed"
        and len(outcome.reps_by_set) >= exercise.sets
        and all(reps >= exercise.reps_per_set for reps in outcome.reps_by_set[:exercise.sets])
    )


def regress(
    plan: WeeklyPlan, exercise: PlannedExercise, logs: list[WorkoutLog], reason: str
) -> WeeklyPlan:
    if exercise.reps_per_set > 1:
        reduced = exercise.model_copy(update={"reps_per_set": exercise.reps_per_set - 1})
    elif exercise.sets > 1:
        reduced = exercise.model_copy(update={"sets": exercise.sets - 1})
    else:
        return revised_plan(plan, "hold", "minimum_volume", logs, exercise)
    return revised_plan(plan, "regress", reason, logs, reduced)


def revised_plan(
    plan: WeeklyPlan, action: str, reason: str, logs: list[WorkoutLog], exercise: PlannedExercise
) -> WeeklyPlan:
    plan.policy_version = ADAPTIVE_POLICY_VERSION
    plan.progression = ProgressionDecision(action=action, reason=reason, workout_dates=[log.workout_date for log in logs])
    if action == "paused":
        plan.status = "blocked"
        plan.reason = "workout_discomfort"
        plan.sessions = []
    else:
        plan.sessions = [session.model_copy(update={"exercise": exercise}) for session in plan.sessions]

    # Identify the decision and session contents without relying on request time.
    plan.revision = sha256(plan.model_dump_json().encode()).hexdigest()
    for session in plan.sessions:
        session.plan_revision = plan.revision
    return plan
