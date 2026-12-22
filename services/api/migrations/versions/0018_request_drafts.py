"""Save one private local request profile per operator membership."""

from alembic import op
import sqlalchemy as sa

revision = "0018"
down_revision = "0017"
branch_labels = depends_on = None


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"qualivern_test": "qualivern_test_runtime", "qualivern_dev": "qualivern_dev_runtime"}[database]
    op.execute("""
        CREATE TABLE request_drafts (
            id UUID PRIMARY KEY,
            project_id UUID NOT NULL,
            owner_id UUID NOT NULL UNIQUE,
            profile VARCHAR NOT NULL CHECK (profile IN ('api', 'api-empty', 'api-timeout')),
            version INTEGER NOT NULL CHECK (version > 0),
            created_at TIMESTAMPTZ DEFAULT now() NOT NULL,
            FOREIGN KEY (project_id, owner_id) REFERENCES memberships (project_id, id)
        )
    """)
    op.execute(f"GRANT SELECT, INSERT, UPDATE (profile, version) ON request_drafts TO {role}")


def downgrade():
    raise RuntimeError("Forward only. Preserve private drafts and audit history.")
