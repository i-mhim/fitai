import pytest

from test_feasibility_api import client, register, start
from test_weekly_planner import completed_pushup, pushup_catalog, put_availability


def workout_url(headers):
    preview_url = completed_pushup(headers, 12)
    return preview_url.removesuffix("/weekly-plan") + "/workouts"


def test_workout_history_records_actual_sets_and_preserves_plan_snapshot(pushup_catalog):
    headers = register()
    other = register()
    url = workout_url(headers)
    day = url + "/2026-12-07"
    put_availability(headers, ["monday", "wednesday"], minutes=20)
    assert client.get(url, headers=headers).json() == []
    assert client.get(url).status_code == 401
    assert client.get(url, headers=other).status_code == 404

    outcome = {
        "exercise_key": "floor_pushup", "status": "performed",
        "reps_by_set": [5, 3, 2], "exertion": 7, "discomfort": 1,
    }
    assert client.put(day, headers=other, json=outcome).status_code == 404
    assert client.put(day, json=outcome).status_code == 401
    assert client.put(url + "/2026-12-08", headers=headers, json=outcome).status_code == 409
    assert client.put(day, headers=headers, json={**outcome, "exercise_key": "wall_pushup"}).status_code == 409
    response = client.put(day, headers=headers, json=outcome)
    assert response.status_code == 200, response.text
    logged = response.json()
    assert logged["workout_date"] == "2026-12-07"
    assert logged["outcome"] == outcome
    assert logged["planned_session"]["exercise"]["sets"] == 2
    assert logged["planned_session"]["available_minutes"] == 20
    assert client.put(day, headers=headers, json=outcome).json() == logged

    skipped = {"exercise_key": "floor_pushup", "status": "skipped", "discomfort": 3}
    response = client.put(url + "/2026-12-09", headers=headers, json=skipped)
    assert response.status_code == 200, response.text
    assert response.json()["outcome"] == {**skipped, "reps_by_set": [], "exertion": None}

    put_availability(headers, ["friday"])
    corrected = {**outcome, "reps_by_set": [5, 4]}
    updated = client.put(day, headers=headers, json=corrected).json()
    assert updated == {**logged, "outcome": corrected}
    history = client.get(url, headers=headers).json()
    assert [log["workout_date"] for log in history] == ["2026-12-09", "2026-12-07"]
    assert client.get(url, headers=headers, params={"limit": 1}).json() == history[:1]
    assert client.get(url, headers=headers, params={"before": "2026-12-09"}).json() == [updated]


@pytest.mark.parametrize("outcome", [
    {"status": "performed"},
    {"status": "performed", "reps_by_set": [0]},
    {"status": "performed", "reps_by_set": [True]},
    {"status": "performed", "reps_by_set": [2], "exertion": 11},
    {"status": "performed", "reps_by_set": [2], "discomfort": -1},
    {"status": "skipped", "reps_by_set": [2]},
    {"status": "skipped", "exertion": 0},
])
def test_invalid_outcomes_are_rejected(outcome):
    headers = register()
    url = workout_url(headers)
    response = client.put(url + "/2026-12-07", headers=headers, json={
        "exercise_key": "floor_pushup", **outcome,
    })
    assert response.status_code == 422
    assert client.get(url, headers=headers).json() == []


def test_blocked_plan_cannot_create_workout():
    headers = register()
    assessment_id = start(headers)["assessment_id"]
    response = client.put(f"/v1/assessments/{assessment_id}/workouts/2026-12-07", headers=headers, json={
        "exercise_key": "wall_pushup", "status": "skipped",
    })
    assert response.status_code == 409
    assert response.json()["detail"]["reason"] == "feasibility_blocked"
