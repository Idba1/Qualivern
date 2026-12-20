"""m01_provider_links"""

from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('provider_links',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('provider', sa.String(), nullable=False),
        sa.Column('subject_digest', sa.LargeBinary(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("provider IN ('google','github') AND octet_length(subject_digest)=32"),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('provider', 'subject_digest'),
        sa.UniqueConstraint('user_id', 'provider')
    )
    op.create_table('oauth_flows',
        sa.Column('provider', sa.String(), nullable=False),
        sa.Column('channel', sa.String(), nullable=False),
        sa.Column('session_id', sa.Uuid(), nullable=True),
        sa.Column('app_challenge', sa.String(), nullable=True),
        sa.Column('browser_digest', sa.LargeBinary(), nullable=True),
        sa.Column('state_digest', sa.LargeBinary(), nullable=True),
        sa.Column('subject_digest', sa.LargeBinary(), nullable=True),
        sa.Column('handoff_digest', sa.LargeBinary(), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("channel IN ('web','native') AND (channel='native')=(app_challenge IS NOT NULL)"),
        sa.CheckConstraint("provider IN ('google','github')"),
        sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('state_digest')
    )
    op.create_index(op.f('ix_oauth_flows_expires_at'), 'oauth_flows', ['expires_at'], unique=False)

    role = {
        "qualivern_dev": "qualivern_dev_runtime",
        "qualivern_test": "qualivern_test_runtime",
    }[op.get_bind().scalar(sa.text("SELECT current_database()"))]
    op.execute(f"GRANT SELECT, INSERT ON provider_links TO {role}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON oauth_flows TO {role}")


def downgrade() -> None:
    op.execute("LOCK TABLE provider_links, oauth_flows IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS(SELECT 1 FROM provider_links) "
                                    "OR EXISTS(SELECT 1 FROM oauth_flows)")):
        raise RuntimeError("Refusing to discard provider links or pending sign-ins.")

    op.drop_index(op.f('ix_oauth_flows_expires_at'), table_name='oauth_flows')
    op.drop_table('oauth_flows')
    op.drop_table('provider_links')
