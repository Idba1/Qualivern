"""Shared M01 protocol errors, local policy and structured audit events."""

from dataclasses import dataclass
from functools import cache
from http import HTTPStatus
import os
from uuid import UUID

from sqlalchemy import select

from app.models import AccountGrant, AuditEvent


POLICY = "m01-local-v1"
INDEPENDENT = UUID("92f40fc9-ef27-466e-92b3-06a17c3ca3a7")


@dataclass(frozen=True)
class Settings:
    origin: str
    secret: bytes
    idle_seconds: int
    absolute_seconds: int
    policy_id: UUID | None
    manage_roles: bool


@cache
def settings() -> Settings:
    local = os.getenv("QV_LOCAL_POLICY") == POLICY
    key = os.getenv("QV_SIGNING_KEY", "").encode()
    if len(key) < 32:
        local, key = False, b""
    return Settings(
        origin="https://localhost:8443", secret=key,
        idle_seconds=1800 if local else 0, absolute_seconds=28800 if local else 0,
        policy_id=INDEPENDENT if local else None, manage_roles=local,
    )


class Problem(Exception):
    def __init__(self, status: int, code: str, title: str = "", *, errors=None, headers=None):
        super().__init__(code)
        self.status, self.code = status, code
        self.title = title or HTTPStatus(status).phrase
        self.errors, self.headers = errors, headers


def governance(db, user):
    policy = settings().policy_id
    if not policy:
        return []
    grant = db.scalar(select(AccountGrant.id).where(
        AccountGrant.user_id == user.id, AccountGrant.capability == "create_project",
        AccountGrant.policy_version == POLICY, AccountGrant.revoked_at.is_(None),
    ).with_for_update(read=True))
    return [policy] if grant else []


def audit(db, request, action, *, actor_id=None, project_id=None, subject_id=None,
          revision=None, denial=None):
    db.add(AuditEvent(
        action=action, actor_id=actor_id, project_id=project_id,
        subject_kind=action.split(".")[0], subject_id=subject_id,
        revision_ref=str(revision) if revision is not None else None,
        outcome="denied" if denial else "accepted", reason_code=denial or "ok",
        correlation_id=request.state.correlation_id, policy_ref=POLICY,
    ))
