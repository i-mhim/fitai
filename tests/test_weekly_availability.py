from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.main import app


def authenticate(client):
    response = client.post(
        "/v1/auth/register",
        json={"email": f"{uuid4()}@example.com", "password": "a-good-test-password"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_weekly_availability_is_private_and_replaced():
    with TestClient(app) as client:
        url = "/v1/availability"
        owner = authenticate(client)
        other = authenticate(client)
        profile = {"days": [{"weekday": "monday", "session_minutes": 30}], "equipment": ["wall"]}
        assert client.get(url).status_code == 401
        assert client.put(url, json=profile).status_code == 401
        assert client.get(url, headers=owner).status_code == 404
        assert client.put(url, headers=owner, json=profile).json() == profile
        assert client.get(url, headers=owner).json() == profile
        assert client.get(url, headers=other).status_code == 404
        replacement = {"days": [], "equipment": []}
        other_profile = {"days": [{"weekday": "sunday", "session_minutes": 45}], "equipment": []}
        assert client.put(url, headers=other, json=other_profile).json() == other_profile
        for _ in range(2):
            assert client.put(url, headers=owner, json=replacement).json() == replacement
        assert client.get(url, headers=owner).json() == replacement
        assert client.get(url, headers=other).json() == other_profile


@pytest.mark.parametrize(
    ("days", "equipment"),
    [
        ([{"weekday": "monday", "session_minutes": 0}], []),
        ([{"weekday": "monday", "session_minutes": 1441}], []),
        ([{"weekday": "monday", "session_minutes": True}], []),
        ([{"weekday": "monday", "session_minutes": 10}] * 2, []),
        ([{"weekday": "someday", "session_minutes": 20}], []),
        ([], ["unknown"]),
        ([], ["wall", "wall"]),
    ],
)
def test_availability_rejects_invalid_profiles(days, equipment):
    with TestClient(app) as client:
        headers = authenticate(client)
        response = client.put("/v1/availability", headers=headers, json={"days": days, "equipment": equipment})
        assert response.status_code == 422
        assert client.get("/v1/availability", headers=headers).status_code == 404
