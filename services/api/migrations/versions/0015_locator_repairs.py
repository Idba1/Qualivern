"""locator repairs"""

from alembic import op
import sqlalchemy as sa

revision = '0015'
down_revision = '0014'
branch_labels = depends_on = None


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"qualivern_test": "qualivern_test_runtime", "qualivern_dev": "qualivern_dev_runtime"}[database]
    op.execute("""
        CREATE TABLE locator_repairs (
            project_id UUID NOT NULL,
            source_id UUID NOT NULL,
            attempt_id UUID NOT NULL,
            reviewer_id UUID NOT NULL,
            assertion VARCHAR NOT NULL,
            decision VARCHAR NOT NULL,
            reason VARCHAR NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, source_id) REFERENCES executions (project_id, id),
            FOREIGN KEY(project_id, attempt_id) REFERENCES execution_attempts (project_id, id),
            FOREIGN KEY(project_id, reviewer_id) REFERENCES memberships (project_id, id),
            CHECK (decision in ('approve','reject') AND btrim(reason) <> ''),
            UNIQUE (source_id)
        )
    """)
    op.execute(f"GRANT SELECT, INSERT ON locator_repairs TO {role}")


def downgrade():
    raise RuntimeError("Forward only. Preserve execution and audit history.")
