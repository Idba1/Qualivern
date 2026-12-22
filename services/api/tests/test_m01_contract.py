"""Exercise the original M01 HTTP contract against two sessions and real PostgreSQL."""

import pytest
from itertools import product
import json
from pathlib import Path
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

from app import operator_cli


SPEC = json.loads((Path(__file__).resolve().parents[3] / "docs/api/openapi.json").read_bytes())
ALL_OPERATIONS = {
    operation["operationId"]: (method.upper(), path, operation)
    for path, methods in SPEC["paths"].items() for method, operation in methods.items()
}
OPERATIONS = {name: value for name, value in ALL_OPERATIONS.items()
              if not value[1].startswith(("/auth/oauth/", "/projects/{projectId}/requirement",
                                          "/projects/{projectId}/generations", "/projects/{projectId}/cases",
                                          "/projects/{projectId}/validations", "/projects/{projectId}/reviews",
                                          "/projects/{projectId}/trace", "/projects/{projectId}/baselines",
                                          "/projects/{projectId}/impact", "/projects/{projectId}/manual-",
                                          "/projects/{projectId}/runs", "/projects/{projectId}/testers",
                                          "/projects/{projectId}/defects", "/projects/{projectId}/regression-",
                                          "/projects/{projectId}/readiness", "/projects/{projectId}/release-",
                                          "/projects/{projectId}/report-", "/projects/{projectId}/execution"))}
ORIGIN = "https://localhost:8443"
LOGIN = {"email": "morgan@example.com", "password": "correct synthetic password"}


def resolve(schema):
    if "$ref" not in schema:
        return schema
    _, section, name = schema["$ref"].removeprefix("#/").split("/")
    return SPEC["components"][section][name]


def validate(value, schema):
    # Keep local JSON pointers rooted in the checked-in OpenAPI document.
    Draft202012Validator(
        {"components": SPEC["components"], **schema}, format_checker=FormatChecker()
    ).validate(value)


def call(client, name, *, expected=200, headers=None, body=None, query=None, **ids):
    method, path, operation = ALL_OPERATIONS[name]
    if body is not None and expected < 400:
        validate(body, operation["requestBody"]["content"]["application/json"]["schema"])
    response = client.request(method, "/api/v1" + path.format(**ids), headers=headers, json=body, params=query)
    assert response.status_code == expected, name
    contract = resolve(operation["responses"][str(expected)])
    for key, definition in contract["headers"].items():
        declaration = resolve(definition)
        if declaration.get("required") or key == "Cache-Control":
            assert key in response.headers, (name, key)
        for value in response.headers.get_list(key):
            validate(value, declaration["schema"])
    if "ETag" in contract["headers"]:
        etag = response.headers["ETag"]
        assert len(etag) > 2 and etag.startswith('"') and etag.endswith('"')
    if "content" in contract:
        media = response.headers["content-type"].split(";")[0]
        validate(response.json(), contract["content"][media]["schema"])
        if expected >= 400:
            assert response.json()["status"] == expected
            assert response.json()["correlationId"] == response.headers["X-Correlation-Id"]
    else:
        assert not response.content
    return response


def write(headers, version=None):
    result = {**headers, "Idempotency-Key": str(uuid4())}
    if version:
        result["If-Match"] = version.headers["ETag"]
    return result


def browser_headers(client):
    csrf = call(client, "getCsrf").json()["csrfToken"]
    return {"Origin": ORIGIN, "X-CSRF-Token": csrf}


def native_headers(client, login):
    session = call(client, "signInNative", expected=201, body=login).json()
    return {"Authorization": f"Bearer {session['accessToken']}"}


