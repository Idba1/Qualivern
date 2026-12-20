"""Provisioned-account login and channel-bound sessions for M01."""

import re
from datetime import UTC, datetime, timedelta
from secrets import compare_digest, token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core import Problem, audit, governance, settings
from app.database import get_db
from app.models import AuthIdentity, LoginSession, PreAuth, User
from app.security import (
    LoginLimits,
    fingerprint,
    hash_password,
    needs_rehash,
    normalize_email,
    sign,
    verify_password,
)


router = APIRouter(prefix="/auth")
Db = Annotated[Session, Depends(get_db, scope="function")]
limits = LoginLimits()
PRE = "__Host-qv_pre"
SESSION = "__Host-qv_session"
COOKIE_OPTIONS = dict(secure=True, httponly=True, samesite="lax", path="/")
PRE_SECONDS = 300
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    email: str = Field(max_length=320)
    password: SecretStr = Field(min_length=1, max_length=1024)

    _normalize = field_validator("email")(normalize_email)


def _source(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _header(request: Request, name: str) -> str | None:
    values = request.headers.getlist(name)
    if len(values) > 1:
        raise Problem(403, "mixed_credentials")
    return values[0] if values else None


def _web(request: Request) -> None:
    if "authorization" in request.headers:
        raise Problem(403, "mixed_credentials")
    origin = _header(request, "origin")
    if (request.method != "GET" or origin is not None) and origin != settings().origin:
        raise Problem(403, "origin_denied")
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        raise Problem(403, "origin_denied")
    for name in (PRE, SESSION):
        if sum(
            part.strip().partition("=")[0] == name
            for line in request.headers.getlist("cookie")
            for part in line.split(";")
        ) > 1:
            raise Problem(403, "mixed_credentials")


def _native(request: Request) -> None:
    if any(name in request.headers for name in ("cookie", "origin", "x-csrf-token")):
        raise Problem(403, "mixed_credentials")


def _check_csrf(request: Request, expected: str) -> None:
    value = _header(request, "x-csrf-token") or ""
    if not value.isascii() or not compare_digest(value, expected):
        raise Problem(403, "csrf_failed")


def _active_session(db: Session, token: str, channel: str) -> tuple[LoginSession, User] | None:
    if not TOKEN.fullmatch(token):
        return None
    row = db.execute(
        select(LoginSession, User)
        .join(User, LoginSession.user_id == User.id)
        .where(
            LoginSession.token_digest == fingerprint(token),
            LoginSession.channel == channel,
            LoginSession.revoked_at.is_(None),
            User.status == "active",
        )
        .with_for_update(of=LoginSession)
    ).one_or_none()
    if row is None:
        return None
    session, user = row
    now = datetime.now(UTC)
    config = settings()
    if config.idle_seconds <= 0 or config.absolute_seconds <= 0:
        return None
    if now >= session.expires_at or now >= session.last_seen + timedelta(seconds=config.idle_seconds):
        return None
    if channel == "web" and not compare_digest(
        session.csrf_digest or "", fingerprint(sign("session", token))
    ):
        return None
    session.last_seen = now
    return session, user


def current_user(request: Request, db: Db) -> User:
    authorization = _header(request, "authorization")
    if authorization is None:
        _web(request)
        channel, token = "web", request.cookies.get(SESSION, "")
    else:
        _native(request)
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer":
            raise Problem(401, "invalid_session")
        channel = "native"
    active = _active_session(db, token, channel)
    if active is None:
        raise Problem(401, "invalid_session")
    session, user = active
    request.state.actor_id = user.id
    if channel == "web" and request.method != "GET":
        _check_csrf(request, sign("session", token))
    request.state.login_session = session
    return user


@router.get("/csrf", operation_id="getCsrf")
def csrf(request: Request, response: Response, db: Db):
    _web(request)
    token = request.cookies.get(SESSION)
    if token:
        if _active_session(db, token, "web"):
            return {"csrfToken": sign("session", token)}
        response.delete_cookie(SESSION, **COOKIE_OPTIONS)

    limits.challenge(_source(request))
    now = datetime.now(UTC)
    previous = request.cookies.get(PRE, "")
    db.execute(
        delete(PreAuth).where(
            or_(PreAuth.expires_at <= now, PreAuth.token_digest == fingerprint(previous))
        )
    )
    nonce = token_urlsafe(32)
    signed = f"{nonce}.{sign('pre', nonce)}"
    db.add(PreAuth(token_digest=fingerprint(signed), expires_at=now + timedelta(seconds=PRE_SECONDS)))
    response.set_cookie(PRE, signed, max_age=PRE_SECONDS, **COOKIE_OPTIONS)
    return {"csrfToken": sign("login", nonce)}


def _session_data(db: Session, user: User, session: LoginSession) -> dict:
    policies = governance(db, user)
    return {
        "userId": user.id,
        "displayName": user.display_name,
        "expiresAt": session.expires_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "canCreateProject": bool(policies),
        "governancePolicyIds": policies,
    }


def _authenticate(db: Session, request: Request, credentials: Credentials) -> User:
    invalid = Problem(401, "invalid_credentials")
    with limits.verification(_source(request), credentials.email):
        snapshot = db.execute(
            select(AuthIdentity.id, AuthIdentity.user_id, AuthIdentity.password_hash)
            .where(AuthIdentity.email_normalized == credentials.email)
        ).one_or_none()
        password = credentials.password.get_secret_value()
        valid = verify_password(password, snapshot.password_hash if snapshot else None)
        if not valid or not snapshot:
            raise invalid
        updated = hash_password(password) if needs_rehash(snapshot.password_hash) else None
        # Verify expensive hashes before taking locks. Reject concurrent credential changes.
        user = db.get(User, snapshot.user_id, with_for_update=True)
        identity = db.get(AuthIdentity, snapshot.id, with_for_update=True)
        if (
            not user
            or user.status != "active"
            or not identity
            or identity.user_id != user.id
            or identity.email_normalized != credentials.email
            or identity.password_hash != snapshot.password_hash
        ):
            raise invalid
        if updated:
            identity.password_hash = updated
            identity.changed_at = datetime.now(UTC)
        return user


def _sign_in(db: Session, request: Request, credentials: Credentials, channel: str):
    user = _authenticate(db, request, credentials)
    return issue_session(db, request, user, channel)


def issue_session(db: Session, request: Request, user: User, channel: str):
    config = settings()
    if config.idle_seconds <= 0 or config.absolute_seconds <= 0:
        raise Problem(503, "auth_unavailable")
    token = token_urlsafe(32)
    now = datetime.now(UTC)
    session = LoginSession(
        user_id=user.id,
        channel=channel,
        token_digest=fingerprint(token),
        csrf_digest=fingerprint(sign("session", token)) if channel == "web" else None,
        last_seen=now,
        expires_at=now + timedelta(seconds=config.absolute_seconds),
    )
    db.add(session)
    db.flush()
    audit(db, request, "session.created", actor_id=user.id, subject_id=session.id)
    return token, _session_data(db, user, session)


def consume_challenge(request: Request, db: Db):
    _web(request)
    if SESSION in request.cookies:
        raise Problem(403, "mixed_credentials")
    signed = request.cookies.get(PRE, "")
    nonce, _, signature = signed.partition(".")
    if (
        not TOKEN.fullmatch(nonce)
        or not signature.isascii()
        or not compare_digest(signature, sign("pre", nonce))
    ):
        raise Problem(403, "csrf_failed")
    _check_csrf(request, sign("login", nonce))
    consumed = db.scalar(
        delete(PreAuth)
        .where(PreAuth.token_digest == fingerprint(signed), PreAuth.expires_at > datetime.now(UTC))
        .returning(PreAuth.id)
    )
    if consumed is None:
        raise Problem(403, "csrf_failed")


@router.post("/web-sessions", status_code=201, operation_id="signInWeb")
def web_login(credentials: Credentials, request: Request, response: Response, db: Db):
    consume_challenge(request, db)
    token, data = _sign_in(db, request, credentials, "web")
    response.delete_cookie(PRE, **COOKIE_OPTIONS)
    response.set_cookie(SESSION, token, **COOKIE_OPTIONS)
    return data


@router.post("/native-sessions", status_code=201, operation_id="signInNative")
def native_login(credentials: Credentials, request: Request, db: Db):
    _native(request)
    if "authorization" in request.headers:
        raise Problem(403, "mixed_credentials")
    token, data = _sign_in(db, request, credentials, "native")
    return {"accessToken": token, "tokenType": "Bearer", "session": data}


@router.get("/session", operation_id="getSession")
def get_session(request: Request, db: Db, user: User = Depends(current_user)):
    return _session_data(db, user, request.state.login_session)


@router.delete("/session", status_code=204, operation_id="signOut")
def sign_out(request: Request, db: Db, user: User = Depends(current_user)):
    session = request.state.login_session
    session.revoked_at = datetime.now(UTC)
    audit(db, request, "session.revoked", actor_id=user.id, subject_id=session.id)
    response = Response(status_code=204)
    if session.channel == "web":
        response.delete_cookie(SESSION, **COOKIE_OPTIONS)
    return response
