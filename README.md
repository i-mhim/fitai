# FitAI Backend · Phase 5A

FastAPI backend with goal validation, adaptive fitness assessments, persisted user-owned answers, a conservative goal feasibility endpoint, and a curated exercise catalog. This is a prototype, **not** medical clearance, a training prescription, or an accuracy-validated achievement-date predictor.

## Local development (Mac/Linux)

1. Install Python 3.11+ and Docker Desktop.
2. From the repository root, run `cp .env.example .env`. If you already have `.env`, edit it instead of overwriting your local settings.
3. Run `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`, and paste its output into `FITAI_JWT_SECRET=` in your local `.env`. **Never commit your actual secret.**
4. Ensure `DATABASE_URL` inside `.env` uses **localhost:5433**. Docker publishes host port 5433 while the container listens on 5432.
5. Start PostgreSQL with `docker compose up -d db` (recreate existing containers if changing published ports).
6. Set up Python with `python3 -m venv .venv && source .venv/bin/activate`.
7. Install dependencies with `python -m pip install -r requirements.txt`.
8. Apply schema migrations: `python -m alembic upgrade head`.
9. Start the API: `python -m uvicorn app.main:app --reload`.
10. Open http://127.0.0.1:8000/docs.

The app automatically loads the repository-root `.env` file **before** it constructs the database engine, and shell environment variables take priority. You no longer need `source .env` just to start the Python API.

## Training dashboard

Open [FitAI](http://127.0.0.1:8000/) after starting the backend. Create an account
or sign in, complete a push-up assessment, and set your weekly availability.
The dashboard shows your adaptive plan and lets you record or edit workouts.
It resumes your latest push-up assessment after sign-in. Authentication is scoped to
the browser tab and lasts until sign-out, tab closure, or token expiry.

The frontend is served by FastAPI and uses the same origin as the API.

## API testing

1. Register with `POST /v1/auth/register` using `{"email":"you@example.com","password":"a-long-unique-password"}`.
2. Use the returned bearer token with the **Authorize** button in API docs.
3. Create an assessment with `POST /v1/assessments`; e.g. `{"goal_type":"handstand_hold","target_value":10,"requested_weeks":8}`.
4. Complete each question using `POST /v1/assessments/{assessment_id}/answers`.
5. Query `GET /v1/assessments/{assessment_id}/feasibility` for the conservative feasibility assessment.

Run the complete test suite with `python -m pytest -q`. Tests use isolated SQLite; GitHub Actions also runs a PostgreSQL migration smoke test.

## Exercise catalog

`GET /v1/exercises` lists the curated catalog and accepts optional `q`, `goal_type`, `difficulty`, and `equipment` filters. Repeat `equipment` to match any of the selected requirements.

For example, `GET /v1/exercises?goal_type=pushup_repetitions&equipment=none&equipment=wall` lists push-up exercises that require no equipment or a wall. An empty result is returned as `[]`.

The catalog is public and read-only. Entries include prerequisites, progression criteria, and links to easier variants where available. Filters match catalog metadata. Individual suitability still depends on the user's assessment. The Alembic migration creates and seeds the catalog.

## Weekly availability

Use your bearer token with `GET /v1/availability` to read your profile and
`PUT /v1/availability` to replace it. GET returns 404 until the first PUT.

```json
{"days": [{"weekday": "monday", "session_minutes": 30}], "equipment": ["wall"]}
```

Use lowercase weekday names and whole-minute durations from 1 to 1440. Equipment
uses the catalog values (`none`, `wall`, `stable_surface`, and `spotter`).
Each weekday and equipment value can appear once. Empty lists are accepted.

## Weekly push-up plan

Send `GET /v1/assessments/{assessment_id}/weekly-plan` with the assessment
owner's bearer token. The preview recomputes feasibility from persisted answers
and reads the current catalog and availability profile. A ready response
contains up to three 10-minute sessions on nonconsecutive available weekdays,
including across the Sunday–Monday boundary. Each session lists one exercise,
sets, repetitions, and rest. Its policy version identifies the fixed starter
rules. A blocked response includes a reason and the feasibility result.

The first policy considers wall push-ups when a wall is available and floor
push-ups when the assessment reports at least two controlled floor repetitions.
It uses catalog prerequisites and skips catalog entries outside those two
validated variants. Floor volume is capped at half of the reported single-set
baseline, up to five reps per set. Sessions are relative to weekdays and can be
previewed again after changing availability. The preview uses self-reported
evidence and leaves goal dates to the feasibility result.

### Adaptive progression

The weekly plan includes a `progression` decision with a reason and the workout
dates it considered. Use the optional `as_of=YYYY-MM-DD` query parameter to
preview a specific training date. The default is the current UTC date. Only
logs strictly before that date contribute, and a first workout save uses its
workout date as the cutoff.

- **Progress** after two comparable sessions complete all planned reps with
  exertion at most 5 and explicitly reported zero discomfort. The policy
  restores a reduced set first, then adds one rep per set up to the volume cap.
- **Regress** after incomplete reps, exertion of 8 or higher, reported mild
  discomfort, or two comparable skipped sessions. The policy reduces reps by
  one first, then reduces sets if needed.
- **Hold** while more feedback is needed, after a single skip, or at a volume
  limit. Performance decisions use the most recent comparable sessions in a
  14-day window.
- **Pause** when the latest log reports discomfort of 4 or higher. This blocks
  new sessions for that assessment while that log is the latest evidence.

Progression stays on the exercise selected by the planner. Each generated
decision and schedule has a deterministic revision identifier, which workout
logs preserve in their session snapshot. A historical preview uses current
availability and current log data, including corrections.

## Workout history

Use `PUT /v1/assessments/{assessment_id}/workouts/{workout_date}` with the
assessment owner's bearer token. Use the local workout date in YYYY-MM-DD
format and the exercise key from the plan.

```json
{"exercise_key": "floor_pushup", "status": "performed", "reps_by_set": [5, 3], "exertion": 7, "discomfort": 1}
```

Each entry in `reps_by_set` records the repetitions in one completed set.
Exertion and discomfort are optional whole-number ratings from 0 to 10.
For a skipped exercise, use `status: "skipped"` with no sets or exertion.
You can still record discomfort.

The first save requires a session on that weekday in the current weekly plan.
It preserves the planned session and policy version alongside the actual
outcome. Repeating PUT on the same assessment and date replaces the outcome
while retaining the original session, even after availability changes.

Use `GET /v1/assessments/{assessment_id}/workouts` for newest-first history.
The default page size is 50. Set `limit` to 1–100 and pass the last returned
workout date as `before` to retrieve older entries.

## Security notes

- Rotate any JWT signing secret previously committed to GitHub. The historical Git commit containing a secret can remain accessible even if the current branch changes. Deleting a line in a later commit does **not** remove the leaked value from git history.
- Changing the signing secret invalidates previously issued JWTs using the old key. After rotation, restart the API and log in again.
- Never check `.env`, production credentials, or real health/assessment data into Git.
- Authentication is still a development prototype: password-reset, abuse throttling, email verification, account deletion, and additional security and privacy controls are not yet implemented. Do not expose this app publicly as a consumer health service.
- The old assessment API now requires authentication. Goal preview remains public.