@pytest.mark.migrator_only("runs the operator CLI, which uses the migrator")
def test_original_m01_operations_share_one_account_and_enforce_authority(client, db, user, monkeypatch):
    assert len(OPERATIONS) == 16
    web_login = call(client, "signInWeb", expected=201, body=LOGIN, headers=browser_headers(client))
    assert web_login.json()["userId"] == str(user.id)
    assert "accessToken" not in web_login.json()
    web = browser_headers(client)
    policy, = web_login.json()["governancePolicyIds"]
    payload = {"name": "Shared project", "governancePolicyId": policy}
    key = write(web)
    created = call(client, "createProject", expected=201, headers=key, body=payload)
    project = {"projectId": created.json()["id"]}
    assert created.headers["location"] == f"/api/v1/projects/{project['projectId']}"
    assert call(client, "createProject", expected=201, headers=key, body=payload).json() == created.json()
    call(client, "createProject", expected=409, headers=key, body={**payload, "name": "Different"})

    # Exercise the actual operator functions in the same rollback-only test transaction.
    answers = iter(["Riley", "riley@example.com", "riley@example.com"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr(operator_cli, "getpass", lambda _: LOGIN["password"])
    operator_cli.provision(db, creator=False)
    db.commit()

    with TestClient(client.app, base_url=ORIGIN) as mobile:
        owner = native_headers(mobile, LOGIN)
        peer = native_headers(mobile, {**LOGIN, "email": "riley@example.com"})
        assert call(mobile, "getSession", headers=owner).json()["userId"] == str(user.id)
        call(mobile, "getProject", headers=peer, expected=404, **project)
        call(mobile, "createProject", expected=403, headers=write(peer), body=payload)
        assert call(mobile, "listProjects", headers=peer).json()["items"] == []
        operator_cli.assign(db, UUID(project["projectId"]))
        db.commit()

        assert call(mobile, "listProjects", headers=owner).json()["items"] == [created.json()]
        opened = call(mobile, "getProject", headers=owner, **project)
        assert opened.json() == created.json() and opened.headers["ETag"] == created.headers["ETag"]
        assert call(client, "getDashboard", **project).json()["projectId"] == project["projectId"]
        current = call(mobile, "getSettings", headers=owner, **project)
        edit = {"name": "Revised", "description": "Synthetic acceptance fixture"}
        call(mobile, "replaceSettings", expected=403, headers=write(peer, current), body=edit, **project)
        call(client, "replaceSettings", expected=428, headers=write(web), body=edit, **project)
        saved = call(client, "replaceSettings", headers=write(web, current), body=edit, **project)
        assert call(mobile, "getSettings", headers=peer, **project).json() == saved.json() == edit
        call(mobile, "replaceSettings", expected=412, headers=write(owner, current), body=edit, **project)

        members = call(client, "listMemberships", **project).json()["items"]
        target, = [item for item in members if item["displayName"] == "Riley"]
        scope = {**project, "membershipId": target["id"]}
        current = call(mobile, "getMembership", headers=owner, **scope)
        role = {"roles": ["member", "author"], "state": "active"}
        changed = call(client, "replaceMembership", headers=write(web, current), body=role, **scope)
        assert call(mobile, "getProject", headers=peer, **project).json()["roles"] == role["roles"]
        call(mobile, "replaceMembership", headers=write(owner, changed),
             body={"roles": [], "state": "revoked"}, **scope)
        call(mobile, "getDashboard", expected=404, headers=peer, **project)

        current = call(client, "getAppearance")
        prefs = {"mode": "dark", "accent": "plum", "background": "minimal", "deviceColor": True}
        call(mobile, "replaceAppearance", headers=write(owner, current), body=prefs)
        assert call(client, "getAppearance").json() == prefs
        assert call(mobile, "getAppearance", headers=peer).json() == current.json()
        call(client, "signOut", expected=204, headers=web)
        call(client, "getSession", expected=401)
        assert call(mobile, "getSession", headers=owner).json()["userId"] == str(user.id)
        call(mobile, "signOut", expected=204, headers=owner)
        call(mobile, "getSession", expected=401, headers=owner)


def test_all_appearance_choices_round_trip_in_postgresql(client):
    auth = native_headers(client, LOGIN)
    current = call(client, "getAppearance", headers=auth)
    fields = SPEC["components"]["schemas"]["Appearance"]["properties"]
    keys = ["mode", "accent", "background", "deviceColor"]
    choices = [fields[key]["enum"] for key in keys[:3]]
    assert [len(values) for values in choices] == [3, 8, 3]
    for options in product(*choices, [False, True]):
        draft = dict(zip(keys, options, strict=True))
        saved = call(client, "replaceAppearance", headers=write(auth, current), body=draft)
        current = call(client, "getAppearance", headers=auth)
        assert current.json() == saved.json() == draft
        assert current.headers["ETag"] == saved.headers["ETag"]
