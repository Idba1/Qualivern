"""Real PostgreSQL, cookies and session lifecycle. Provider boundaries are simulated."""

from base64 import urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import re
from secrets import token_urlsafe
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy import func, select

from app import auth, oauth, providers
from app.core import Problem
from app.models import AccountGrant, Membership, OAuthFlow, ProviderLink, User

BASE = "/api/v1/auth"
ROOT = BASE + "/oauth/"
PASSWORD = "correct synthetic password"
ORIGIN = "https://localhost:8443"


@pytest.fixture(params=["google", "github"])
def provider(request, monkeypatch):
    name = request.param
    # Route tests establish the browser and app binding independently of JWT/HTTP unit tests.
    monkeypatch.setenv(f"QV_{name.upper()}_CLIENT_ID", "unit-test-id")
    monkeypatch.setenv(f"QV_{name.upper()}_CLIENT_SECRET", "test-not-a-credential")
    monkeypatch.setattr(providers, "exchange", lambda *a, **kw: "stable-subject")
    return name


def csrf(client):
    token = client.get(BASE + "/csrf").json()["csrfToken"]
    return {"Origin": ORIGIN, "X-CSRF-Token": token}


def password_login(client, name="morgan", native=False):
    path = BASE + ("/native-sessions" if native else "/web-sessions")
    result = client.post(path, headers={} if native else csrf(client),
                         json={"email": name + "@example.com", "password": PASSWORD})
    assert result.status_code == 201
    return {"Authorization": "Bearer " + result.json()["accessToken"]} if native else {}


def start_web(client, name, link=False):
    payload = {"channel": "web", "intent": "login"}
    if link:
        payload.update(intent="link", password=PASSWORD)
    result = client.post(ROOT + name + "/start", headers=csrf(client), json=payload)
    assert result.status_code == 200, result.text
    assert "test-not-a-credential" not in result.text and PASSWORD not in result.text
    assert "httponly" in result.headers["set-cookie"].lower()
    return parse_qs(urlsplit(result.json()["authorizationUrl"]).query)["state"][0]


def callback(client, name, state, **params):
    return client.get(ROOT + name + "/callback", follow_redirects=False,
                      params={"state": state, **(params or {"code": "synthetic-code"})})


def test_web_link_then_login_no_enrollment_or_additional_grants(client, db, user, provider):
    accounts_before = set(db.scalars(select(User.id)))
    assert user.id in accounts_before
    assert client.get(ROOT + "providers").json()[provider]
    state = start_web(client, provider)
    assert callback(client, provider, state).headers["location"] == "/#/?oauth=not_linked"
    assert client.get(BASE + "/session").status_code == 401
    assert set(db.scalars(select(User.id))) == accounts_before
    password_login(client)
    assert not client.get(ROOT + "links").json()[provider]
    state = start_web(client, provider, link=True)
    assert callback(client, provider, state).headers["location"] == "/#/?oauth=linked"
    assert client.get(ROOT + "links").json()[provider]
    assert client.delete(BASE + "/session", headers=csrf(client)).status_code == 204
    state = start_web(client, provider)
    response = callback(client, provider, state)
    assert response.status_code == 303 and response.headers["location"] == "/#/?oauth=signed_in"
    assert client.cookies[auth.SESSION] not in response.headers["location"]
    assert "accessToken" not in response.text
    assert client.get(BASE + "/session").json()["userId"] == str(user.id)
    assert callback(client, provider, state).status_code == 400
    assert db.scalar(select(func.count()).select_from(Membership).where(Membership.user_id == user.id)) == 0
    assert db.scalar(select(func.count()).select_from(AccountGrant).where(AccountGrant.user_id == user.id)) == 1


def test_cannot_link_by_email_or_steal_existing_link(client, provider, user, db, make_user, monkeypatch):
    make_user("Jamie")
    password_login(client)
    state = start_web(client, provider, link=True)
    assert callback(client, provider, state).headers["location"].endswith("=linked")
    monkeypatch.setattr(providers, "exchange", lambda *a, **kw: "other-subject")
    assert callback(client, provider, start_web(client, provider, True)).headers["location"].endswith("=conflict")
    client.delete(BASE + "/session", headers=csrf(client))
    monkeypatch.setattr(providers, "exchange", lambda *a, **kw: "stable-subject")
    password_login(client, "jamie")
    state = start_web(client, provider, link=True)
    assert callback(client, provider, state).headers["location"].endswith("=conflict")
    assert db.scalars(select(ProviderLink.user_id)).all() == [user.id]
    assert not client.get(ROOT + "links").json()[provider]


