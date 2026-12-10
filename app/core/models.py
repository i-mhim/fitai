"""Database entities. Assessments belong to users; answers are append-only."""
from datetime import date, datetime, timezone
from uuid import uuid4
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.db import Base


def new_id() -> str:
    return str(uuid4())


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    assessments: Mapped[list["AssessmentRecord"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class AssessmentRecord(Base):
    __tablename__ = "assessment_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    goal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    target_value: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    question_bank_version: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="in_progress")
    safety_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    owner: Mapped[User] = relationship(back_populates="assessments")
    answers: Mapped[list["AssessmentAnswer"]] = relationship(back_populates="assessment", cascade="all, delete-orphan", order_by="AssessmentAnswer.position")


class AssessmentAnswer(Base):
    __tablename__ = "assessment_answers"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_assessment_question"),
        UniqueConstraint("assessment_id", "position", name="uq_assessment_position"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    assessment_id: Mapped[str] = mapped_column(String(36), ForeignKey("assessment_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    question_id: Mapped[str] = mapped_column(String(100), nullable=False)
    question_version: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[int | str] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    assessment: Mapped[AssessmentRecord] = relationship(back_populates="answers")


class Exercise(Base):
    __tablename__ = "exercises"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(500))
    muscle_groups: Mapped[list[str]] = mapped_column(JSON)
    equipment: Mapped[str] = mapped_column(String(30))
    difficulty: Mapped[str] = mapped_column(String(20))
    prerequisites: Mapped[list[str]] = mapped_column(JSON)

    goal_tags: Mapped[list["ExerciseGoalTag"]] = relationship(order_by="ExerciseGoalTag.goal_type")
    progressions: Mapped[list["ExerciseProgression"]] = relationship(
        foreign_keys="ExerciseProgression.from_key", order_by="ExerciseProgression.to_key"
    )
    regressions: Mapped[list["ExerciseProgression"]] = relationship(
        foreign_keys="ExerciseProgression.to_key", order_by="ExerciseProgression.from_key"
    )


class ExerciseGoalTag(Base):
    __tablename__ = "exercise_goal_tags"

    exercise_key: Mapped[str] = mapped_column(
        ForeignKey("exercises.key", ondelete="CASCADE"), primary_key=True
    )
    goal_type: Mapped[str] = mapped_column(String(40), primary_key=True)


class ExerciseProgression(Base):
    __tablename__ = "exercise_progressions"
    __table_args__ = (CheckConstraint("from_key <> to_key", name="ck_exercise_progression_distinct"),)

    from_key: Mapped[str] = mapped_column(ForeignKey("exercises.key", ondelete="CASCADE"), primary_key=True)
    to_key: Mapped[str] = mapped_column(ForeignKey("exercises.key", ondelete="CASCADE"), primary_key=True)
    advancement_criteria: Mapped[str] = mapped_column(String(500))


class WeeklyAvailabilityProfile(Base):
    __tablename__ = "weekly_availability_profiles"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    days: Mapped[list[dict[str, str | int]]] = mapped_column(JSON)
    equipment: Mapped[list[str]] = mapped_column(JSON)


class WorkoutLog(Base):
    __tablename__ = "workout_logs"

    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assessment_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    workout_date: Mapped[date] = mapped_column(Date, primary_key=True)
    exercise_key: Mapped[str] = mapped_column(String(60))
    plan_policy_version: Mapped[str] = mapped_column(String(60))
    planned_session: Mapped[dict] = mapped_column(JSON)
    outcome: Mapped[dict] = mapped_column(JSON)
