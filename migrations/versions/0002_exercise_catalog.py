"""Create and seed the initial exercise catalog."""

from alembic import op
import sqlalchemy as sa

revision = "0002_exercise_catalog"
down_revision = "0001_auth_assessments"
branch_labels = None
depends_on = None

PUSHUP = "pushup_repetitions"
HANDSTAND = "handstand_hold"

# Key, name, description, muscles, equipment, difficulty, prerequisites, goals.
EXERCISES = [
    ("wall_pushup", "Wall push-up", "Practice a push-up against a wall.",
     ["chest", "triceps", "shoulders"], "wall", "beginner", [], [PUSHUP]),
    ("high_incline_pushup", "High incline push-up", "Practice a push-up with hands elevated on a high support.",
     ["chest", "triceps", "shoulders"], "stable_surface", "beginner", ["Controlled wall push-up"], [PUSHUP]),
    ("low_incline_pushup", "Low incline push-up", "Practice a push-up with hands on a lower support.",
     ["chest", "triceps", "shoulders"], "stable_surface", "beginner", ["Controlled high incline push-up"], [PUSHUP]),
    ("knee_pushup", "Knee push-up", "Practice a floor push-up with knees supported.",
     ["chest", "triceps", "shoulders"], "none", "beginner", ["Comfortable kneeling support"], [PUSHUP]),
    ("floor_pushup", "Floor push-up", "Practice a standard push-up from the toes.",
     ["chest", "triceps", "shoulders", "core"], "none", "intermediate", ["Controlled incline or knee push-up"], [PUSHUP]),
    ("pause_pushup", "Pause push-up", "Add a controlled pause at the bottom of a floor push-up.",
     ["chest", "triceps", "shoulders", "core"], "none", "intermediate", ["Controlled floor push-up"], [PUSHUP]),
    ("high_plank", "High plank", "Hold a straight-arm plank to practice trunk and shoulder control.",
     ["core", "shoulders"], "none", "beginner", ["Comfortable wrist loading"], [PUSHUP, HANDSTAND]),
    ("quadruped_reach", "Quadruped reach", "Practice shifting weight while reaching one arm from hands and knees.",
     ["core", "shoulders"], "none", "beginner", ["Comfortable wrist and knee loading"], [HANDSTAND]),
    ("plank_shoulder_tap", "Plank shoulder tap", "Practice shifting weight while maintaining a stable high plank.",
     ["core", "shoulders"], "none", "intermediate", ["Stable high plank"], [HANDSTAND]),
    ("dead_bug", "Dead bug", "Practice trunk control while moving opposite limbs from a supine position.",
     ["core"], "none", "beginner", [], [HANDSTAND]),
    ("tuck_hollow_hold", "Tuck hollow hold", "Practice a tucked hollow position on the floor.",
     ["core"], "none", "beginner", ["Controlled trunk position during a dead bug"], [HANDSTAND]),
    ("hollow_body_hold", "Hollow body hold", "Practice a hollow position with a longer lever.",
     ["core"], "none", "intermediate", ["Stable tuck hollow hold"], [HANDSTAND]),
    ("wall_slide", "Wall slide", "Practice controlled overhead shoulder movement against a wall.",
     ["shoulders", "upper_back"], "wall", "beginner", ["Comfortable overhead range"], [HANDSTAND]),
    ("floor_pike_hold", "Floor pike hold", "Practice shoulder loading in a partial inversion with feet on the floor.",
     ["shoulders", "core"], "none", "intermediate", ["Comfortable wrist loading", "Controlled overhead shoulder position"], [HANDSTAND]),
    ("wall_handstand_hold", "Wall-supported handstand hold", "Practice handstand alignment with wall support.",
     ["shoulders", "core", "forearms"], "wall", "advanced", ["Inversion experience", "Controlled entry and exit"], [HANDSTAND]),
    ("freestanding_handstand", "Freestanding handstand practice", "Practice an unsupported handstand with a qualified spotter.",
     ["shoulders", "core", "forearms"], "spotter", "advanced", ["Stable wall-supported hold", "Controlled bailout"], [HANDSTAND]),
]

PROGRESSIONS = [
    ("wall_pushup", "high_incline_pushup", "Repeat controlled wall push-ups with stable trunk position."),
    ("high_incline_pushup", "low_incline_pushup", "Maintain consistent depth and body position at the higher incline."),
    ("low_incline_pushup", "floor_pushup", "Maintain controlled depth and a stable body line at the lower incline."),
    ("knee_pushup", "floor_pushup", "Repeat controlled knee push-ups and demonstrate a stable high plank."),
    ("floor_pushup", "pause_pushup", "Repeat full-range floor push-ups with controlled lowering."),
    ("quadruped_reach", "plank_shoulder_tap", "Maintain trunk control during reaches and demonstrate a stable high plank."),
    ("high_plank", "plank_shoulder_tap", "Hold a stable high plank and shift weight without losing trunk control."),
    ("tuck_hollow_hold", "hollow_body_hold", "Maintain trunk position as the legs gradually extend."),
    ("floor_pike_hold", "wall_handstand_hold", "Demonstrate pike control and a controlled wall-supported entry and exit with qualified supervision."),
    ("wall_handstand_hold", "freestanding_handstand", "Demonstrate stable wall-supported alignment and a controlled bailout with a qualified spotter."),
]


def upgrade():
    exercises = op.create_table(
        "exercises",
        sa.Column("key", sa.String(60), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("muscle_groups", sa.JSON, nullable=False),
        sa.Column("equipment", sa.String(30), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("prerequisites", sa.JSON, nullable=False),
    )
    tags = op.create_table(
        "exercise_goal_tags",
        sa.Column("exercise_key", sa.String(60), sa.ForeignKey("exercises.key", ondelete="CASCADE"), primary_key=True),
        sa.Column("goal_type", sa.String(40), primary_key=True),
    )
    progressions = op.create_table(
        "exercise_progressions",
        sa.Column("from_key", sa.String(60), sa.ForeignKey("exercises.key", ondelete="CASCADE"), primary_key=True),
        sa.Column("to_key", sa.String(60), sa.ForeignKey("exercises.key", ondelete="CASCADE"), primary_key=True),
        sa.Column("advancement_criteria", sa.String(500), nullable=False),
        sa.CheckConstraint("from_key <> to_key", name="ck_exercise_progression_distinct"),
    )
    fields = ["key", "name", "description", "muscle_groups", "equipment", "difficulty", "prerequisites"]
    op.bulk_insert(exercises, [dict(zip(fields, row[:-1], strict=True)) for row in EXERCISES])
    op.bulk_insert(tags, [
        {"exercise_key": row[0], "goal_type": goal_type}
        for row in EXERCISES for goal_type in row[-1]
    ])
    op.bulk_insert(progressions, [
        {"from_key": source, "to_key": target, "advancement_criteria": criteria}
        for source, target, criteria in PROGRESSIONS
    ])


def downgrade():
    op.drop_table("exercise_progressions")
    op.drop_table("exercise_goal_tags")
    op.drop_table("exercises")