def test_cannot_finish_link_after_logout_or_with_wrong_password(client, provider, db):
    password_login(client)
    path = ROOT + provider + "/start"
    body = {"intent": "link", "channel": "web", "password": "wrong value"}
    wrong = client.post(path, json=body, headers=csrf(client))
    assert wrong.status_code == 401 and body["password"] not in wrong.text
    assert client.post(path, json=body, headers={"Origin": ORIGIN}).status_code == 403
    state = start_web(client, provider, True)
    client.delete(BASE + "/session", headers=csrf(client))
    assert callback(client, provider, state).headers["location"].endswith("=failed")
    assert db.scalar(select(ProviderLink)) is None


def test_reject_substituted_state_browser_provider_and_expired_flow(client, provider, db):
    state = start_web(client, provider)
    assert callback(client, provider, token_urlsafe(32)).status_code == 400
    other = "github" if provider == "google" else "google"
    assert callback(client, other, state).status_code == 400
    client.cookies.clear()
    assert callback(client, provider, state).status_code == 400
    state = start_web(client, provider)
    for row in db.scalars(select(OAuthFlow)):
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert callback(client, provider, state).status_code == 400
    assert client.get(BASE + "/session").status_code == 401


def test_provider_error_is_not_reflected_and_spends_state(client, provider, monkeypatch):
    state = start_web(client, provider)
    r = callback(client, provider, state, error="access_denied", error_description="private")
    assert r.headers["location"] == "/#/?oauth=denied"
    assert callback(client, provider, state).status_code == 400

    def failed(*args, **kwargs):
        raise Problem(503, "provider_unavailable")

    monkeypatch.setattr(providers, "exchange", failed)
    state = start_web(client, provider)
    assert callback(client, provider, state).headers["location"] == "/#/?oauth=failed"
    assert callback(client, provider, state).status_code == 400


def native_flow(client, provider, headers):
    verifier = token_urlsafe(32)
    challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=")
    body = {"channel": "native", "intent": "login", "challenge": challenge}
    if headers:
        body.update(intent="link", password=PASSWORD)
    start = client.post(ROOT + provider + "/start", json=body, headers=headers)
    assert start.status_code == 200
    launch = start.json()
    assert verifier not in start.text and "accessToken" not in start.text
    browser = client.get(launch["authorizationUrl"], follow_redirects=False)
    assert browser.status_code == 303
    assert client.get(launch["authorizationUrl"], follow_redirects=False).status_code == 400
    state = parse_qs(urlsplit(browser.headers["location"]).query)["state"][0]
    page = callback(client, provider, state)
    assert page.status_code == 200 and "accessToken" not in page.text
    handoff = re.search(r"<h2>([A-Z2-9]{12})</h2>", page.text)[1]
    assert callback(client, provider, state).status_code == 400
    return {"flowId": launch["flowId"], "verifier": verifier, "code": handoff}


def test_native_proof_and_one_time_handoff(client, provider, user):
    path = ROOT + provider + "/complete"
    bearer = password_login(client, native=True)
    body = native_flow(client, provider, bearer)
    assert client.post(path, json={**body, "verifier": token_urlsafe(32)}, headers=bearer).status_code == 400
    assert client.post(path, json=body).status_code == 401
    assert client.post(path, json=body, headers=bearer).json() == {"linked": True}
    assert client.post(path, json=body, headers=bearer).status_code == 400
    client.delete(BASE + "/session", headers=bearer)
    body = native_flow(client, provider, {})
    assert client.post(path, json={**body, "code": "A" * 12}).status_code == 400
    result = client.post(path, json=body)
    assert result.status_code == 200 and result.json()["session"]["userId"] == str(user.id)
    assert "set-cookie" not in result.headers
    assert client.post(path, json=body).status_code == 400
    headers = {"Authorization": "Bearer " + result.json()["accessToken"]}
    assert client.delete(BASE + "/session", headers=headers).status_code == 204
    assert client.get(BASE + "/session", headers=headers).status_code == 401


def test_unconfigured_providers_fail_closed(client, monkeypatch):
    for name in oauth.PROVIDERS:
        monkeypatch.delenv(f"QV_{name.upper()}_CLIENT_SECRET", raising=False)
        r = client.post(ROOT + name + "/start", json={"channel": "web", "intent": "login"},
                        headers=csrf(client))
        assert r.status_code == 503 and r.json()["code"] == "provider_unavailable"
    assert client.get(ROOT + "providers").json() == {"google": False, "github": False}
