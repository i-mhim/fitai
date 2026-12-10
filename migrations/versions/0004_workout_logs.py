"""Persist dated workout outcomes with their planned session snapshot."""

from alembic import op
import sqlalchemy as sa

revision = "0004_workout_logs"
down_revision = "0003_weekly_availability"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "workout_logs",
        sa.Column(
            "assessment_id", sa.String(36),
            sa.ForeignKey("assessment_sessions.id", ondelete="CASCADE"), primary_key=True,
        ),
        sa.Column("workout_date", sa.Date(), primary_key=True),
        sa.Column("exercise_key", sa.String(60), nullable=False),
        sa.Column("plan_policy_version", sa.String(60), nullable=False),
        sa.Column("planned_session", sa.JSON(), nullable=False),
        sa.Column("outcome", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("workout_logs")
