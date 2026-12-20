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


# M02 requirement intelligence. Revisions, analyses and frozen clauses are append-only.

class Requirement(Base):
    __tablename__ = "requirements"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    code: Mapped[str]
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    # Increments on every new revision or state change. Guards concurrent edits.
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    archived_at: Mapped[datetime | None]
    __table_args__ = (
        CheckConstraint("version > 0 AND code ~ '^REQ-[1-9][0-9]*$'"),
        UniqueConstraint("project_id", "code"), UniqueConstraint("project_id", "id"),
        Index("requirements_created", "project_id", "created_at", "id"),
    )


class RequirementVersion(Base):
    __tablename__ = "requirement_versions"
    project_id: Mapped[UUID]
    requirement_id: Mapped[UUID]
    revision: Mapped[int]
    previous_id: Mapped[UUID | None]
    editor_id: Mapped[UUID]
    title: Mapped[str]
    kind: Mapped[str]
    priority: Mapped[str]
    body: Mapped[str]
    source_ref: Mapped[str | None]
    content_hash: Mapped[str]
    state: Mapped[str] = mapped_column(default="draft")
    submitted_at: Mapped[datetime | None]
    submitted_by: Mapped[UUID | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_id"], ["requirements.project_id", "requirements.id"]),
        ForeignKeyConstraint(["project_id", "editor_id"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["project_id", "submitted_by"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["requirement_id", "previous_id"],
                             ["requirement_versions.requirement_id", "requirement_versions.id"]),
        UniqueConstraint("requirement_id", "revision"), UniqueConstraint("requirement_id", "id"),
        UniqueConstraint("project_id", "id"),
        CheckConstraint("revision > 0 AND (revision = 1) = (previous_id IS NULL)"),
        CheckConstraint("title = btrim(title) AND title <> '' AND btrim(body) <> ''"),
        CheckConstraint("kind in ('story','feature','requirement')"),
        CheckConstraint("priority in ('low','medium','high','critical')"),
        CheckConstraint("state in ('draft','submitted') AND "
                        "(state = 'submitted') = (submitted_at IS NOT NULL AND submitted_by IS NOT NULL)"),
    )


class AcceptanceCriterion(Base):
    __tablename__ = "acceptance_criteria"
    requirement_version_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_versions.id"))
    ordinal: Mapped[int]
    wording: Mapped[str]
    __table_args__ = (
        UniqueConstraint("requirement_version_id", "ordinal"),
        CheckConstraint("ordinal > 0 AND btrim(wording) <> ''"),
    )


class RequirementAnalysis(Base):
    __tablename__ = "requirement_analyses"
    project_id: Mapped[UUID]
    requirement_version_id: Mapped[UUID]
    actor_id: Mapped[UUID]
    method: Mapped[str]
    content: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_version_id"],
                             ["requirement_versions.project_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["project_id", "actor_id"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"),
        Index("analyses_version", "requirement_version_id", "created_at"),
    )


class RequirementQuestion(Base):
    __tablename__ = "requirement_questions"
    project_id: Mapped[UUID]
    analysis_id: Mapped[UUID]
    ordinal: Mapped[int]
    clause_ordinal: Mapped[int]
    kind: Mapped[str]
    term: Mapped[str]
    prompt: Mapped[str]
    required: Mapped[bool]
    fingerprint: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "analysis_id"],
                             ["requirement_analyses.project_id", "requirement_analyses.id"]),
        UniqueConstraint("analysis_id", "ordinal"), UniqueConstraint("project_id", "id"),
        CheckConstraint("ordinal > 0 AND clause_ordinal >= 0"),
    )


class Clarification(Base):
    __tablename__ = "requirement_clarifications"
    project_id: Mapped[UUID]
    requirement_id: Mapped[UUID]
    question_id: Mapped[UUID]
    fingerprint: Mapped[str]
    action: Mapped[str]
    response: Mapped[str | None]
    source_ref: Mapped[str | None]
    actor_id: Mapped[UUID]
    # The successor revision that records an answer. Deferrals create no revision.
    successor_id: Mapped[UUID | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_id"], ["requirements.project_id", "requirements.id"]),
        ForeignKeyConstraint(["project_id", "question_id"],
                             ["requirement_questions.project_id", "requirement_questions.id"]),
        ForeignKeyConstraint(["project_id", "actor_id"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["requirement_id", "successor_id"],
                             ["requirement_versions.requirement_id", "requirement_versions.id"]),
        CheckConstraint("action in ('answer','defer') AND "
                        "(action = 'answer') = (successor_id IS NOT NULL AND btrim(response) <> '')"),
        Index("clarifications_requirement", "requirement_id", "fingerprint", "created_at"),
    )


class RequirementClause(Base):
    __tablename__ = "requirement_clauses"
    requirement_version_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_versions.id"))
    # Logical clause identity preserved across revisions with identical wording (M06 impact).
    lineage_id: Mapped[UUID]
    ordinal: Mapped[int]
    source: Mapped[str]
    span_start: Mapped[int]
    span_end: Mapped[int]
    text_hash: Mapped[str]
    mode: Mapped[str]
    proposal: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    __table_args__ = (
        UniqueConstraint("requirement_version_id", "ordinal"),
        UniqueConstraint("requirement_version_id", "lineage_id"),
        CheckConstraint("ordinal > 0 AND span_start >= 0 AND span_end > span_start"),
        CheckConstraint("mode in ('formal_candidate','informal') AND "
                        "(mode = 'formal_candidate') = (proposal IS NOT NULL)"),
        Index("clauses_lineage", "lineage_id", "requirement_version_id"),
    )
