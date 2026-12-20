"""Independent review of a fixed case validation. Runtime access is append-only."""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def _identity(actor):
    return (
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column(actor, sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["project_id", actor], ["memberships.project_id", "memberships.id"]),
    )


def _review_link():
    return (
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["project_id", "review_id"], ["case_reviews.project_id", "case_reviews.id"]),
    )


def upgrade():
    op.create_table(
        "case_reviews", *_identity("submitted_by"),
        sa.Column("validation_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("snapshot_hash", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["project_id", "validation_id"], ["validations.project_id", "validations.id"]),
        sa.UniqueConstraint("project_id", "id"),
    )
    op.create_index("case_reviews_queue", "case_reviews", ["project_id", "created_at", "id"])
    op.create_table(
        "case_assessments", *_identity("reviewer_id"), *_review_link(),
        sa.Column("finding_id", sa.Uuid(), sa.ForeignKey("validation_findings.id"), nullable=False),
        sa.Column("interpretation", sa.String(), nullable=False),
        sa.Column("evidence", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.UniqueConstraint("review_id", "finding_id"),
        sa.CheckConstraint("btrim(interpretation) <> '' AND btrim(evidence) <> '' AND btrim(reason) <> ''"),
    )
    op.create_table(
        "case_decisions", *_identity("reviewer_id"), *_review_link(),
        sa.Column("outcome", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("snapshot_hash", sa.String(), nullable=False),
        sa.Column("policy_version", sa.String(), nullable=False),
        sa.UniqueConstraint("review_id"),
        sa.CheckConstraint("outcome in ('approved','returned','rejected') AND btrim(reason) <> ''"),
    )
    role = {
        "qualivern_dev": "qualivern_dev_runtime",
        "qualivern_test": "qualivern_test_runtime",
    }[op.get_bind().scalar(sa.text("SELECT current_database()"))]
    for table in ("case_reviews", "case_assessments", "case_decisions"):
        op.execute(f"GRANT SELECT, INSERT ON {table} TO {role}")


def downgrade():
    for table in ("case_decisions", "case_assessments", "case_reviews"):
        op.drop_table(table)
