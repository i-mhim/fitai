"""Create one weekly availability profile per user."""

from alembic import op
import sqlalchemy as sa

revision = "0003_weekly_availability"
down_revision = "0002_exercise_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weekly_availability_profiles",
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("days", sa.JSON(), nullable=False),
        sa.Column("equipment", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("weekly_availability_profiles")
