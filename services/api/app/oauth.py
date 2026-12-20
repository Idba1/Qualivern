"""Provider sign-in for pre-provisioned users. No provider can create a user or grant."""

from base64 import urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import choice, compare_digest, token_urlsafe
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app import auth, providers
from app.core import Problem, audit, settings
from app.models import AuthIdentity, OAuthFlow, ProviderLink, User
from app.security import fingerprint, sign


router = APIRouter(prefix="/auth/oauth")
Provider = Literal["google", "github"]
PROVIDERS = ("google", "github")
COOKIE = "__Host-qv_oauth"
TTL = 300
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channel: Literal["web", "native"]
    intent: Literal["login", "link"]
    challenge: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{43}$")
    password: SecretStr | None = Field(default=None, min_length=1, max_length=1024)

    @model_validator(mode="after")
    def validate_intent(self):
        if (self.channel == "native") != bool(self.challenge):
            raise ValueError("Native sign-in requires an app challenge")
        if (self.intent == "link") != bool(self.password):
            raise ValueError("Only linking requires password confirmation")
        return self


class Complete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flowId: UUID
    verifier: str = Field(pattern=r"^[A-Za-z0-9_-]{43,128}$")
    code: str = Field(pattern=r"^[A-Z2-9]{12}$")


@router.get("/providers", operation_id="getOAuthProviders")
def availability():
    return {name: providers.configured(name) for name in PROVIDERS}


@router.get("/links", operation_id="getOAuthLinks")
def links(db: auth.Db, user: User = Depends(auth.current_user)):
    names = set(db.scalars(select(ProviderLink.provider).where(ProviderLink.user_id == user.id)))
    return {name: name in names for name in PROVIDERS}


def _proofs(flow):
    # Separate server PKCE and OIDC nonce from the native app's handoff verifier.
    return dict(verifier=sign("provider-pkce", str(flow.id)), nonce=sign("oidc", str(flow.id)))


def _launch(flow, response):
    state, binding = token_urlsafe(32), token_urlsafe(32)
    flow.state_digest = fingerprint(state)
    flow.browser_digest = fingerprint(binding)
    response.set_cookie(COOKIE, binding, max_age=TTL, **auth.COOKIE_OPTIONS)
    return providers.authorization_url(flow.provider, state=state, **_proofs(flow))


@router.post("/{provider}/start", operation_id="startOAuth")
def start(provider: Provider, body: Start, request: Request, response: Response, db: auth.Db):
    if body.channel == "native":
        auth._native(request)
    else:
        auth._web(request)
    if not providers.configured(provider):
        raise Problem(503, "provider_unavailable")
    auth.limits.challenge(auth._source(request))
    session_id = None
    if body.intent == "link":
        user = auth.current_user(request, db)
        if request.state.login_session.channel != body.channel:
            raise Problem(403, "mixed_credentials")
        identity = db.scalar(select(AuthIdentity).where(AuthIdentity.user_id == user.id))
        if not identity:
            raise Problem(403, "link_unavailable")
        credentials = auth.Credentials(email=identity.email_normalized, password=body.password)
        if auth._authenticate(db, request, credentials).id != user.id:
            raise Problem(401, "invalid_credentials")
        session_id = request.state.login_session.id
    elif body.channel == "web":
        auth.consume_challenge(request, db)
        response.delete_cookie(auth.PRE, **auth.COOKIE_OPTIONS)
    elif "authorization" in request.headers:
        raise Problem(403, "mixed_credentials")

    now = datetime.now(UTC)
    db.execute(delete(OAuthFlow).where(OAuthFlow.expires_at <= now))
    flow = OAuthFlow(id=uuid4(), provider=provider, channel=body.channel,
                     session_id=session_id, app_challenge=body.challenge,
                     expires_at=now + timedelta(seconds=TTL))
    db.add(flow)
    if body.channel == "native":
        # This public flow ID alone can neither establish a session nor link an account.
        url = f"{settings().origin}/api/v1/auth/oauth/{provider}/browser?flowId={flow.id}"
    else:
        url = _launch(flow, response)
    return {"authorizationUrl": url, "flowId": flow.id}


def _pending(db, provider, *conditions):
    flow = db.scalar(select(OAuthFlow).where(
        OAuthFlow.provider == provider, OAuthFlow.expires_at > datetime.now(UTC), *conditions,
    ).with_for_update())
    if not flow:
        raise Problem(400, "invalid_oauth_flow")
    return flow


@router.get("/{provider}/browser", operation_id="openNativeOAuth", status_code=303)
def browser(provider: Provider, flowId: UUID, db: auth.Db):
    flow = _pending(db, provider, OAuthFlow.id == flowId, OAuthFlow.channel == "native",
                    OAuthFlow.browser_digest.is_(None))
    response = RedirectResponse("/", status_code=303)
    response.headers["location"] = _launch(flow, response)
    return response


