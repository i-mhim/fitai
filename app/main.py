from fastapi import FastAPI
from app.auth.router import router as auth_router
from app.assessments.router import router as assessments_router
from app.availability.router import router as availability_router
from app.exercises.router import router as exercises_router
from app.feasibility.router import router as feasibility_router
from app.goals.router import router as goals_router
from app.planner.router import router as planner_router
from app.workouts.router import router as workouts_router

app = FastAPI(title="Adaptive Fitness API", version="0.5.0")
app.include_router(auth_router)
app.include_router(goals_router)
app.include_router(assessments_router)
app.include_router(feasibility_router)
app.include_router(exercises_router)
app.include_router(availability_router)
app.include_router(planner_router)
app.include_router(workouts_router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
