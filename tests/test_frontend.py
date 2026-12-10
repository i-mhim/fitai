from test_feasibility_api import client, register, start


def test_frontend_and_assets_are_served_from_the_api_origin():
    response = client.get("/")
    assert response.status_code == 200
    assert "<title>FitAI" in response.text
    for filename in ("app.js", "styles.css"):
        url = f"/assets/frontend/{filename}"
        assert url in response.text
        assert client.get(url).status_code == 200


def test_latest_assessment_is_owner_scoped():
    assert client.get("/v1/assessments/latest").status_code == 401
    owner = register()
    other = register()
    assert client.get("/v1/assessments/latest", headers=owner).status_code == 404
    start(owner)
    latest = start(owner, weeks=12)
    assert client.get("/v1/assessments/latest", headers=owner).json() == latest
    handstand = start(owner, goal_type="handstand_hold")
    assert client.get("/v1/assessments/latest", headers=owner).json() == handstand
    assert client.get(
        "/v1/assessments/latest", headers=owner, params={"goal_type": "pushup_repetitions"}
    ).json() == latest
    assert client.get("/v1/assessments/latest", headers=other).status_code == 404
