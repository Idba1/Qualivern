"""m01_accounts_and_workspaces"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('pre_auth',
        sa.Column('token_digest', sa.LargeBinary(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('octet_length(token_digest)=32'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_digest')
    )
    op.create_index(op.f('ix_pre_auth_expires_at'), 'pre_auth', ['expires_at'], unique=False)
    op.create_table('users',
        sa.Column('display_name', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("btrim(display_name) <> ''"),
        sa.CheckConstraint("status in ('active','disabled')"),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_table('account_grants',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('capability', sa.String(), nullable=False),
        sa.Column('policy_version', sa.String(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("capability='create_project'"),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('one_live_grant', 'account_grants', ['user_id', 'capability'], unique=True, postgresql_where=sa.text('revoked_at IS NULL'))
    op.create_table('appearance_preferences',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('mode', sa.String(), nullable=False),
        sa.Column('accent', sa.String(), nullable=False),
        sa.Column('background', sa.String(), nullable=False),
        sa.Column('device_color', sa.Boolean(), nullable=False),
        sa.Column('version', sa.BigInteger(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("accent in ('indigo','blue','teal','forest','plum','rose','amber','slate')"),
        sa.CheckConstraint("background in ('default','soft_tint','minimal')"),
        sa.CheckConstraint("mode in ('system','light','dark')"),
        sa.CheckConstraint('version > 0'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id')
    )
    op.create_table('auth_identities',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('email_normalized', sa.String(), nullable=False),
        sa.Column('password_hash', sa.String(), nullable=False),
        sa.Column('changed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("password_hash LIKE '$argon2id$%'"),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email_normalized'),
        sa.UniqueConstraint('user_id')
    )
    op.create_table('projects',
        sa.Column('creator_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('governance_policy_id', sa.Uuid(), nullable=False),
        sa.Column('policy_version', sa.String(), nullable=False),
        sa.Column('version', sa.BigInteger(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status in ('active','archived')"),
        sa.CheckConstraint("version > 0 AND name=btrim(name) AND name <> ''"),
        sa.ForeignKeyConstraint(['creator_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('projects_created', 'projects', ['created_at', 'id'], unique=False)
    op.create_table('sessions',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('token_digest', sa.LargeBinary(), nullable=False),
        sa.Column('channel', sa.String(), nullable=False),
        sa.Column('csrf_digest', sa.LargeBinary(), nullable=True),
        sa.Column('last_seen', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("channel in ('web','native') AND (channel='web')=(csrf_digest IS NOT NULL)"),
        sa.CheckConstraint('octet_length(token_digest)=32 AND expires_at > created_at'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_digest')
    )
    op.create_index('sessions_by_user', 'sessions', ['user_id', 'expires_at'], unique=False)
    op.create_table('audit_events',
        sa.Column('actor_id', sa.Uuid(), nullable=True),
        sa.Column('project_id', sa.Uuid(), nullable=True),
        sa.Column('service_ref', sa.String(), nullable=True),
        sa.Column('action', sa.String(), nullable=False),
        sa.Column('subject_kind', sa.String(), nullable=False),
        sa.Column('subject_id', sa.Uuid(), nullable=True),
        sa.Column('revision_ref', sa.String(), nullable=True),
        sa.Column('outcome', sa.String(), nullable=False),
        sa.Column('reason_code', sa.String(), nullable=False),
        sa.Column('correlation_id', sa.Uuid(), nullable=False),
        sa.Column('policy_ref', sa.String(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("outcome in ('accepted','denied')"),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_audit_events_correlation_id'), 'audit_events', ['correlation_id'], unique=False)
    op.create_index('project_audit', 'audit_events', ['project_id', 'created_at'], unique=False)
    op.create_table('memberships',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('version', sa.BigInteger(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("version > 0 AND status in ('active','revoked')"),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('project_id', 'id'),
        sa.UniqueConstraint('project_id', 'user_id')
    )
    op.create_index('member_projects', 'memberships', ['user_id', 'status'], unique=False)
    op.create_index('members_created', 'memberships', ['project_id', 'created_at', 'id'], unique=False)
    op.create_table('operation_receipts',
        sa.Column('actor_id', sa.Uuid(), nullable=False),
        sa.Column('project_id', sa.Uuid(), nullable=True),
        sa.Column('operation_key', sa.Uuid(), nullable=False),
        sa.Column('route', sa.String(), nullable=False),
        sa.Column('request_digest', sa.LargeBinary(), nullable=False),
        sa.Column('resource_ref', sa.String(), nullable=False),
        sa.Column('http_status', sa.Integer(), nullable=False),
        sa.Column('result', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('state', sa.String(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("octet_length(request_digest)=32 AND state='complete'"),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('actor_id', 'operation_key')
    )
    op.create_index(op.f('ix_operation_receipts_expires_at'), 'operation_receipts', ['expires_at'], unique=False)
    op.create_table('membership_roles',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('membership_id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('policy_version', sa.String(), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("role in ('member','administrator','author','analyst','independent_reviewer','tester','operator','integrator','release_reviewer')"),
        sa.ForeignKeyConstraint(['project_id', 'membership_id'], ['memberships.project_id', 'memberships.id'], ),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('one_live_role', 'membership_roles', ['membership_id', 'role'], unique=True, postgresql_where=sa.text('ended_at IS NULL'))

    # Only the checked development and test migrators may install this revision.
    role = {
        "qualivern_dev": "qualivern_dev_runtime",
        "qualivern_test": "qualivern_test_runtime",
    }[op.get_bind().scalar(sa.text("SELECT current_database()"))]
    for privilege in (
        "SELECT, INSERT, DELETE ON pre_auth",
        "SELECT, UPDATE(id) ON users, account_grants",
        "SELECT, UPDATE(password_hash, changed_at) ON auth_identities",
        "SELECT, INSERT, UPDATE(revoked_at, last_seen) ON sessions",
        "SELECT, UPDATE(mode, accent, background, device_color, version) ON appearance_preferences",
        "SELECT, INSERT, UPDATE(name, description, version) ON projects",
        "SELECT, INSERT, UPDATE(status, version) ON memberships",
        "SELECT, INSERT, UPDATE(ended_at) ON membership_roles",
        "SELECT, INSERT ON operation_receipts",
        "INSERT, SELECT(id, created_at) ON audit_events",
    ):
        op.execute(f"GRANT {privilege} TO {role}")


def downgrade() -> None:
    # Refuse to silently discard user data, grants or even a single audit record.
    tables = (
        "membership_roles", "operation_receipts", "memberships", "audit_events",
        "sessions", "projects", "auth_identities", "appearance_preferences",
        "account_grants", "users", "pre_auth",
    )
    for table in tables:
        op.execute(f"LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE")
        if op.get_bind().scalar(sa.text(f"SELECT EXISTS(SELECT 1 FROM {table})")):
            raise RuntimeError("M01 contains data. Use a reviewed recovery plan.")
    for table in tables:
        op.drop_table(table)
