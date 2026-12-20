"""M01 persistence. Project-scoped role assignments retain their history."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, LargeBinary, String, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class Digest(TypeDecorator):
    """Store SHA-256 as 32 bytes and expose hex to the authentication code."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else bytes.fromhex(value)

    def process_result_value(self, value, dialect):
        return None if value is None else value.hex()


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(Base):
    __tablename__ = "users"
    display_name: Mapped[str]
    status: Mapped[str] = mapped_column(default="active")
    __table_args__ = (CheckConstraint("status in ('active','disabled')"),
                      CheckConstraint("btrim(display_name) <> ''"))


class AuthIdentity(Base):
    __tablename__ = "auth_identities"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    email_normalized: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    __table_args__ = (CheckConstraint("password_hash LIKE '$argon2id$%'"),)


class ProviderLink(Base):
    __tablename__ = "provider_links"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    provider: Mapped[str]
    subject_digest: Mapped[str] = mapped_column(Digest())
    __table_args__ = (
        CheckConstraint("provider IN ('google','github') AND octet_length(subject_digest)=32"),
        UniqueConstraint("provider", "subject_digest"), UniqueConstraint("user_id", "provider"),
    )


class OAuthFlow(Base):
    __tablename__ = "oauth_flows"
    provider: Mapped[str]
    channel: Mapped[str]
    # Null for sign-in. Linking is bound to the exact session which reauthenticated.
    session_id: Mapped[UUID | None] = mapped_column(ForeignKey("sessions.id"))
    app_challenge: Mapped[str | None]
    browser_digest: Mapped[str | None] = mapped_column(Digest())
    state_digest: Mapped[str | None] = mapped_column(Digest(), unique=True)
    subject_digest: Mapped[str | None] = mapped_column(Digest())
    handoff_digest: Mapped[str | None] = mapped_column(Digest())
    expires_at: Mapped[datetime] = mapped_column(index=True)
    __table_args__ = (
        CheckConstraint("provider IN ('google','github')"),
        CheckConstraint("channel IN ('web','native') AND (channel='native')=(app_challenge IS NOT NULL)"),
    )


class PreAuth(Base):
    __tablename__ = "pre_auth"
    token_digest: Mapped[str] = mapped_column(Digest(), unique=True)
    expires_at: Mapped[datetime] = mapped_column(index=True)
    __table_args__ = (CheckConstraint("octet_length(token_digest)=32"),)


class LoginSession(Base):
    __tablename__ = "sessions"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    token_digest: Mapped[str] = mapped_column(Digest(), unique=True)
    channel: Mapped[str]
    csrf_digest: Mapped[str | None] = mapped_column(Digest())
    last_seen: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    __table_args__ = (
        CheckConstraint("octet_length(token_digest)=32 AND expires_at > created_at"),
        CheckConstraint("channel in ('web','native') AND (channel='web')=(csrf_digest IS NOT NULL)"),
        Index("sessions_by_user", "user_id", "expires_at"),
    )


class AccountGrant(Base):
    __tablename__ = "account_grants"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    capability: Mapped[str]
    policy_version: Mapped[str]
    revoked_at: Mapped[datetime | None]
    __table_args__ = (
        CheckConstraint("capability='create_project'"),
        Index("one_live_grant", "user_id", "capability", unique=True,
              postgresql_where=text("revoked_at IS NULL")),
    )


class Appearance(Base):
    __tablename__ = "appearance_preferences"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    mode: Mapped[str] = mapped_column(default="system")
    accent: Mapped[str] = mapped_column(default="indigo")
    background: Mapped[str] = mapped_column(default="default")
    device_color: Mapped[bool] = mapped_column(default=False)
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    __table_args__ = (
        CheckConstraint("mode in ('system','light','dark')"),
        CheckConstraint("accent in ('indigo','blue','teal','forest','plum','rose','amber','slate')"),
        CheckConstraint("background in ('default','soft_tint','minimal')"),
        CheckConstraint("version > 0"),
    )


class Project(Base):
    __tablename__ = "projects"
    creator_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str]
    description: Mapped[str | None]
    governance_policy_id: Mapped[UUID]
    policy_version: Mapped[str]
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    status: Mapped[str] = mapped_column(default="active")
    __table_args__ = (
        CheckConstraint("version > 0 AND name=btrim(name) AND name <> ''"),
        CheckConstraint("status in ('active','archived')"),
        Index("projects_created", "created_at", "id"),
    )


class Membership(Base):
    __tablename__ = "memberships"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(default="active")
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    __table_args__ = (
        CheckConstraint("version > 0 AND status in ('active','revoked')"),
        UniqueConstraint("project_id", "user_id"), UniqueConstraint("project_id", "id"),
        Index("member_projects", "user_id", "status"),
        Index("members_created", "project_id", "created_at", "id"),
    )


class MembershipRole(Base):
    __tablename__ = "membership_roles"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    membership_id: Mapped[UUID]
    role: Mapped[str] = mapped_column(String)
    policy_version: Mapped[str]
    ended_at: Mapped[datetime | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "membership_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("role in ('member','administrator','author','analyst','independent_reviewer',"
                        "'tester','operator','integrator','release_reviewer')"),
        Index("one_live_role", "membership_id", "role", unique=True,
              postgresql_where=text("ended_at IS NULL")),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id"))
    service_ref: Mapped[str | None]
    action: Mapped[str]
    subject_kind: Mapped[str]
    subject_id: Mapped[UUID | None]
    revision_ref: Mapped[str | None]
    outcome: Mapped[str]
    reason_code: Mapped[str]
    correlation_id: Mapped[UUID] = mapped_column(index=True)
    policy_ref: Mapped[str | None]
    __table_args__ = (Index("project_audit", "project_id", "created_at"),
                      CheckConstraint("outcome in ('accepted','denied')"))


class Receipt(Base):
    __tablename__ = "operation_receipts"
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id"))
    operation_key: Mapped[UUID]
    route: Mapped[str]
    request_digest: Mapped[str] = mapped_column(Digest())
    resource_ref: Mapped[str]
    http_status: Mapped[int]
    result: Mapped[dict] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(default="complete")
    expires_at: Mapped[datetime] = mapped_column(index=True)
    __table_args__ = (
        UniqueConstraint("actor_id", "operation_key"),
        CheckConstraint("octet_length(request_digest)=32 AND state='complete'"),
    )
