"""build receipts"""

from alembic import op
import sqlalchemy as sa

revision = '0016'
down_revision = '0015'
branch_labels = depends_on = None


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"qualivern_test": "qualivern_test_runtime", "qualivern_dev": "qualivern_dev_runtime"}[database]
    op.execute("""
        CREATE TABLE build_receipts (
            project_id UUID NOT NULL,
            job_id UUID NOT NULL,
            event_key VARCHAR NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, job_id) REFERENCES executions (project_id, id),
            UNIQUE (project_id, event_key),
            UNIQUE (job_id)
        )
    """)
    op.execute(f"GRANT SELECT, INSERT ON build_receipts TO {role}")


def downgrade():
    raise RuntimeError("Forward only. Preserve execution and audit history.")
