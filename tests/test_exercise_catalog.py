from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import ExerciseProgression
from app.main import app

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def catalog(tmp_path_factory):
    import os

    url = f"sqlite:///{tmp_path_factory.mktemp('exercise-catalog') / 'catalog.db'}"
    env = {**os.environ, "DATABASE_URL": url}

    def migrate(*args):
        subprocess.run([sys.executable, "-m", "alembic", *args], cwd=ROOT, env=env, check=True)

    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    def catalog_db():
        with Session(engine) as session:
            yield session

    migrate("upgrade", "0001_auth_assessments")
    migrate("upgrade", "head")
    migrate("check")
    app.dependency_overrides[get_db] = catalog_db
    try:
        yield TestClient(app), engine
    finally:
        app.dependency_overrides.pop(get_db)
        migrate("downgrade", "0001_auth_assessments")
        tables = inspect(engine).get_table_names()
        assert "exercises" not in tables
        assert "assessment_sessions" in tables
        engine.dispose()


def test_seeded_catalog_has_valid_progressions_and_regressions(catalog):
    client, _ = catalog
    response = client.get("/v1/exercises")
    assert response.status_code == 200
    exercises = {entry["key"]: entry for entry in response.json()}
    assert len(exercises) == 16
    assert {tag for item in exercises.values() for tag in item["goal_tags"]} == {
        "pushup_repetitions", "handstand_hold"
    }

    def visit(key, ancestors):
        assert key not in ancestors
        for progression in exercises[key]["progressions"]:
            target = progression["exercise_key"]
            assert progression["advancement_criteria"]
            assert key in exercises[target]["regressions"]
            visit(target, ancestors | {key})

    for key in exercises:
        visit(key, set())


def test_catalog_combines_search_goal_equipment_and_difficulty(catalog):
    client, _ = catalog
    response = client.get(
        "/v1/exercises?goal_type=pushup_repetitions&equipment=none&equipment=wall"
        "&difficulty=beginner&q=%20PuSh-Up%20"
    )
    assert response.status_code == 200
    assert [entry["key"] for entry in response.json()] == ["knee_pushup", "wall_pushup"]
    assert client.get("/v1/exercises?q=%25").json() == []
    assert client.get("/v1/exercises?equipment=unknown").status_code == 422


@pytest.mark.parametrize("target", ["missing_exercise", "floor_pushup"])
def test_database_rejects_dangling_and_self_referencing_progressions(catalog, target):
    _, engine = catalog
    with Session(engine) as session:
        session.add(ExerciseProgression(
            from_key="floor_pushup", to_key=target, advancement_criteria="Controlled form."
        ))
        with pytest.raises(IntegrityError):
            session.commit()
