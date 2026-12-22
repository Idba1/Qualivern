"""M01 workspace tests use synthetic accounts inside rollback-only transactions."""

import pytest
from uuid import uuid4

from sqlalchemy import func, select

from app.core import INDEPENDENT, POLICY
from app.models import AuditEvent, Membership, MembershipRole, Project, Receipt


API = "/api/v1"
PROJECTS = f"{API}/projects"
POLICY_ID = str(INDEPENDENT)


def bearer(client, name):
    response = client.post(f"{API}/auth/native-sessions",
                           json={"email": f"{name.casefold()}@example.com",
                                 "password": "correct synthetic password"})
    assert response.status_code == 201
    return {"authorization": "Bearer " + response.json()["accessToken"]}


def write(headers, tag=None, key=None):
    extra = {"idempotency-key": key or str(uuid4())}
    if tag:
        extra["if-match"] = tag
    return {**headers, **extra}


def create(client, headers, name="Checkout", key=None):
    response = client.post(PROJECTS, headers=write(headers, key=key),
                           json={"name": name, "governancePolicyId": POLICY_ID})
    assert response.status_code == 201, response.text
    return response


def join(db, project_id, user):
    membership = Membership(project_id=project_id, user_id=user.id)
    db.add(membership)
    db.flush()
    db.add(MembershipRole(project_id=project_id, membership_id=membership.id, role="member",
                          policy_version=POLICY))
    db.commit()
    return str(membership.id)


