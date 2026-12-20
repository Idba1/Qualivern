"""Offline OAuth protocol checks. Every HTTP response comes from a local transport."""

from secrets import token_urlsafe
from time import time
from urllib.parse import parse_qs, urlsplit

from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
import pytest

from app import providers
from app.core import Problem


# RFC 7636 Appendix B test vector.
VERIFIER = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
CHALLENGE = "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
NONCE = "synthetic-nonce"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    requests, replies = [], []

    def respond(request):
        requests.append(request)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    client = httpx.Client
    monkeypatch.setattr(providers.httpx, "Client", lambda **kwargs: client(
        transport=httpx.MockTransport(respond), **kwargs
    ))
    for name in ("GOOGLE", "GITHUB"):
        monkeypatch.setenv(f"QV_{name}_CLIENT_ID", "synthetic-client")
        monkeypatch.setenv(f"QV_{name}_CLIENT_SECRET", token_urlsafe(32))
    return requests, replies


@pytest.mark.parametrize("provider", ["google", "github"])
def test_start_is_code_only_and_binds_pkce(provider, monkeypatch, offline):
    import os

    state = token_urlsafe(32)
    url = providers.authorization_url(provider, state=state, nonce=NONCE, verifier=VERIFIER)
    assert url.startswith(providers.AUTHORIZE[provider] + "?")
    params = parse_qs(urlsplit(url).query)
    assert params["state"] == [state]
    assert params["client_id"] == ["synthetic-client"]
    assert params["redirect_uri"] == [f"https://localhost:8443/api/v1/auth/oauth/{provider}/callback"]
    assert params["code_challenge"] == [CHALLENGE]
    assert params["code_challenge_method"] == ["S256"]
    secret_key = f"QV_{provider.upper()}_CLIENT_SECRET"
    assert os.environ[secret_key] not in url and VERIFIER not in url and "client_secret" not in params
    if provider == "google":
        assert params["scope"] == ["openid profile"]
        assert params["nonce"] == [NONCE] and params["response_type"] == ["code"]
    else:
        assert "scope" not in params and params["allow_signup"] == ["false"]

    monkeypatch.delenv(secret_key)
    assert not providers.configured(provider)
    assert not providers.configured("other")
    with pytest.raises(Problem, match="provider_unavailable"):
        providers.authorization_url(provider, state=state, nonce=NONCE, verifier=VERIFIER)
    with pytest.raises(Problem, match="provider_unavailable"):
        exchange(provider)
    assert not offline[0]


def exchange(provider):
    return providers.exchange(provider, code="synthetic-code", nonce=NONCE, verifier=VERIFIER)


def check_exchange(request, provider):
    assert request.method == "POST" and str(request.url) == providers.TOKEN[provider]
    assert request.headers["accept"] == "application/json"
    form = parse_qs(request.content.decode())
    assert form["code"] == ["synthetic-code"] and form["code_verifier"] == [VERIFIER]
    assert form["client_id"] == ["synthetic-client"] and form["client_secret"]
    assert form["redirect_uri"] == [f"https://localhost:8443/api/v1/auth/oauth/{provider}/callback"]
    if provider == "google":
        assert form["grant_type"] == ["authorization_code"]


@pytest.fixture(scope="module")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def google_replies(signing_key, overrides, *, wrong_key=False):
    now = int(time())
    claims = dict(iss="https://accounts.google.com", aud="synthetic-client",
                  exp=now + 300, iat=now, sub="stable-subject", nonce=NONCE,
                  email="other@example.com", email_verified=True)
    claims.update(overrides)
    token = jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": "key-id"})
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048) if wrong_key else signing_key
    jwk = RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(use="sig", kid="key-id", alg="RS256")
    return [
        httpx.Response(200, json={"token_type": "Bearer", "id_token": token}),
        httpx.Response(200, json={"keys": [jwk]}),
    ]


def test_google_signed_identity_and_matching_nonce(offline, signing_key):
    requests, replies = offline
    replies.extend(google_replies(signing_key, {"azp": "synthetic-client"}))
    assert exchange("google") == "stable-subject"
    check_exchange(requests[0], "google")
    assert requests[1].method == "GET" and str(requests[1].url) == providers.GOOGLE_JWKS
    assert "authorization" not in requests[1].headers


@pytest.mark.parametrize("overrides", [
    {"iss": "https://other.invalid"}, {"aud": "unknown"}, {"azp": "other-client"},
    {"exp": 1}, {"iat": int(time()) + 600}, {"nonce": "different"}, {"nonce": None},
    {"sub": ""}, {"sub": True}, {"sub": " "}, {"aud": ["synthetic-client", "extra"]},
])
def test_google_rejects_wrong_identity_or_claims(overrides, offline, signing_key):
    offline[1].extend(google_replies(signing_key, overrides))
    with pytest.raises(Problem, match="provider_failed"):
        exchange("google")


def test_google_requires_a_valid_signature(offline, signing_key):
    offline[1].extend(google_replies(signing_key, {}, wrong_key=True))
    with pytest.raises(Problem, match="provider_failed"):
        exchange("google")


@pytest.mark.parametrize("subject", [572, True, -3, "572", None])
def test_github_verified_numeric_id_only(offline, subject):
    requests, replies = offline
    token = token_urlsafe(32)
    replies.extend([
        httpx.Response(200, json={"access_token": token, "token_type": "bearer"}),
        httpx.Response(200, json={"id": subject, "login": "mutable", "email": "other@example.com"}),
    ])
    if type(subject) is int and subject > 0:
        assert exchange("github") == "572"
    else:
        with pytest.raises(Problem, match="provider_failed"):
            exchange("github")
    check_exchange(requests[0], "github")
    assert requests[1].method == "GET" and str(requests[1].url) == providers.GITHUB_USER
    assert requests[1].headers["authorization"] == f"Bearer {token}"


@pytest.mark.parametrize("reply, status", [
    (httpx.ReadTimeout("sensitive"), 503),
    (httpx.Response(503), 503),
    (httpx.Response(429), 503),
    (httpx.Response(302, headers={"Location": "https://other.invalid"}), 401),
    (httpx.Response(400, text="sensitive"), 401),
    (httpx.Response(200, json={"error": "sensitive"}), 401),
    (httpx.Response(200, text="malformed"), 401),
    (httpx.Response(200, json={"token_type": "bearer"}), 401),
])
def test_provider_error_is_sanitized_without_following_redirects(offline, reply, status):
    requests, replies = offline
    replies.append(reply)
    with pytest.raises(Problem) as failure:
        exchange("github")
    assert failure.value.status == status
    assert "sensitive" not in str(failure.value)
    assert len(requests) == 1
