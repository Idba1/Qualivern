"""Backend-only OAuth code exchanges. The only result is a provider-scoped subject."""

from base64 import urlsafe_b64encode
from hashlib import sha256
import os
import re
from secrets import compare_digest
from urllib.parse import urlencode

import httpx
import jwt

from app.core import Problem, settings


AUTHORIZE = {
    "google": "https://accounts.google.com/o/oauth2/v2/auth",
    "github": "https://github.com/login/oauth/authorize",
}
TOKEN = {
    "google": "https://oauth2.googleapis.com/token",
    "github": "https://github.com/login/oauth/access_token",
}
GOOGLE_JWKS = "https://www.googleapis.com/oauth2/v3/certs"
GITHUB_USER = "https://api.github.com/user"


def configured(provider: str) -> bool:
    return provider in AUTHORIZE and all(
        os.getenv(f"QV_{provider.upper()}_CLIENT_{name}", "").strip()
        for name in ("ID", "SECRET")
    )


def _client_parameters(provider: str) -> dict[str, str]:
    if not configured(provider):
        raise Problem(503, "provider_unavailable")
    return {
        "client_id": os.environ[f"QV_{provider.upper()}_CLIENT_ID"].strip(),
        "redirect_uri": f"{settings().origin}/api/v1/auth/oauth/{provider}/callback",
    }


def authorization_url(provider: str, *, state: str, nonce: str, verifier: str) -> str:
    parameters = _client_parameters(provider)
    if not state or not re.fullmatch(r"[\w.~-]{43,128}", verifier, re.ASCII):
        raise Problem(401, "provider_failed")
    challenge = urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
    parameters.update(state=state, code_challenge=challenge, code_challenge_method="S256",
                      prompt="select_account")
    if provider == "google":
        if not nonce:
            raise Problem(401, "provider_failed")
        parameters.update(response_type="code", scope="openid profile", nonce=nonce)
    else:
        # The authenticated GitHub user ID needs no private scopes.
        parameters.update(allow_signup="false")
    return AUTHORIZE[provider] + "?" + urlencode(parameters)


def _json(response: httpx.Response) -> dict:
    if response.status_code == 429 or response.status_code >= 500:
        raise Problem(503, "provider_unavailable")
    if response.status_code != 200:
        raise Problem(401, "provider_failed")
    data = response.json()
    if not isinstance(data, dict) or "error" in data:
        raise Problem(401, "provider_failed")
    return data


def _google_subject(client: httpx.Client, token: str, audience: str, nonce: str) -> str:
    # Only use the header to select a key from Google's fixed JWKS endpoint.
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if header.get("alg") != "RS256" or not isinstance(kid, str) or not kid:
        raise Problem(401, "provider_failed")
    keys = _json(client.get(GOOGLE_JWKS))["keys"]
    (key,) = (
        item for item in keys
        if isinstance(item, dict) and item.get("kid") == kid and item.get("kty") == "RSA"
        and item.get("use", "sig") == "sig" and item.get("alg", "RS256") == "RS256"
    )
    claims = jwt.decode(
        token,
        key=jwt.PyJWK.from_dict(key, algorithm="RS256"),
        algorithms=["RS256"],
        audience=audience,
        issuer=("https://accounts.google.com", "accounts.google.com"),
        options={"require": ["iss", "aud", "exp", "iat", "nonce", "sub"], "strict_aud": True},
    )
    if (
        not nonce or not isinstance(claims["nonce"], str)
        or not compare_digest(claims["nonce"], nonce)
        or claims.get("azp", audience) != audience
        or type(claims["iat"]) is not int or type(claims["exp"]) is not int
        or claims["iat"] >= claims["exp"]
        or not re.fullmatch(r"[!-~]{1,255}", claims["sub"])
    ):
        raise Problem(401, "provider_failed")
    return claims["sub"]


def _github_subject(client: httpx.Client, token: str) -> str:
    if not isinstance(token, str) or not re.fullmatch(r"[!-~]+", token):
        raise Problem(401, "provider_failed")
    profile = _json(client.get(GITHUB_USER, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2026-03-10",
    }))
    user_id = profile.get("id")
    if type(user_id) is not int or user_id <= 0:
        raise Problem(401, "provider_failed")
    return str(user_id)


def exchange(provider: str, *, code: str, nonce: str, verifier: str) -> str:
    """The caller has already checked and consumed state for this callback."""
    form = _client_parameters(provider)
    form.update(client_secret=os.environ[f"QV_{provider.upper()}_CLIENT_SECRET"].strip(),
                code=code, code_verifier=verifier)
    if provider == "google":
        form["grant_type"] = "authorization_code"
    try:
        with httpx.Client(timeout=8.0, follow_redirects=False, trust_env=False) as client:
            tokens = _json(client.post(TOKEN[provider], data=form, headers={"Accept": "application/json"}))
            if str(tokens.get("token_type", "")).lower() != "bearer":
                raise Problem(401, "provider_failed")
            if provider == "google":
                return _google_subject(client, tokens["id_token"], form["client_id"], nonce)
            return _github_subject(client, tokens["access_token"])
    except httpx.HTTPError:
        raise Problem(503, "provider_unavailable") from None
    except (jwt.PyJWTError, ValueError, TypeError, KeyError, OverflowError):
        # Keep provider response bodies, identity claims and credentials out of errors.
        raise Problem(401, "provider_failed") from None
