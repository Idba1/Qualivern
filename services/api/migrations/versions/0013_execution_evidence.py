"""execution evidence"""

from alembic import op
import sqlalchemy as sa

revision = '0013'
down_revision = '0012'
branch_labels = depends_on = None


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"qualivern_test": "qualivern_test_runtime", "qualivern_dev": "qualivern_dev_runtime"}[database]
    op.execute("""
        CREATE TABLE executions (
            project_id UUID NOT NULL,
            requested_by UUID NOT NULL,
            baseline_id UUID NOT NULL,
            case_id UUID NOT NULL,
            case_version_id UUID NOT NULL,
            profile VARCHAR NOT NULL,
            binding JSONB NOT NULL,
            state VARCHAR NOT NULL,
            version INTEGER NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, requested_by) REFERENCES memberships (project_id, id),
            FOREIGN KEY(project_id, case_id) REFERENCES test_cases (project_id, id),
            FOREIGN KEY(case_id, case_version_id) REFERENCES case_versions (case_id, id),
            UNIQUE (project_id, id),
            CHECK (state in ('queued','running','cancelling','cancelled','completed','blocked','interrupted','incomplete')),
            FOREIGN KEY(project_id) REFERENCES projects (id),
            FOREIGN KEY(baseline_id) REFERENCES baselines (id)
        )
    """)
    op.execute("""
        CREATE INDEX execution_pool ON executions (state, created_at)
    """)
    op.execute(f"GRANT SELECT, INSERT ON executions TO {role}")
    op.execute("""
        CREATE TABLE execution_attempts (
            project_id UUID NOT NULL,
            job_id UUID NOT NULL,
            number INTEGER NOT NULL,
            lease TIMESTAMP WITH TIME ZONE NOT NULL,
            finished TIMESTAMP WITH TIME ZONE,
            outcome VARCHAR,
            observation JSONB,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, job_id) REFERENCES executions (project_id, id),
            UNIQUE (project_id, id),
            UNIQUE (job_id, number),
            CHECK (number between 1 and 2 AND (outcome IS NULL) = (finished IS NULL)),
            CHECK (outcome in ('passed','failed','interrupted','incomplete','cancelled'))
        )
    """)
    op.execute(f"GRANT SELECT, INSERT ON execution_attempts TO {role}")
    op.execute("""
        CREATE TABLE artifacts (
            project_id UUID NOT NULL,
            attempt_id UUID,
            result_id UUID,
            media VARCHAR NOT NULL,
            digest BYTEA NOT NULL,
            state VARCHAR NOT NULL,
            expires TIMESTAMP WITH TIME ZONE NOT NULL,
            encrypted BYTEA,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, attempt_id) REFERENCES execution_attempts (project_id, id),
            CHECK (num_nonnulls(attempt_id,result_id) = 1 AND state in ('redacted','expired','quarantined')),
            CHECK (octet_length(digest) = 32 AND octet_length(encrypted) <= 524316),
            FOREIGN KEY(project_id) REFERENCES projects (id),
            FOREIGN KEY(result_id) REFERENCES step_results (id)
        )
    """)
    op.execute("""
        CREATE INDEX artifacts_expiry ON artifacts (expires) WHERE state = 'redacted'
    """)
    op.execute(f"GRANT SELECT, INSERT ON artifacts TO {role}")
    op.execute(f"GRANT UPDATE (state,version) ON executions TO {role}")
    op.execute(f"GRANT UPDATE (finished,outcome,observation) ON execution_attempts TO {role}")
    op.execute(f"GRANT UPDATE (state,encrypted) ON artifacts TO {role}")


def downgrade():
    raise RuntimeError("Forward only. Preserve execution and audit history.")