def _resolve(db, request, flow, session=None):
    """Atomically bind an external subject or look up a previous explicit binding."""
    if flow.session_id:
        if not session or session.id != flow.session_id:
            raise Problem(401, "invalid_session")
        uid = session.user_id
        user = db.get(User, uid, with_for_update=True, populate_existing=True)
        if not user or user.status != "active":
            raise Problem(401, "invalid_session")
        new_id = db.scalar(insert(ProviderLink).values(
            user_id=uid, provider=flow.provider, subject_digest=flow.subject_digest,
        ).on_conflict_do_nothing().returning(ProviderLink.id))
        if not new_id:
            raise Problem(409, "provider_conflict")
        audit(db, request, "provider.linked", actor_id=uid, subject_id=new_id)
        return {"linked": True}
    user = db.scalar(select(User).join(ProviderLink).where(
        ProviderLink.provider == flow.provider, ProviderLink.subject_digest == flow.subject_digest,
        User.status == "active",
    ).with_for_update(of=User))
    if not user:
        raise Problem(401, "not_linked")
    token, data = auth.issue_session(db, request, user, flow.channel)
    return {"accessToken": token, "tokenType": "Bearer", "session": data}


def _finish_browser(native, result, code=None):
    if native:
        content = (
            f"<p>Enter this one-time code in Qualivern within two minutes.</p><h2>{code}</h2>"
            "<p>Keep the code private. Only use it in the app where you started.</p>"
            if code else "<p>Authorization did not finish. Return to Qualivern to try again.</p>"
        )
        response = HTMLResponse(
            '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
            '<title>Qualivern · Sign in</title><main style="font:18px system-ui;max-width:26rem;'
            'margin:10vh auto;padding:1rem;color:#0f172a"><h1>Qualivern</h1>' + content + "</main></html>"
        )
    else:
        response = RedirectResponse(f"/#/?oauth={result}", status_code=303)
    response.delete_cookie(COOKIE, **auth.COOKIE_OPTIONS)
    return response


@router.get("/{provider}/callback", operation_id="finishOAuthBrowser")
def callback(provider: Provider, request: Request, db: auth.Db,
             state: str, code: str | None = None, error: str | None = None):
    if (not auth.TOKEN.fullmatch(state) or "authorization" in request.headers or
            any(len(request.query_params.getlist(k)) > 1 for k in ("state", "code", "error"))):
        raise Problem(400, "invalid_oauth_flow")
    flow = _pending(db, provider, OAuthFlow.state_digest == fingerprint(state))
    binding = request.cookies.get(COOKIE, "")
    if not auth.TOKEN.fullmatch(binding) or not compare_digest(flow.browser_digest, fingerprint(binding)):
        raise Problem(400, "invalid_oauth_flow")
    # Failed, cancelled and successful callbacks all spend the browser state.
    flow.state_digest = None
    native = flow.channel == "native"
    try:
        if error is not None or not code or len(code) > 4096:
            raise Problem(400, "denied" if error == "access_denied" else "provider_failed")
        subject = providers.exchange(provider, code=code, **_proofs(flow))
        flow.subject_digest = fingerprint(subject)
        if native:
            handoff = "".join(choice(ALPHABET) for _ in range(12))
            flow.handoff_digest = sign("native-handoff", handoff)
            flow.expires_at = datetime.now(UTC) + timedelta(minutes=2)
            return _finish_browser(True, "pending", handoff)
        session = None
        if flow.session_id:
            active = auth._active_session(db, request.cookies.get(auth.SESSION, ""), "web")
            session = active[0] if active else None
        elif auth.SESSION in request.cookies:
            raise Problem(403, "mixed_credentials")
        result = _resolve(db, request, flow, session)
    except Problem as exc:
        audit(db, request, "provider.callback", denial=exc.code)
        outcome = {"not_linked": "not_linked", "denied": "denied", "provider_conflict": "conflict"}
        response = _finish_browser(native, outcome.get(exc.code, "failed"))
    else:
        response = _finish_browser(False, "linked" if flow.session_id else "signed_in")
        if not flow.session_id:
            response.set_cookie(auth.SESSION, result["accessToken"], **auth.COOKIE_OPTIONS)
    db.delete(flow)
    return response


@router.post("/{provider}/complete", operation_id="completeNativeOAuth")
def complete(provider: Provider, body: Complete, request: Request, db: auth.Db):
    auth._native(request)
    auth.limits.challenge(auth._source(request))
    flow = _pending(db, provider, OAuthFlow.id == body.flowId, OAuthFlow.channel == "native",
                    OAuthFlow.handoff_digest.is_not(None))
    challenge = urlsafe_b64encode(sha256(body.verifier.encode()).digest()).rstrip(b"=").decode()
    if (not compare_digest(challenge, flow.app_challenge) or
            not compare_digest(sign("native-handoff", body.code), flow.handoff_digest)):
        raise Problem(400, "invalid_oauth_flow")
    session = None
    if flow.session_id:
        if "authorization" not in request.headers:
            raise Problem(401, "invalid_session")
        auth.current_user(request, db)
        session = request.state.login_session
    elif "authorization" in request.headers:
        raise Problem(403, "mixed_credentials")
    result = _resolve(db, request, flow, session)
    db.delete(flow)
    return result
