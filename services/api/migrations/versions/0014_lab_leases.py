"""lab leases"""

from alembic import op
import sqlalchemy as sa

revision = '0014'
down_revision = '0013'
branch_labels = depends_on = None


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"qualivern_test": "qualivern_test_runtime", "qualivern_dev": "qualivern_dev_runtime"}[database]
    op.execute("""
        CREATE TABLE lab_leases (
            project_id UUID NOT NULL,
            owner_id UUID NOT NULL,
            target VARCHAR NOT NULL,
            build VARCHAR NOT NULL,
            expires TIMESTAMP WITH TIME ZONE NOT NULL,
            state VARCHAR NOT NULL,
            version INTEGER NOT NULL,
            id UUID NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(project_id, owner_id) REFERENCES memberships (project_id, id),
            CHECK (state in ('reserved','queued','running','released','quarantined')),
            FOREIGN KEY(project_id) REFERENCES projects (id)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX exclusive_lab ON lab_leases (target) WHERE state <> 'released'
    """)
    op.execute(f"GRANT SELECT, INSERT ON lab_leases TO {role}")
    op.execute(f"GRANT UPDATE (state,version) ON lab_leases TO {role}")


def downgrade():
    raise RuntimeError("Forward only. Preserve execution and audit history.")
