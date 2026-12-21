"""M01 account tests use only the isolated synthetic account and test database."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app import auth
from app.core import Problem
from app.models import AuthIdentity, LoginSession, PreAuth
from app.security import fingerprint, verify_password


AUTH = "/api/v1/auth"
WEB = f"{AUTH}/web-sessions"
NATIVE = f"{AUTH}/native-sessions"
SESSION = f"{AUTH}/session"
CSRF = f"{AUTH}/csrf"
ORIGIN = "https://localhost:8443"
CREDENTIALS = {"email": "morgan@example.com", "password": "correct synthetic password"}


def web_headers(token):
    return {"origin": ORIGIN, "x-csrf-token": token}


def assert_cookie_flags(response, name):
    cookie = next(
        entry.lower() for entry in response.headers.get_list("set-cookie")
        if entry.startswith(f"{name}=")
    )
    assert "domain=" not in cookie
    for flag in ("secure", "httponly", "samesite=lax", "path=/"):
        assert flag in cookie


def test_web_challenges_rotation_logout_and_replay(client, db, user):
    first = client.get(CSRF)
    assert first.status_code == 200
    assert_cookie_flags(first, auth.PRE)
    pre = client.cookies[auth.PRE]
    challenge = first.json()["csrfToken"]
    headers = web_headers(challenge)
    result = client.post(WEB, headers=headers, json=CREDENTIALS)
    assert result.status_code == 201
    assert_cookie_flags(result, auth.SESSION)
    assert auth.PRE not in client.cookies
    cookie = client.cookies[auth.SESSION]
    assert "accessToken" not in result.json()
    assert cookie not in result.text
    assert result.json()["userId"] == str(user.id)
    assert result.json()["expiresAt"].endswith("Z")
    assert client.get(SESSION).json() == result.json()
    second = client.get(CSRF).json()["csrfToken"]
    assert second != challenge
    assert db.scalar(select(PreAuth).where(PreAuth.token_digest == fingerprint(pre))) is None
    saved = db.scalar(select(LoginSession).where(LoginSession.token_digest == fingerprint(cookie)))
    assert saved.channel == "web" and saved.csrf_digest == fingerprint(second)
    assert client.delete(SESSION, headers=headers).status_code == 403
    assert client.delete(SESSION, headers={"origin": ORIGIN}).status_code == 403
    assert client.delete(SESSION, headers={"x-csrf-token": second}).status_code == 403
    assert client.get(SESSION, headers={"authorization": "Bearer mixed"}).status_code == 403
    logout = client.delete(SESSION, headers=web_headers(second))
    assert logout.status_code == 204 and not logout.content
    assert auth.SESSION not in client.cookies
    assert client.get(SESSION, headers={"cookie": f"{auth.SESSION}={cookie}"}).status_code == 401
    replay = {**headers, "cookie": f"{auth.PRE}={pre}"}
    assert client.post(WEB, headers=replay, json=CREDENTIALS).status_code == 403
    db.refresh(saved)
    assert saved.revoked_at is not None


def test_browser_rejects_tampering_and_cross_origin(client, user):
    assert client.get(CSRF, headers={"origin": "https://other.invalid"}).status_code == 403
    token = client.get(CSRF).json()["csrfToken"]
    for headers in [
        {"origin": ORIGIN},
        {"x-csrf-token": token},
        web_headers("wrong"),
        {**web_headers(token), "origin": ORIGIN + ".other.invalid"},
        {**web_headers(token), "cookie": f"{auth.PRE}=invalid"},
        {**web_headers(token), "authorization": "Bearer mixed"},
    ]:
        assert client.post(WEB, headers=headers, json=CREDENTIALS).status_code == 403
    assert client.post(NATIVE, json=CREDENTIALS).status_code == 403


@pytest.mark.migrator_only("expires a challenge directly")
def test_anonymous_challenge_replacement_and_expiry(client, db, user):
    old = client.get(CSRF).json()["csrfToken"]
    old_cookie = client.cookies[auth.PRE]
    fresh = client.get(CSRF).json()["csrfToken"]
    assert fresh != old
    stale = {**web_headers(old), "cookie": f"{auth.PRE}={old_cookie}"}
    assert client.post(WEB, headers=stale, json=CREDENTIALS).status_code == 403
    row = db.scalar(select(PreAuth).where(
        PreAuth.token_digest == fingerprint(client.cookies[auth.PRE])
    ))
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert client.post(WEB, headers=web_headers(fresh), json=CREDENTIALS).status_code == 403


def test_native_session_rejects_browser_credentials_and_revocation_replay(client, db, user):
    assert client.post(NATIVE, headers={"origin": ORIGIN}, json=CREDENTIALS).status_code == 403
    response = client.post(NATIVE, json={**CREDENTIALS, "email": "Morgan@EXAMPLE.com"})
    assert response.status_code == 201
    assert "set-cookie" not in response.headers
    body = response.json()
    assert body["tokenType"] == "Bearer"
    token = body["accessToken"]
    headers = {"authorization": f"Bearer {token}"}
    assert body["session"]["displayName"] == "Morgan"
    assert client.get(SESSION, headers=headers).json() == body["session"]
    assert client.get(SESSION, headers={"cookie": f"{auth.SESSION}={token}"}).status_code == 401
    assert client.get(SESSION, headers={**headers, "origin": ORIGIN}).status_code == 403
    record = db.scalar(select(LoginSession).where(LoginSession.token_digest == fingerprint(token)))
    assert record.channel == "native" and record.csrf_digest is None
    assert client.delete(SESSION, headers=headers).status_code == 204
    assert client.get(SESSION, headers=headers).status_code == 401


@pytest.mark.migrator_only("disables an account directly")
def test_denials_are_generic_and_untrusted_fields_rejected(client, db, user):
    wrong = {**CREDENTIALS, "password": "synthetic wrong password"}
    identity = db.scalar(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
    assert identity.password_hash.startswith("$argon2id$")
    assert verify_password(CREDENTIALS["password"], identity.password_hash)
    known = client.post(NATIVE, json=wrong)
    unknown = client.post(NATIVE, json={**wrong, "email": "unknown@example.com"})
    user.status = "disabled"
    db.commit()
    disabled = client.post(NATIVE, json=CREDENTIALS)
    for response in (known, unknown, disabled):
        assert response.status_code == 401
        assert response.json()["code"] == "invalid_credentials"
        assert wrong["password"] not in response.text
        assert wrong["email"] not in response.text
    invalid = client.post(NATIVE, json={**CREDENTIALS, "canCreateProject": True})
    assert invalid.status_code == 422
    assert CREDENTIALS["password"] not in invalid.text


def test_account_rate_limit_covers_unknown_addresses(client):
    wrong = {"email": "unknown@example.com", "password": "wrong"}
    for _ in range(5):
        assert client.post(NATIVE, json=wrong).status_code == 401
    blocked = client.post(NATIVE, json=wrong)
    assert blocked.status_code == 429 and "retry-after" in blocked.headers


def test_distinct_accounts_share_source_limit_and_expiring_window(monkeypatch):
    limiter = auth.LoginLimits()
    monkeypatch.setattr("app.security.monotonic", lambda: 1)
    for n in range(30):
        with pytest.raises(Problem) as refused:
            with limiter.verification("source", f"{n}@example.com"):
                raise Problem(401, "invalid_credentials")
        assert refused.value.status == 401
    with pytest.raises(Problem) as limited:
        with limiter.verification("source", "another@example.com"):
            pytest.fail("The request should be throttled")
    assert limited.value.status == 429
    monkeypatch.setattr("app.security.monotonic", lambda: 62)
    with limiter.verification("source", "another@example.com"):
        pass


@pytest.mark.migrator_only("disables an account directly")
def test_disabled_user_loses_existing_session(client, db, user):
    token = client.post(NATIVE, json=CREDENTIALS).json()["accessToken"]
    user.status = "disabled"
    db.commit()
    assert client.get(SESSION, headers={"authorization": f"Bearer {token}"}).status_code == 401


def test_missing_duration_policy_disables_login(client, monkeypatch):
    off = replace(auth.settings(), absolute_seconds=0, idle_seconds=0)
    monkeypatch.setattr(auth, "settings", lambda: off)
    assert client.post(NATIVE, json=CREDENTIALS).status_code == 503


@pytest.mark.parametrize("expiry", ["idle", "absolute"])
def test_expiry_rejects_session(client, user, monkeypatch, expiry):
    token = client.post(NATIVE, json=CREDENTIALS).json()["accessToken"]
    original = auth.settings()
    assert (original.idle_seconds, original.absolute_seconds) == (1800, 28800)
    if expiry == "absolute":
        # Isolate absolute expiry from the shorter inactivity guard.
        monkeypatch.setattr(auth, "settings", lambda: replace(original, idle_seconds=86400))
    future = datetime.now(UTC) + timedelta(seconds=getattr(original, f"{expiry}_seconds") + 1)

    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return future

    monkeypatch.setattr(auth, "datetime", Later)
    assert client.get(SESSION, headers={"authorization": f"Bearer {token}"}).status_code == 401
