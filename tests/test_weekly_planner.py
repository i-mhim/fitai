import pytest
from sqlalchemy.orm import Session

from app.core.db import engine
from app.core.models import Exercise, ExerciseGoalTag
from test_feasibility_api import answer_all, client, register, start


@pytest.fixture
def pushup_catalog():
    with Session(engine) as db:
        for key, name, equipment, prerequisites in (
            ("wall_pushup", "Wall push-up", "wall", []),
            ("floor_pushup", "Floor push-up", "none", ["Controlled incline or knee push-up"]),
        ):
            db.add(Exercise(
                key=key, name=name, description=name, muscle_groups=["chest"],
                equipment=equipment, difficulty="beginner", prerequisites=prerequisites,
                goal_tags=[ExerciseGoalTag(goal_type="pushup_repetitions")],
            ))
        db.commit()
    yield
    with Session(engine) as db:
        for key in ("wall_pushup", "floor_pushup"):
            db.delete(db.get(ExerciseGoalTag, (key, "pushup_repetitions")))
            db.delete(db.get(Exercise, key))
        db.commit()


def completed_pushup(headers, baseline, weeks=8):
    answers = [
        ("safety_red_flags", "no"), ("training_history", "occasional"),
        ("pu_upper_body_pain", "no"), ("pu_baseline_reps", baseline),
    ]
    if baseline == 0:
        answers.append(("pu_incline_reps", 0))
    elif isinstance(baseline, int):
        answers.append(("pu_technique", "controlled"))
    state = answer_all(headers, start(headers, weeks=weeks), answers)
    assert state["status"] == "completed"
    return f"/v1/assessments/{state['assessment_id']}/weekly-plan"


def put_availability(headers, weekdays, minutes=10, equipment=()):
    response = client.put("/v1/availability", headers=headers, json={
        "days": [{"weekday": day, "session_minutes": minutes} for day in weekdays],
        "equipment": list(equipment),
    })
    assert response.status_code == 200, response.text


def test_plan_uses_owned_assessment_and_schedules_repeatable_nonconsecutive_days(pushup_catalog):
    headers = register()
    url = completed_pushup(headers, 12, weeks=1)
    assert client.get(url).status_code == 401
    assert client.get(url, headers=register()).status_code == 404
    assert client.get(url, headers=headers).json()["reason"] == "availability_missing"
    put_availability(headers, ["sunday", "wednesday", "monday", "tuesday", "friday"])
    response = client.get(url, headers=headers)
    assert response.status_code == 200
    plan = response.json()
    assert plan["status"] == "ready"
    assert plan["feasibility"]["timeline_status"] == "unsupported_automatic_deadline"
    assert [session["weekday"] for session in plan["sessions"]] == ["monday", "wednesday", "friday"]
    for session in plan["sessions"]:
        assert session["planned_minutes"] <= session["available_minutes"]
        assert session["exercise"]["key"] == "floor_pushup"
        assert session["exercise"]["reps_per_set"] == 5
    assert client.get(url, headers=headers).json() == plan


def test_plan_requires_equipment_and_time_for_wall_fallback(pushup_catalog):
    headers = register()
    url = completed_pushup(headers, 0)
    put_availability(headers, ["monday"])
    assert client.get(url, headers=headers).json()["reason"] == "no_eligible_exercise"
    put_availability(headers, ["monday"], minutes=9, equipment=["wall"])
    assert client.get(url, headers=headers).json()["reason"] == "no_session_fits"
    put_availability(headers, ["sunday", "monday"], equipment=["wall"])
    plan = client.get(url, headers=headers).json()
    assert [session["weekday"] for session in plan["sessions"]] == ["monday"]
    assert plan["sessions"][0]["exercise"]["key"] == "wall_pushup"


def test_planner_blocks_incomplete_safety_paused_and_unsupported_assessments():
    headers = register()
    state = start(headers)
    url = f"/v1/assessments/{state['assessment_id']}/weekly-plan"
    assert client.get(url, headers=headers).json()["feasibility"]["status"] == "needs_assessment"
    answer_all(headers, state, [("safety_red_flags", "yes")])
    result = client.get(url, headers=headers).json()
    assert result["reason"] == "feasibility_blocked"
    assert result["feasibility"]["status"] == "needs_professional_review"
    assert result["sessions"] == []
    handstand = start(headers, goal_type="handstand_hold")["assessment_id"]
    assert client.get(f"/v1/assessments/{handstand}/weekly-plan", headers=headers).json()["reason"] == "unsupported_goal"


@pytest.mark.parametrize(("baseline", "status"), [(25, "target_reportedly_met"), ("unknown", "needs_baseline")])
def test_planner_respects_feasibility_next_step(baseline, status):
    headers = register()
    result = client.get(completed_pushup(headers, baseline), headers=headers).json()
    assert result["reason"] == "feasibility_blocked"
    assert result["feasibility"]["status"] == status
    assert result["sessions"] == []
