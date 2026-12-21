"""M16 protected report previews. Snapshots are frozen at creation, so the runtime role may only
insert them. No export or publication table exists while D7 is open."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('report_snapshots',
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('code', sa.String(), nullable=False),
    sa.Column('template', sa.String(), nullable=False),
    sa.Column('baseline_id', sa.Uuid(), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('content', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('content_hash', sa.String(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("template in ('test_summary','defects','coverage','readiness')", name='report_snapshots_template'),
    sa.ForeignKeyConstraint(['baseline_id'], ['baselines.id'], ),
    sa.ForeignKeyConstraint(['project_id', 'created_by'], ['memberships.project_id', 'memberships.id'], ),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('project_id', 'code'),
    sa.UniqueConstraint('project_id', 'id')
    )
    op.create_index('report_snapshots_created', 'report_snapshots', ['project_id', 'created_at', 'id'], unique=False)
    role = {
        "qualivern_dev": "qualivern_dev_runtime",
        "qualivern_test": "qualivern_test_runtime",
    }[op.get_bind().scalar(sa.text("SELECT current_database()"))]
    op.execute(f"GRANT SELECT, INSERT ON report_snapshots TO {role}")


def downgrade() -> None:
    # Snapshots record what members saw at a time. Refuse rather than delete history.
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM report_snapshots")):
        raise RuntimeError("Report snapshots exist. Downgrade would lose preview history.")
    op.drop_index('report_snapshots_created', table_name='report_snapshots')
    op.drop_table('report_snapshots')
