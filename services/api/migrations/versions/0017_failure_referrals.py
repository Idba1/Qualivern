"""failure referrals"""

from alembic import op
import sqlalchemy as sa

revision = '0017'
down_revision = '0016'
branch_labels = depends_on = None


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"qualivern_test": "qualivern_test_runtime", "qualivern_dev": "qualivern_dev_runtime"}[database]
    op.execute("""
        CREATE TABLE failure_referrals (
            project_id UUID NOT NULL,
            attempt_id UUID NOT NULL,
            run_id UUID,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, attempt_id) REFERENCES execution_attempts (project_id, id),
            FOREIGN KEY(project_id, run_id) REFERENCES test_runs (project_id, id),
            UNIQUE (attempt_id),
            UNIQUE (run_id)
        )
    """)
    op.execute(f"GRANT SELECT, INSERT ON failure_referrals TO {role}")
    op.execute(f"GRANT UPDATE (run_id) ON failure_referrals TO {role}")


def downgrade():
    raise RuntimeError("Forward only. Preserve execution and audit history.")