@pytest.mark.migrator_only("reads audit event details")
def test_create_is_idempotent_and_grants_no_approval_role(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    key = str(uuid4())
    first = create(client, owner, "  Checkout  ", key=key)
    body = first.json()
    assert body["name"] == "Checkout" and body["description"] is None
    assert body["roles"] == ["member", "administrator"]
    assert first.headers["location"] == f"{PROJECTS}/{body['id']}"

    retry = create(client, owner, "  Checkout  ", key=key)
    assert retry.json() == body and retry.headers["etag"] == first.headers["etag"]
    assert db.scalar(select(func.count()).select_from(Project).where(Project.creator_id == user.id)) == 1
    assert db.scalar(select(func.count()).select_from(AuditEvent)
                     .where(AuditEvent.actor_id == user.id, AuditEvent.action == "project.created")) == 1
    reused = client.post(PROJECTS, headers=write(owner, key=key),
                         json={"name": "Other", "governancePolicyId": POLICY_ID})
    assert reused.status_code == 409 and reused.json()["code"] == "key_reused"

    opened = client.get(f"{PROJECTS}/{body['id']}", headers=owner)
    assert opened.json() == body and opened.headers["etag"] == first.headers["etag"]
    dashboard = client.get(f"{PROJECTS}/{body['id']}/dashboard", headers=owner).json()
    assert dashboard == {"projectId": body["id"], "evaluationState": "unevaluated",
                         "requirementCount": 0, "caseCount": 0, "qrs": None, "overrideAllowed": False}

    for payload in ({"name": "   ", "governancePolicyId": POLICY_ID},
                    {"name": "Valid", "governancePolicyId": str(uuid4())},
                    {"name": "Valid", "governancePolicyId": POLICY_ID, "roles": ["administrator"]}):
        assert client.post(PROJECTS, headers=write(owner), json=payload).status_code == 422

    riley = make_user("Riley")
    denied = client.post(PROJECTS, headers=write(bearer(client, "Riley")),
                         json={"name": "Mine", "governancePolicyId": POLICY_ID})
    assert denied.status_code == 403
    assert not db.scalar(select(Project.id).where(Project.creator_id == riley.id))
    assert db.scalar(select(func.count()).select_from(Project).where(Project.creator_id == user.id)) == 1


def test_projects_are_hidden_without_active_membership(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    project = create(client, owner).json()["id"]
    make_user("Riley")
    outsider = bearer(client, "Riley")
    assert client.get(PROJECTS, headers=outsider).json() == {"items": [], "nextCursor": None}
    for suffix in ("", "/dashboard", "/settings", "/memberships"):
        assert client.get(f"{PROJECTS}/{project}{suffix}", headers=outsider).status_code == 404
    assert client.get(f"{PROJECTS}/{uuid4()}", headers=owner).status_code == 404
    assert client.get(f"{PROJECTS}/not-a-uuid", headers=owner).status_code == 422


def test_listing_filters_searches_and_binds_cursors(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    for name in ("Alpha", "Beta", "Gamma"):
        create(client, owner, name)
    # One test transaction gives every row the same created_at, so the ID tiebreak orders them.
    first = client.get(PROJECTS, headers=owner, params={"limit": 2}).json()
    second = client.get(PROJECTS, headers=owner, params={"limit": 2, "cursor": first["nextCursor"]}).json()
    pages = [item["name"] for item in first["items"] + second["items"]]
    assert len(first["items"]) == 2 and second["nextCursor"] is None
    assert sorted(pages) == ["Alpha", "Beta", "Gamma"]
    reverse = client.get(PROJECTS, headers=owner, params={"sort": "-created_at"}).json()["items"]
    assert [item["name"] for item in reverse] == pages[::-1]
    newest = client.get(PROJECTS, headers=owner, params={"sort": "-created_at", "q": "a%"}).json()
    assert newest["items"] == []
    assert [i["name"] for i in client.get(PROJECTS, headers=owner, params={"q": "MM"}).json()["items"]] == ["Gamma"]

    make_user("Riley")
    stolen = client.get(PROJECTS, headers=bearer(client, "Riley"),
                        params={"limit": 2, "cursor": first["nextCursor"]})
    assert stolen.status_code == 400
    changed = client.get(PROJECTS, headers=owner, params={"limit": 3, "cursor": first["nextCursor"]})
    assert changed.status_code == 400
    assert client.get(PROJECTS, headers=owner, params={"limit": 101}).status_code == 422
    assert client.get(PROJECTS, headers=owner, params={"unknown": "x"}).status_code == 422


def test_settings_require_administrator_and_current_version(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    project = create(client, owner).json()["id"]
    path = f"{PROJECTS}/{project}/settings"
    current = client.get(path, headers=owner)
    tag = current.headers["etag"]
    change = {"name": "Checkout v2", "description": "Payments"}

    assert client.put(path, headers=write(owner), json=change).status_code == 428
    assert client.put(path, headers=write(owner, '"stale"'), json=change).status_code == 412
    saved = client.put(path, headers=write(owner, tag), json=change)
    assert saved.status_code == 200 and saved.json() == change
    assert saved.headers["etag"] == client.get(path, headers=owner).headers["etag"] != tag
    assert client.put(path, headers=write(owner, tag), json=change).status_code == 412
    assert client.put(path, headers=write(owner, saved.headers["etag"]),
                      json={**change, "governancePolicyId": POLICY_ID}).status_code == 422

    join(db, project, make_user("Riley"))
    member = bearer(client, "Riley")
    assert client.get(path, headers=member).json() == change
    denied = client.put(path, headers=write(member, saved.headers["etag"]), json={**change, "name": "Mine"})
    assert denied.status_code == 403
    assert client.get(path, headers=owner).json() == change


def test_memberships_allow_only_configured_changes(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    project = create(client, owner).json()["id"]
    member_id = join(db, project, make_user("Riley"))
    member = bearer(client, "Riley")
    base = f"{PROJECTS}/{project}/memberships"
    assert client.get(base, headers=member).status_code == 403

    listed = client.get(base, headers=owner).json()["items"]
    assert {(item["displayName"], tuple(item["roles"])) for item in listed} == {
        ("Morgan", ("member", "administrator")), ("Riley", ("member",))}
    own_id = next(item["id"] for item in listed if item["displayName"] == "Morgan")
    own = client.get(f"{base}/{own_id}", headers=owner)
    escalate = client.put(f"{base}/{own_id}", headers=write(owner, own.headers["etag"]),
                          json={"roles": ["member", "administrator", "author"], "state": "active"})
    assert escalate.status_code == 403 and escalate.json()["code"] == "self_escalation"

    path = f"{base}/{member_id}"
    tag = client.get(path, headers=owner).headers["etag"]
    # D2: authors cannot approve, so author and independent reviewer never combine.
    for roles in (["member", "administrator"], ["member", "author", "independent_reviewer"]):
        assert client.put(path, headers=write(owner, tag),
                          json={"roles": roles, "state": "active"}).status_code == 403
    for invalid in ({"roles": ["author"], "state": "active"}, {"roles": ["member"], "state": "revoked"},
                    {"roles": ["member", "member"], "state": "active"}):
        assert client.put(path, headers=write(owner, tag), json=invalid).status_code == 422

    reviewer = client.put(path, headers=write(owner, tag),
                          json={"roles": ["member", "independent_reviewer"], "state": "active"})
    assert reviewer.status_code == 200 and reviewer.json()["roles"] == ["member", "independent_reviewer"]
    tag = reviewer.headers["etag"]
    author = client.put(path, headers=write(owner, tag), json={"roles": ["member", "author"], "state": "active"})
    assert author.status_code == 200 and author.json()["roles"] == ["member", "author"]
    assert client.get(f"{PROJECTS}/{project}", headers=member).json()["roles"] == ["member", "author"]
    assert client.put(path, headers=write(owner, tag),
                      json={"roles": ["member"], "state": "active"}).status_code == 412

    revoke_key = str(uuid4())
    revoked = client.put(path, headers=write(owner, author.headers["etag"], revoke_key),
                         json={"roles": [], "state": "revoked"})
    assert revoked.json()["state"] == "revoked" and revoked.json()["roles"] == []
    assert client.get(f"{PROJECTS}/{project}", headers=member).status_code == 404
    assert client.get(PROJECTS, headers=member).json()["items"] == []
    history = db.scalars(select(MembershipRole.ended_at).where(
        MembershipRole.membership_id == member_id)).all()
    assert len(history) == 3 and all(history)

    retry = client.put(path, headers=write(owner, author.headers["etag"], revoke_key),
                       json={"roles": [], "state": "revoked"})
    assert retry.json() == revoked.json()
    restore = client.put(path, headers=write(owner, revoked.headers["etag"]),
                         json={"roles": ["member"], "state": "active"})
    assert restore.status_code == 403
    assert db.scalar(select(func.count()).select_from(Receipt).where(Receipt.route == path)) == 3


def test_appearance_is_versioned_per_account(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    path = f"{API}/me/appearance"
    current = client.get(path, headers=owner)
    assert current.json() == {"mode": "system", "accent": "indigo", "background": "default",
                              "deviceColor": False}
    change = {"mode": "dark", "accent": "teal", "background": "minimal", "deviceColor": True}
    key = str(uuid4())
    saved = client.put(path, headers=write(owner, current.headers["etag"], key), json=change)
    assert saved.json() == change and saved.headers["etag"] == client.get(path, headers=owner).headers["etag"]
    replay = client.put(path, headers=write(owner, current.headers["etag"], key), json=change)
    assert replay.json() == change and replay.headers["etag"] == saved.headers["etag"]
    assert client.put(path, headers=write(owner, current.headers["etag"]), json=change).status_code == 412
    assert client.put(path, headers=write(owner, saved.headers["etag"]),
                      json={**change, "deviceColor": "yes"}).status_code == 422

    make_user("Riley")
    assert client.get(path, headers=bearer(client, "Riley")).json()["mode"] == "system"


def test_all_appearance_combinations_reopen_across_sessions(client, user):
    from itertools import product

    path = f"{API}/me/appearance"
    author, viewer = bearer(client, "Morgan"), bearer(client, "Morgan")
    current = client.get(path, headers=author)
    for mode, accent, background in product(
            ("system", "light", "dark"),
            ("indigo", "blue", "teal", "forest", "plum", "rose", "amber", "slate"),
            ("default", "soft_tint", "minimal")):
        choice = dict(mode=mode, accent=accent, background=background, deviceColor=False)
        saved = client.put(path, headers=write(author, current.headers["etag"]), json=choice)
        assert saved.status_code == 200 and saved.json() == choice
        current = client.get(path, headers=viewer)
        assert current.json() == choice and current.headers["etag"] == saved.headers["etag"]


def test_browser_writes_need_the_session_csrf_token(client, user):
    challenge = client.get(f"{API}/auth/csrf").json()["csrfToken"]
    login = client.post(f"{API}/auth/web-sessions",
                        headers={"origin": "https://localhost:8443", "x-csrf-token": challenge},
                        json={"email": "morgan@example.com", "password": "correct synthetic password"})
    assert login.status_code == 201
    token = client.get(f"{API}/auth/csrf").json()["csrfToken"]
    payload = {"name": "Web", "governancePolicyId": POLICY_ID}
    browser = {"origin": "https://localhost:8443"}
    assert client.post(PROJECTS, headers=write(browser), json=payload).status_code == 403
    created = client.post(PROJECTS, headers=write({**browser, "x-csrf-token": token}), json=payload)
    assert created.status_code == 201
    assert client.get(PROJECTS).json()["items"][0]["name"] == "Web"
