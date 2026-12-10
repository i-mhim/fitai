import pytest

from test_feasibility_api import client, register
from test_weekly_planner import completed_pushup, pushup_catalog, put_availability


EASY = {"status": "performed", "reps_by_set": [5, 5], "exertion": 4, "discomfort": 0}
SKIPPED = {"status": "skipped"}


@pytest.mark.parametrize(("outcomes", "action", "reason", "reps"), [
    ([EASY, EASY], "progress", "two_easy_completions", 6),
    ([EASY, {**EASY, "exertion": None}], "hold", "more_feedback_needed", 5),
    ([EASY, {**EASY, "reps_by_set": [5, 2]}], "regress", "prescribed_reps_missed", 4),
    ([{**EASY, "exertion": 8}], "regress", "high_exertion", 4),
    ([{**EASY, "discomfort": 2}], "regress", "reported_discomfort", 4),
    ([SKIPPED], "hold", "skipped_session", 5),
    ([SKIPPED, SKIPPED], "regress", "repeated_skips", 4),
    ([{**SKIPPED, "discomfort": 4}], "paused", "reported_discomfort", None),
])
def test_workout_feedback_adapts_future_plan(pushup_catalog, outcomes, action, reason, reps):
    owner = register()
    plan_url = completed_pushup(owner, 12)
    workout_url = plan_url.removesuffix("/weekly-plan") + "/workouts"
    put_availability(owner, ["monday", "wednesday", "friday"])

    original = client.get(plan_url, headers=owner, params={"as_of": "2026-12-07"}).json()
    assert original["progression"]["reason"] == "insufficient_history"
    dates = ["2026-12-07", "2026-12-09"][:len(outcomes)]
    for day, outcome in zip(dates, outcomes):
        response = client.put(f"{workout_url}/{day}", headers=owner, json={
            "exercise_key": "floor_pushup", **outcome,
        })
        assert response.status_code == 200, response.text
    result = client.get(plan_url, headers=owner, params={"as_of": "2026-12-11"}).json()
    assert result["progression"]["action"] == action
    assert result["progression"]["reason"] == reason
    assert result["progression"]["workout_dates"][0] == dates[-1]
    assert result["revision"] != original["revision"]
    assert client.get(plan_url, headers=owner, params={"as_of": "2026-12-11"}).json() == result
    assert client.get(plan_url, headers=owner, params={"as_of": "2026-12-07"}).json() == original

    if reps is None:
        assert result["status"] == "blocked"
        assert result["reason"] == "workout_discomfort"
        assert result["sessions"] == []
        response = client.put(f"{workout_url}/2026-12-11", headers=owner, json={
            "exercise_key": "floor_pushup", **SKIPPED,
        })
        assert response.status_code == 409
        assert response.json()["detail"]["reason"] == "workout_discomfort"
    else:
        assert all(session["exercise"]["reps_per_set"] == reps for session in result["sessions"])
        if action == "progress":
            response = client.put(f"{workout_url}/2026-12-11", headers=owner, json={
                "exercise_key": "floor_pushup", "status": "performed", "reps_by_set": [6, 6],
                "exertion": 4, "discomfort": 0,
            })
            assert response.status_code == 200, response.text
            assert response.json()["planned_session"]["plan_revision"] == result["revision"]
            followup = client.get(plan_url, headers=owner, params={"as_of": "2026-12-14"}).json()
            assert followup["progression"]["action"] == "hold"
            assert followup["sessions"][0]["exercise"]["reps_per_set"] == 6
