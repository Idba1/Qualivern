"""M01 persistence. Project-scoped role assignments retain their history."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Index, LargeBinary, Numeric, String, UniqueConstraint, func, text,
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
        # Decided states keep the submission record. Only a draft has none.
        CheckConstraint("state in ('draft','submitted','approved','returned','rejected') AND "
                        "(state = 'draft') = (submitted_at IS NULL) AND "
                        "(submitted_at IS NULL) = (submitted_by IS NULL)", name="requirement_versions_state"),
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
        UniqueConstraint("requirement_version_id", "id"),
        CheckConstraint("ordinal > 0 AND span_start >= 0 AND span_end > span_start"),
        CheckConstraint("mode in ('formal_candidate','informal') AND "
                        "(mode = 'formal_candidate') = (proposal IS NOT NULL)"),
        Index("clauses_lineage", "lineage_id", "requirement_version_id"),
    )


# FR-M02.06 and FR-M02.07. Decisions and baseline items are append-only. Only an eligible
# independent reviewer writes them, never an author or editor of the subject.

class RuleDecision(Base):
    __tablename__ = "rule_decisions"
    project_id: Mapped[UUID]
    requirement_version_id: Mapped[UUID]
    clause_id: Mapped[UUID]
    reviewer_id: Mapped[UUID]
    decision: Mapped[str]
    condition: Mapped[str | None]
    comparator: Mapped[str | None]
    threshold: Mapped[Decimal | None] = mapped_column(Numeric)
    unit: Mapped[str | None]
    consequence: Mapped[str | None]
    # Outcome when the condition does not hold. Present only on a two-way rule. Without it a
    # violated condition never implies the opposite outcome (QR-06).
    otherwise: Mapped[str | None]
    reason: Mapped[str | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_version_id"],
                             ["requirement_versions.project_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["requirement_version_id", "clause_id"],
                             ["requirement_clauses.requirement_version_id", "requirement_clauses.id"]),
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("clause_id"),
        CheckConstraint(
            "(decision = 'confirmed' AND btrim(condition) <> '' AND comparator in ('<','<=','>','>=','=') "
            "AND threshold IS NOT NULL AND btrim(unit) <> '' AND btrim(consequence) <> '') OR "
            "(decision = 'informal' AND condition IS NULL AND comparator IS NULL AND threshold IS NULL "
            "AND unit IS NULL AND consequence IS NULL)"),
        CheckConstraint("otherwise IS NULL OR (decision = 'confirmed' AND btrim(otherwise) <> '')",
                        name="rule_decisions_otherwise"),
    )


class ReviewDecision(Base):
    __tablename__ = "review_decisions"
    project_id: Mapped[UUID]
    requirement_id: Mapped[UUID]
    requirement_version_id: Mapped[UUID]
    reviewer_id: Mapped[UUID]
    outcome: Mapped[str]
    reason: Mapped[str]
    content_hash: Mapped[str]
    # The approved revision this approval replaced. M06 impact review starts from it.
    replaced_version_id: Mapped[UUID | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_id"], ["requirements.project_id", "requirements.id"]),
        ForeignKeyConstraint(["requirement_id", "requirement_version_id"],
                             ["requirement_versions.requirement_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["requirement_id", "replaced_version_id"],
                             ["requirement_versions.requirement_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("requirement_version_id"), UniqueConstraint("requirement_version_id", "id"),
        CheckConstraint("outcome in ('approved','returned','rejected') AND btrim(reason) <> ''"),
        CheckConstraint("outcome = 'approved' OR replaced_version_id IS NULL"),
    )


class Baseline(Base):
    __tablename__ = "baselines"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    sequence_no: Mapped[int]
    predecessor_id: Mapped[UUID | None] = mapped_column(ForeignKey("baselines.id"))
    approved_by: Mapped[UUID]
    set_hash: Mapped[str]
    superseded_at: Mapped[datetime | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "approved_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "sequence_no"),
        CheckConstraint("sequence_no > 0 AND (sequence_no = 1) = (predecessor_id IS NULL)"),
        Index("baselines_current", "project_id", unique=True, postgresql_where=text("superseded_at IS NULL")),
    )


class BaselineItem(Base):
    __tablename__ = "baseline_items"
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    requirement_id: Mapped[UUID]
    requirement_version_id: Mapped[UUID]
    approval_id: Mapped[UUID]
    __table_args__ = (
        ForeignKeyConstraint(["requirement_id", "requirement_version_id"],
                             ["requirement_versions.requirement_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["requirement_version_id", "approval_id"],
                             ["review_decisions.requirement_version_id", "review_decisions.id"]),
        UniqueConstraint("baseline_id", "requirement_id"),
        Index("baseline_items_version", "requirement_version_id", "baseline_id"),
    )


# M03 rule-based generation. Generations, case versions, steps, assertions and citations are
# append-only. Only the case head counter and archive time change.

class Generation(Base):
    __tablename__ = "generations"
    project_id: Mapped[UUID]
    requirement_id: Mapped[UUID]
    requirement_version_id: Mapped[UUID]
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    requested_by: Mapped[UUID]
    # Only "rules_only" until D3 approves a model route.
    route: Mapped[str]
    method: Mapped[str]
    categories: Mapped[list] = mapped_column(JSONB)
    steps: Mapped[dict] = mapped_column(JSONB)
    skipped: Mapped[list] = mapped_column(JSONB)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_id"], ["requirements.project_id", "requirements.id"]),
        ForeignKeyConstraint(["requirement_id", "requirement_version_id"],
                             ["requirement_versions.requirement_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["project_id", "requested_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"),
        CheckConstraint("route = 'rules_only'"),
        Index("generations_requirement", "requirement_id", "created_at"),
    )


class TestCase(Base):
    __tablename__ = "test_cases"
    __test__ = False
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    requirement_id: Mapped[UUID]
    code: Mapped[str]
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    archived_at: Mapped[datetime | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requirement_id"], ["requirements.project_id", "requirements.id"]),
        CheckConstraint("version > 0 AND code ~ '^TC-[1-9][0-9]*$'"),
        UniqueConstraint("project_id", "code"), UniqueConstraint("project_id", "id"),
        Index("test_cases_created", "project_id", "created_at", "id"),
    )


class CaseVersion(Base):
    __tablename__ = "case_versions"
    project_id: Mapped[UUID]
    case_id: Mapped[UUID]
    revision: Mapped[int]
    previous_id: Mapped[UUID | None]
    generation_id: Mapped[UUID]
    source_version_id: Mapped[UUID]
    editor_id: Mapped[UUID]
    origin: Mapped[str]
    category: Mapped[str]
    title: Mapped[str]
    priority: Mapped[str | None]
    preconditions: Mapped[str | None]
    content_hash: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "case_id"], ["test_cases.project_id", "test_cases.id"]),
        ForeignKeyConstraint(["project_id", "generation_id"], ["generations.project_id", "generations.id"]),
        ForeignKeyConstraint(["project_id", "source_version_id"],
                             ["requirement_versions.project_id", "requirement_versions.id"]),
        ForeignKeyConstraint(["project_id", "editor_id"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["case_id", "previous_id"], ["case_versions.case_id", "case_versions.id"]),
        UniqueConstraint("case_id", "revision"), UniqueConstraint("case_id", "id"),
        CheckConstraint("revision > 0 AND (revision = 1) = (previous_id IS NULL)"),
        CheckConstraint("origin in ('rule_example','criterion','edited','rebased') AND "
                        "(origin in ('edited','rebased')) = (revision > 1)", name="case_versions_origin"),
        CheckConstraint("category in ('functional','negative','boundary','edge')"),
        CheckConstraint("priority IS NULL OR priority in ('low','medium','high','critical')"),
        CheckConstraint("title = btrim(title) AND title <> ''"),
    )


class TestStep(Base):
    __tablename__ = "test_steps"
    __test__ = False
    case_version_id: Mapped[UUID] = mapped_column(ForeignKey("case_versions.id"))
    ordinal: Mapped[int]
    action: Mapped[str]
    # Named values, or an empty list when no data applies. Never null.
    test_data: Mapped[list] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("case_version_id", "ordinal"),
        CheckConstraint("ordinal > 0 AND btrim(action) <> '' AND jsonb_typeof(test_data) = 'array'"),
    )


class Assertion(Base):
    __tablename__ = "assertions"
    step_id: Mapped[UUID] = mapped_column(ForeignKey("test_steps.id"))
    ordinal: Mapped[int]
    input: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    predicate: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    expected: Mapped[str]
    assertion_hash: Mapped[str]
    __table_args__ = (
        UniqueConstraint("step_id", "ordinal"),
        CheckConstraint("ordinal > 0 AND btrim(expected) <> ''"),
    )


class AssertionSource(Base):
    __tablename__ = "assertion_sources"
    assertion_id: Mapped[UUID] = mapped_column(ForeignKey("assertions.id"))
    clause_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_clauses.id"))
    support_kind: Mapped[str]
    span_start: Mapped[int]
    span_end: Mapped[int]
    fragment_hash: Mapped[str]
    __table_args__ = (
        UniqueConstraint("assertion_id", "clause_id", "span_start", "span_end"),
        CheckConstraint("support_kind in ('rule','criterion','author') AND span_end > span_start AND span_start >= 0"),
        Index("assertion_sources_clause", "clause_id", "assertion_id"),
    )


# M04 deterministic validation (QR-06). Attempts and findings are append-only. A later attempt
# never rewrites an earlier one, and a finding never grants approval.

class Validation(Base):
    __tablename__ = "validations"
    project_id: Mapped[UUID]
    case_id: Mapped[UUID]
    case_version_id: Mapped[UUID]
    # 1, 2, 3 per case, assigned under the case row lock. Orders attempts without clock ties.
    attempt: Mapped[int]
    # The current baseline when the attempt ran. Its item for the requirement decides staleness.
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    requested_by: Mapped[UUID]
    method: Mapped[str]
    input_hash: Mapped[str]
    outcome: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "case_id"], ["test_cases.project_id", "test_cases.id"]),
        ForeignKeyConstraint(["case_id", "case_version_id"], ["case_versions.case_id", "case_versions.id"]),
        ForeignKeyConstraint(["project_id", "requested_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("case_id", "attempt"),
        CheckConstraint("attempt > 0 AND outcome in ('blocked','held','clear')"),
    )


class ValidationFinding(Base):
    __tablename__ = "validation_findings"
    validation_id: Mapped[UUID] = mapped_column(ForeignKey("validations.id"))
    ordinal: Mapped[int]
    step_ordinal: Mapped[int | None]
    assertion_id: Mapped[UUID | None] = mapped_column(ForeignKey("assertions.id"))
    clause_id: Mapped[UUID | None] = mapped_column(ForeignKey("requirement_clauses.id"))
    # Only "deterministic" until D3 approves a model route for advice.
    origin: Mapped[str]
    class_: Mapped[str] = mapped_column("class")
    reason_code: Mapped[str]
    evidence: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("validation_id", "ordinal"),
        CheckConstraint("ordinal > 0 AND origin = 'deterministic' AND "
                        "class in ('structural','unsupported','contradicted','held','supported')"),
        CheckConstraint("assertion_id IS NOT NULL OR class = 'structural'"),
        Index("validation_findings_assertion", "assertion_id", "validation_id"),
    )


# M05. The validation pins the case revision, rule inputs, findings and baseline.
# Review state is derived from these append-only records and current dependencies.
class CaseReview(Base):
    __tablename__ = "case_reviews"
    project_id: Mapped[UUID]
    validation_id: Mapped[UUID] = mapped_column(unique=True)
    submitted_by: Mapped[UUID]
    snapshot_hash: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "validation_id"], ["validations.project_id", "validations.id"]),
        ForeignKeyConstraint(["project_id", "submitted_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"),
        Index("case_reviews_queue", "project_id", "created_at", "id"),
    )


class CaseAssessment(Base):
    __tablename__ = "case_assessments"
    project_id: Mapped[UUID]
    review_id: Mapped[UUID]
    reviewer_id: Mapped[UUID]
    finding_id: Mapped[UUID] = mapped_column(ForeignKey("validation_findings.id"))
    interpretation: Mapped[str]
    evidence: Mapped[str]
    reason: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "review_id"], ["case_reviews.project_id", "case_reviews.id"]),
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("review_id", "finding_id"),
        CheckConstraint("btrim(interpretation) <> '' AND btrim(evidence) <> '' AND btrim(reason) <> ''"),
    )


class CaseDecision(Base):
    __tablename__ = "case_decisions"
    project_id: Mapped[UUID]
    review_id: Mapped[UUID] = mapped_column(unique=True)
    reviewer_id: Mapped[UUID]
    outcome: Mapped[str]
    reason: Mapped[str]
    snapshot_hash: Mapped[str]
    policy_version: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "review_id"], ["case_reviews.project_id", "case_reviews.id"]),
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("outcome in ('approved','returned','rejected') AND btrim(reason) <> ''"),
    )


# M06 impact comparison (FR-M06.03 to FR-M06.05, QR-06.02). Checks are written when a replacement
# baseline is activated and never change. Reconciliations append a human mapping and its result.
# Nothing here restores eligibility: a moved case needs fresh M04 and M05 decisions.

IMPACT_CLASSES = "('structural','unsupported','contradicted','held','supported')"


class ImpactCheck(Base):
    __tablename__ = "impact_checks"
    project_id: Mapped[UUID]
    old_baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    new_baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    requirement_id: Mapped[UUID] = mapped_column(ForeignKey("requirements.id"))
    old_version_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_versions.id"))
    new_version_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_versions.id"))
    case_id: Mapped[UUID]
    case_version_id: Mapped[UUID]
    assertion_id: Mapped[UUID] = mapped_column(ForeignKey("assertions.id"))
    step_ordinal: Mapped[int]
    method: Mapped[str]
    prior_class: Mapped[str]
    prior_reason: Mapped[str]
    current_class: Mapped[str | None]
    current_reason: Mapped[str | None]
    # equivalent, changed, indeterminate (a person must interpret) or unmapped (needs reconciliation).
    disposition: Mapped[str]
    evidence: Mapped[dict] = mapped_column(JSONB)
    evidence_hash: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "case_id"], ["test_cases.project_id", "test_cases.id"]),
        ForeignKeyConstraint(["case_id", "case_version_id"], ["case_versions.case_id", "case_versions.id"]),
        UniqueConstraint("new_baseline_id", "assertion_id"),
        UniqueConstraint("project_id", "id"),
        CheckConstraint("old_baseline_id <> new_baseline_id AND old_version_id <> new_version_id "
                        "AND step_ordinal > 0", name="impact_checks_distinct"),
        CheckConstraint(f"prior_class in {IMPACT_CLASSES} AND (current_class IS NULL OR current_class in {IMPACT_CLASSES})"
                        " AND disposition in ('equivalent','changed','indeterminate','unmapped')"
                        " AND (disposition = 'unmapped') = (current_class IS NULL)"
                        " AND (current_class IS NULL) = (current_reason IS NULL)", name="impact_checks_outcome"),
        Index("impact_checks_case", "case_id", "new_baseline_id"),
    )


class ImpactReconciliation(Base):
    __tablename__ = "impact_reconciliations"
    project_id: Mapped[UUID]
    impact_id: Mapped[UUID]
    # 1, 2, 3 per comparison, assigned under the comparison row lock. Orders without clock ties.
    ordinal: Mapped[int]
    reviewer_id: Mapped[UUID]
    # map: a final clause mapping with its recomputed outcome. clarify: the source needs clarifying.
    decision: Mapped[str]
    reason: Mapped[str]
    current_class: Mapped[str | None]
    current_reason: Mapped[str | None]
    disposition: Mapped[str | None]
    evidence: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "impact_id"], ["impact_checks.project_id", "impact_checks.id"]),
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("ordinal > 0 AND btrim(reason) <> '' AND decision in ('map','clarify') AND "
                        "(decision = 'map') = (disposition IS NOT NULL) AND "
                        "(disposition IS NULL OR disposition in ('equivalent','changed','indeterminate','removed')) AND "
                        f"(current_class IS NULL OR current_class in {IMPACT_CLASSES}) AND "
                        "(current_class IS NULL) = (current_reason IS NULL) AND "
                        "(disposition = 'removed' OR disposition IS NULL) = (current_class IS NULL)",
                        name="impact_reconciliations_outcome"),
        Index("impact_reconciliations_final", "impact_id", unique=True, postgresql_where=text("decision = 'map'")),
        UniqueConstraint("impact_id", "ordinal"),
    )


class ImpactLink(Base):
    """Old citation to new support. Activation writes unchanged or unmapped links; a mapping
    reconciliation adds replaced or removed links. One-sided links keep removals visible."""
    __tablename__ = "impact_links"
    impact_id: Mapped[UUID] = mapped_column(ForeignKey("impact_checks.id"))
    reconciliation_id: Mapped[UUID | None] = mapped_column(ForeignKey("impact_reconciliations.id"))
    old_clause_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_clauses.id"))
    new_clause_id: Mapped[UUID | None] = mapped_column(ForeignKey("requirement_clauses.id"))
    relation: Mapped[str]
    __table_args__ = (
        CheckConstraint("relation in ('unchanged','unmapped','replaced','removed') AND "
                        "(relation in ('unchanged','replaced')) = (new_clause_id IS NOT NULL) AND "
                        "(relation in ('replaced','removed')) = (reconciliation_id IS NOT NULL)",
                        name="impact_links_relation"),
        Index("impact_links_impact", "impact_id", "old_clause_id"),
    )



# M07 manual testing (FR-M07.01 to FR-M07.05). A run binds exact approved case revisions on one
# baseline to one tester. Step results are append-only with a per-step attempt; the latest counts.
# Evidence files wait for D4 storage controls, so no artifact rows exist yet.

class TestRun(Base):
    __tablename__ = "test_runs"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    code: Mapped[str]
    channel: Mapped[str] = mapped_column(default="manual")
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    requested_by: Mapped[UUID]
    assigned_to: Mapped[UUID]
    state: Mapped[str] = mapped_column(default="assigned")
    outcome: Mapped[str | None]
    summary: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    finished_at: Mapped[datetime | None]
    # M12. Set when the run executes a frozen regression scope.
    scope_id: Mapped[UUID | None]
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requested_by"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["project_id", "assigned_to"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["project_id", "scope_id"], ["regression_scopes.project_id", "regression_scopes.id"],
                             name="test_runs_scope"),
        UniqueConstraint("project_id", "id"), UniqueConstraint("project_id", "code"),
        CheckConstraint("channel = 'manual' AND version > 0 AND state in ('assigned','in_progress','completed') "
                        "AND (state = 'completed') = (finished_at IS NOT NULL) "
                        "AND (state = 'completed') = (outcome IS NOT NULL) "
                        "AND (state = 'completed') = (summary IS NOT NULL) "
                        "AND (outcome IS NULL OR outcome in ('passed','failed','incomplete'))",
                        name="test_runs_state"),
        Index("test_runs_created", "project_id", "created_at", "id"),
    )


class RunCase(Base):
    __tablename__ = "run_cases"
    project_id: Mapped[UUID]
    run_id: Mapped[UUID]
    case_id: Mapped[UUID]
    case_version_id: Mapped[UUID]
    ordinal: Mapped[int]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "run_id"], ["test_runs.project_id", "test_runs.id"]),
        ForeignKeyConstraint(["project_id", "case_id"], ["test_cases.project_id", "test_cases.id"]),
        ForeignKeyConstraint(["case_id", "case_version_id"], ["case_versions.case_id", "case_versions.id"]),
        UniqueConstraint("run_id", "ordinal"), UniqueConstraint("run_id", "case_id"),
        CheckConstraint("ordinal > 0", name="run_cases_ordinal"),
        Index("run_cases_version", "case_version_id"),
    )


class StepResult(Base):
    __tablename__ = "step_results"
    project_id: Mapped[UUID]
    run_id: Mapped[UUID]
    run_case_id: Mapped[UUID] = mapped_column(ForeignKey("run_cases.id"))
    step_id: Mapped[UUID] = mapped_column(ForeignKey("test_steps.id"))
    attempt: Mapped[int]
    status: Mapped[str]
    expected: Mapped[str]
    actual: Mapped[str | None]
    reason: Mapped[str | None]
    recorded_by: Mapped[UUID]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "run_id"], ["test_runs.project_id", "test_runs.id"]),
        ForeignKeyConstraint(["project_id", "recorded_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("run_case_id", "step_id", "attempt"),
        CheckConstraint("attempt > 0 AND status in ('passed','failed','blocked','skipped') "
                        "AND (status in ('passed','failed')) = (actual IS NOT NULL AND btrim(actual) <> '') "
                        "AND (status in ('blocked','skipped')) = (reason IS NOT NULL AND btrim(reason) <> '')",
                        name="step_results_status"),
        Index("step_results_run", "run_id", "run_case_id"),
    )


# M09 defect reports (FR-M09.01, FR-M09.02, FR-M09.04). A draft always cites one failed step result.
# Testers edit drafts and confirm or withdraw them. Confirmed and withdrawn defects never change again.

class Defect(Base):
    __tablename__ = "defects"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    code: Mapped[str]
    run_id: Mapped[UUID]
    step_result_id: Mapped[UUID] = mapped_column(ForeignKey("step_results.id"))
    author_id: Mapped[UUID]
    summary: Mapped[str]
    reproduction: Mapped[str]
    expected: Mapped[str]
    actual: Mapped[str]
    severity: Mapped[str | None]
    priority: Mapped[str | None]
    state: Mapped[str] = mapped_column(default="draft")
    confirmed_by: Mapped[UUID | None]
    confirmed_at: Mapped[datetime | None]
    withdrawn_by: Mapped[UUID | None]
    withdrawn_at: Mapped[datetime | None]
    version: Mapped[int] = mapped_column(BigInteger, default=1)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "run_id"], ["test_runs.project_id", "test_runs.id"]),
        ForeignKeyConstraint(["project_id", "author_id"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["project_id", "confirmed_by"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["project_id", "withdrawn_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"), UniqueConstraint("project_id", "code"),
        CheckConstraint("version > 0 AND state in ('draft','confirmed','withdrawn') "
                        "AND btrim(summary) <> '' AND btrim(reproduction) <> '' "
                        "AND btrim(expected) <> '' AND btrim(actual) <> '' "
                        "AND (severity IS NULL OR severity in ('critical','major','minor','trivial')) "
                        "AND (priority IS NULL OR priority in ('low','medium','high','critical')) "
                        "AND (state = 'confirmed') = (confirmed_by IS NOT NULL AND confirmed_at IS NOT NULL) "
                        "AND (state = 'withdrawn') = (withdrawn_by IS NOT NULL AND withdrawn_at IS NOT NULL) "
                        "AND (state <> 'confirmed' OR (severity IS NOT NULL AND priority IS NOT NULL))",
                        name="defects_state"),
        # One open report per failure. A withdrawn draft frees the failure for a new one.
        Index("defects_one_open", "step_result_id", unique=True, postgresql_where=text("state <> 'withdrawn'")),
        Index("defects_created", "project_id", "created_at", "id"),
    )


# M12 regression selection on the manual channel (FR-M12.01, FR-M12.02, FR-M12.04). An independent
# reviewer freezes the exact approved revisions to rerun on one baseline. Rows never change.

class RegressionScope(Base):
    __tablename__ = "regression_scopes"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    code: Mapped[str]
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    reviewer_id: Mapped[UUID]
    rationale: Mapped[str]
    scope_hash: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"), UniqueConstraint("project_id", "code"),
        CheckConstraint("btrim(rationale) <> ''", name="regression_scopes_rationale"),
        Index("regression_scopes_created", "project_id", "created_at", "id"),
    )


class RegressionItem(Base):
    __tablename__ = "regression_items"
    project_id: Mapped[UUID]
    scope_id: Mapped[UUID]
    case_id: Mapped[UUID]
    case_version_id: Mapped[UUID]
    # included cases run. Excluded impact candidates are kept with the reviewer's reason.
    decision: Mapped[str]
    # impact: directly affected by the baseline change. discretionary: added by the reviewer.
    basis: Mapped[str]
    rank: Mapped[int | None]
    reason: Mapped[str | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "scope_id"], ["regression_scopes.project_id", "regression_scopes.id"]),
        ForeignKeyConstraint(["project_id", "case_id"], ["test_cases.project_id", "test_cases.id"]),
        ForeignKeyConstraint(["case_id", "case_version_id"], ["case_versions.case_id", "case_versions.id"]),
        UniqueConstraint("scope_id", "case_id"),
        CheckConstraint("decision in ('included','excluded') AND basis in ('impact','discretionary') "
                        "AND (basis = 'impact') = (rank IS NOT NULL) AND (rank IS NULL OR rank > 0) "
                        "AND NOT (basis = 'discretionary' AND decision = 'excluded') "
                        "AND ((basis = 'discretionary' OR decision = 'excluded') "
                        "= (reason IS NOT NULL AND btrim(reason) <> ''))", name="regression_items_reason"),
    )


class ReportSnapshot(Base):
    """M16 protected preview. The content is frozen at creation and never distributed (D7)."""
    __tablename__ = "report_snapshots"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    code: Mapped[str]
    template: Mapped[str]
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    created_by: Mapped[UUID]
    content: Mapped[dict] = mapped_column(JSONB)
    content_hash: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "created_by"], ["memberships.project_id", "memberships.id"]),
        UniqueConstraint("project_id", "id"), UniqueConstraint("project_id", "code"),
        CheckConstraint("template in ('test_summary','defects','coverage','readiness')", name="report_snapshots_template"),
        Index("report_snapshots_created", "project_id", "created_at", "id"),
    )


class Execution(Base):
    __tablename__ = "executions"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    requested_by: Mapped[UUID]
    baseline_id: Mapped[UUID] = mapped_column(ForeignKey("baselines.id"))
    case_id: Mapped[UUID]
    case_version_id: Mapped[UUID]
    profile: Mapped[str]
    binding: Mapped[dict] = mapped_column(JSONB)
    state: Mapped[str] = mapped_column(default="queued")
    version: Mapped[int] = mapped_column(default=1)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "requested_by"], ["memberships.project_id", "memberships.id"]),
        ForeignKeyConstraint(["project_id", "case_id"], ["test_cases.project_id", "test_cases.id"]),
        ForeignKeyConstraint(["case_id", "case_version_id"], ["case_versions.case_id", "case_versions.id"]),
        UniqueConstraint("project_id", "id"),
        CheckConstraint("state in ('queued','running','cancelling','cancelled','completed','blocked','interrupted','incomplete')"),
        Index("execution_pool", "state", "created_at"),
    )


class Attempt(Base):
    __tablename__ = "execution_attempts"
    project_id: Mapped[UUID]
    job_id: Mapped[UUID]
    number: Mapped[int]
    lease: Mapped[datetime]
    finished: Mapped[datetime | None]
    outcome: Mapped[str | None]
    observation: Mapped[dict | None] = mapped_column(JSONB)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "job_id"], ["executions.project_id", "executions.id"]),
        UniqueConstraint("project_id", "id"), UniqueConstraint("job_id", "number"),
        CheckConstraint("number between 1 and 2 AND (outcome IS NULL) = (finished IS NULL)"),
        CheckConstraint("outcome in ('passed','failed','interrupted','incomplete','cancelled')"),
    )


class Artifact(Base):
    __tablename__ = "artifacts"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    attempt_id: Mapped[UUID | None]
    result_id: Mapped[UUID | None] = mapped_column(ForeignKey("step_results.id"))
    media: Mapped[str]
    digest: Mapped[str] = mapped_column(Digest())
    state: Mapped[str]
    expires: Mapped[datetime]
    encrypted: Mapped[bytes | None]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "attempt_id"], ["execution_attempts.project_id", "execution_attempts.id"]),
        CheckConstraint("num_nonnulls(attempt_id,result_id) = 1 AND state in ('redacted','expired','quarantined')"),
        CheckConstraint("octet_length(digest) = 32 AND octet_length(encrypted) <= 524316"),
        Index("artifacts_expiry", "expires", postgresql_where=text("state = 'redacted'")),
    )


class LabLease(Base):
    __tablename__ = "lab_leases"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    owner_id: Mapped[UUID]
    target: Mapped[str]
    build: Mapped[str]
    expires: Mapped[datetime]
    state: Mapped[str] = mapped_column(default="reserved")
    version: Mapped[int] = mapped_column(default=1)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "owner_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("state in ('reserved','queued','running','released','quarantined')"),
        Index("exclusive_lab", "target", unique=True, postgresql_where=text("state <> 'released'")),
    )


class Repair(Base):
    __tablename__ = "locator_repairs"
    project_id: Mapped[UUID]
    source_id: Mapped[UUID] = mapped_column(unique=True)
    attempt_id: Mapped[UUID]
    reviewer_id: Mapped[UUID]
    assertion: Mapped[str]
    decision: Mapped[str]
    reason: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "source_id"], ["executions.project_id", "executions.id"]),
        ForeignKeyConstraint(["project_id", "attempt_id"], ["execution_attempts.project_id", "execution_attempts.id"]),
        ForeignKeyConstraint(["project_id", "reviewer_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("decision in ('approve','reject') AND btrim(reason) <> ''"),
    )


class BuildReceipt(Base):
    __tablename__ = "build_receipts"
    project_id: Mapped[UUID]
    job_id: Mapped[UUID] = mapped_column(unique=True)
    event_key: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "job_id"], ["executions.project_id", "executions.id"]),
        UniqueConstraint("project_id", "event_key"),
    )


class Referral(Base):
    __tablename__ = "failure_referrals"
    project_id: Mapped[UUID]
    attempt_id: Mapped[UUID] = mapped_column(unique=True)
    run_id: Mapped[UUID | None] = mapped_column(unique=True)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "attempt_id"], ["execution_attempts.project_id", "execution_attempts.id"]),
        ForeignKeyConstraint(["project_id", "run_id"], ["test_runs.project_id", "test_runs.id"]),
    )


class RequestDraft(Base):
    __tablename__ = "request_drafts"
    project_id: Mapped[UUID]
    owner_id: Mapped[UUID] = mapped_column(unique=True)
    profile: Mapped[str]
    version: Mapped[int] = mapped_column(default=1)
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "owner_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("profile in ('api', 'api-empty', 'api-timeout')"),
        CheckConstraint("version > 0"),
    )
