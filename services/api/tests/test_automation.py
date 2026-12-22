import pytest
from uuid import uuid4

from app import automation, execution
from tests.test_case_reviews import review_data  # noqa: F401
from tests.test_requirements import url, grant
from tests.test_trace import approve
from tests.test_workspaces import bearer, join, write


@pytest.fixture
def fixture(client, db, review_data, make_user):
    project, _, author, reader, reviewer, records = review_data
    result = records["criterion"][1]
    approve(client, project, author, reviewer, result)
    grant(db, project, join(db, project, make_user("Opal")), "operator")
    return url(project, "execution"), bearer(client, "Opal"), reader, result["caseVersionId"]


def test_approved_only_web_and_replay(client, db, fixture):
    path, operator, reader, version = fixture
    body = dict(action="queue", caseVersionId=version, profile="web")
    assert client.get(path, headers=reader).json()["profiles"] == []
    assert client.post(path, headers=write(reader), json=body).status_code == 403
    for key, value in (("profile", "https://example.com"), ("caseVersionId", str(uuid4()))):
        assert client.post(path, headers=write(operator), json={**body, key: value}).status_code in (403, 409)
    headers = write(operator)
    response = client.post(path, headers=headers, json=body)
    assert response.status_code == 200, response.text
    assert client.post(path, headers=headers, json=body).json() == response.json()
    board = client.get(path, headers=operator).json()
    assert board["cases"][0]["id"] == version and len(board["jobs"]) == 1
    jid, aid, cmd = execution.claim(db, automation.authorize)
    assert cmd == {"profile": "web"}
    job, attempt = execution.current(db, jid, aid)
    execution.finish(db, job, attempt, "passed")
    db.commit()
    item, = client.get(path, headers=operator).json()["jobs"]
    assert item["state"] == "completed" and any("passed" in line for line in item["lines"])
    assert client.post(path, headers=write(operator, board["jobs"][0]["tag"]),
                       json=dict(action="cancel", jobId=item["id"])).status_code == 412


@pytest.mark.parametrize("profile,expected", [("api", "passed"), ("api-empty", "failed"), ("api-timeout", "incomplete")])
def test_loopback_api(profile, expected):
    cmd = {"profile": profile}
    result = execution.launch(cmd, lambda: False)
    outcome, observed, image = automation.validate(cmd, result)
    assert outcome == expected and not image and "Bearer" not in str(result)
    if expected != "incomplete":
        assert observed["HTTP (unasserted)"] in (200, 201) and observed["authorization"] == "[masked]"


@pytest.mark.parametrize("profile", ["latency", "latency-slow", "headers", "access"])
def test_bounds(profile):
    import os
    if profile == "access" and not os.getenv("QV_FIXTURE_PYTHON"):
        pytest.skip("requires local Chrome")
    cmd = {"profile": profile}
    result = execution.launch(cmd, lambda: False)
    outcome, observed, _ = automation.validate(cmd, result)
    assert outcome == ("failed" if profile == "latency-slow" else "passed")
    assert (observed["finding"] == "profile breached") == (outcome == "failed")
    with pytest.raises(ValueError):
        automation.validate(cmd, {"compliant": "yes", "milliseconds": -1})


def test_real_offline_chrome():
    import os
    if not os.getenv("QV_FIXTURE_PYTHON"):
        pytest.skip("requires the local Chrome driver")
    for profile in ("web", "web-regression", "web-moved"):
        command = dict(profile=profile)
        result = execution.launch(command, lambda: False)
        assert result, profile
        outcome, observation, image = automation.validate(command, result)
        assert outcome == ("passed" if profile == "web" else "failed")
        assert bool(image) == (profile != "web")
        assert (observation["observed"] == "locator_missing") == (profile == "web-moved")


def test_lab_exclusive_pin_and_quarantine(client, db, fixture, monkeypatch):
    from app.models import LabLease
    from sqlalchemy import select
    path, operator, _, version = fixture
    body = dict(action="queue", caseVersionId=version, profile="mobile")
    monkeypatch.delenv("QV_CHECKOUT_LAB", raising=False)
    assert client.post(path, headers=write(operator), json=body).status_code == 403
    monkeypatch.setenv("QV_CHECKOUT_LAB", "emulator-5554:" + "a" * 64 + ":" + "b" * 64)
    control, = client.get(path, headers=operator).json()["jobs"]
    reserve = dict(action="reserve", jobId=control["id"])
    assert client.post(path, headers=write(operator), json=reserve).status_code == 200
    assert client.post(path, headers=write(operator), json=reserve).status_code == 409
    assert client.post(path, headers=write(operator), json=body).status_code == 200
    assert client.post(path, headers=write(operator), json=body).status_code == 409
    jid, aid, cmd = execution.claim(db, automation.authorize)
    assert cmd["target"] == "emulator-5554" and cmd["build"].startswith("a" * 64)
    job, attempt = execution.current(db, jid, aid)
    execution.finish(db, job, attempt, "interrupted")
    db.commit()
    assert db.scalar(select(LabLease)).state == "quarantined"
    assert client.post(path, headers=write(operator), json=reserve).status_code == 409


def test_repair_is_separate_and_requires_human_decision(client, db, fixture, review_data):
    path, operator, reader, version = fixture
    reviewer = review_data[4]
    posted = client.post(path, headers=write(operator), json=dict(action="queue", profile="web-moved", caseVersionId=version))
    source = posted.json()["id"]
    job, attempt = execution.current(db, *execution.claim(db, automation.authorize)[:2])
    execution.finish(db, job, attempt, "failed", {"observed": "locator_missing"})
    db.commit()
    item, = client.get(path, headers=reviewer).json()["jobs"]
    assert item["actions"] == ["approve", "reject"]
    verify = dict(jobId=source, action="verify")
    assert client.post(path, headers=write(operator, item["tag"]), json=verify).status_code == 409
    decision = dict(jobId=source, action="approve", reason="One matching control")
    assert client.post(path, headers=write(reader, item["tag"]), json=decision).status_code == 403
    assert client.post(path, headers=write(reviewer, item["tag"]), json=decision).status_code == 200
    accepted, = client.get(path, headers=operator).json()["jobs"]
    assert set(accepted["actions"]) == {"verify","refer"} and accepted["state"] == "completed"
    check = client.post(path, headers=write(operator, accepted["tag"]), json=verify)
    assert check.status_code == 200 and check.json()["id"] != source
    jid, aid, cmd = execution.claim(db, automation.authorize)
    assert aid != attempt.id and cmd["profile"] == "web-verify" and attempt.outcome == "failed"
    import os
    if os.getenv("QV_FIXTURE_PYTHON"):
        assert automation.validate(cmd, execution.launch(cmd, lambda: False))[0] == "passed"


def test_signed_build_replay_and_revocation(client, db, fixture, review_data, monkeypatch, tmp_path, make_user):
    from app import pipeline
    from app.core import settings
    import json
    path, operator, _, version = fixture
    project = review_data[0]
    grant(db, project, join(db, project, make_user("Ian")), "integrator")
    integrator = bearer(client, "Ian")
    file = tmp_path / "event.json"
    monkeypatch.setattr(pipeline, "path", lambda _: file)
    event = dict(project=str(project), repository=pipeline.REPO, branch="main", commit="f"*40,
                 build="a"*64, pipeline="checkout-v1")
    def deliver(body):
        file.write_text(json.dumps({**body, "signature": pipeline.sign(settings().secret, body)}))
    deliver({**event, "branch": "unreviewed"})
    assert not pipeline.read(project)
    deliver(event)
    profile, = client.get(path, headers=integrator).json()["profiles"]
    body = dict(action="queue", caseVersionId=version, profile=profile["id"])
    assert client.post(path, headers=write(operator), json=body).status_code == 403
    initial = client.post(path, headers=write(integrator), json=body)
    assert initial.status_code == 200, initial.text
    assert client.post(path, headers=write(integrator), json=body).json() == initial.json()
    file.write_text(json.dumps({**event, "signature": "invalid"}))
    assert execution.claim(db, automation.authorize) is None
    db.commit()
    job, = client.get(path, headers=integrator).json()["jobs"]
    assert job["state"] == "blocked" and not job["actions"]


def test_automated_scope_exactness(client, db, fixture, review_data):
    from tests.test_regression import freeze
    from tests.test_m01_contract import call
    path, operator, reader, version = fixture
    project, _, _, _, reviewer, _ = review_data
    scope = freeze(client, project, reviewer, included=[{"caseVersionId": version}]).json()
    control, = client.get(path, headers=operator).json()["jobs"]
    assert control["lines"] == [version]
    body = dict(action="regression_api", jobId=scope["id"])
    assert client.post(path, headers=write(operator, control["tag"]),
                       json={**body, "caseVersionId": version}).status_code == 403
    sent = client.post(path, headers=write(operator, control["tag"]), json=body)
    assert sent.status_code == 200, sent.text
    jid, aid, cmd = execution.claim(db, automation.authorize)
    job, attempt = execution.current(db, jid, aid)
    assert str(job.case_version_id) == version
    outcome, observed, _ = automation.validate(cmd, execution.launch(cmd, lambda: False))
    execution.finish(db, job, attempt, outcome, observed)
    db.commit()
    view = call(client, "getRegressionScope", projectId=project, scopeId=scope["id"], headers=reader)
    assert view.json()["comparison"]["totals"]["passed"] == 1
    trace = call(client, "getTrace", projectId=project, headers=reader).json()
    assert any(str(jid) in line for c in trace["requirements"][0]["cases"] for line in c["automation"])
    body = call(client, "getReadiness", projectId=project, headers=reader).json()
    gate = next(g for g in body["gates"] if g["key"] == "api_testing")
    assert gate["figures"]["passed"] == 1 and gate["state"] == "available" and body["score"] is None


def test_actual_dispatch_and_protected_screenshot(client, db, fixture, monkeypatch):
    import os
    from sqlalchemy.orm import Session
    if not os.getenv("QV_FIXTURE_PYTHON"):
        pytest.skip("requires local Chrome")
    path, operator, reader, version = fixture
    # Keep the service's transactions in the test's rollback boundary.
    monkeypatch.setattr(execution, "Session", lambda engine: Session(engine, join_transaction_mode="create_savepoint"))
    response = client.post(path, headers=write(operator),
                           json=dict(action="queue", profile="web-regression", caseVersionId=version))
    assert response.status_code == 200
    assert execution.dispatch(automation.authorize, automation.validate, db.get_bind())
    job, = client.get(path, headers=operator).json()["jobs"]
    assert job["state"] == "completed" and any("failed" in line for line in job["lines"])
    image, = job["pictures"]
    route = path + "/pictures/" + image
    assert client.get(route, headers=reader).status_code == 403
    assert client.get(route, headers=operator).json()["png"].startswith("iVBOR")
    assert not execution.dispatch(automation.authorize, automation.validate, db.get_bind())


def test_failure_referral_requires_independent_observation(client, db, fixture, review_data, make_user):
    from tests.test_runs import add_tester, record
    from tests.test_defects import draft
    from tests.test_m01_contract import call
    from app.models import Referral
    from sqlalchemy import select
    path, operator, _, version = fixture
    project = review_data[0]
    _, tester = add_tester(client, db, project, make_user)
    queued = client.post(path, headers=write(operator), json=dict(action="queue", profile="api-empty", caseVersionId=version))
    jid, aid, cmd = execution.claim(db, automation.authorize)
    job, attempt = execution.current(db, jid, aid)
    outcome, observed, _ = automation.validate(cmd, execution.launch(cmd, lambda: False))
    execution.finish(db, job, attempt, outcome, observed)
    db.commit()
    for action, who in [("refer", operator), ("reproduce", tester)]:
        board = call(client, "executionBoard", headers=who, projectId=project).json()
        item, = board["jobs"]
        assert action in item["actions"]
        body = {"action": action, "jobId": queued.json()["id"]}
        if action == "reproduce":
            # A role change must not allow the original operator to reproduce their own referral.
            owner = review_data[1]
            path_to_member = url(project, "memberships", str(job.requested_by))
            current = client.get(path_to_member, headers=owner)
            changed = client.put(path_to_member, headers=write(owner, current.headers["etag"]),
                                 json={"state": "active", "roles": ["member", "tester"]})
            assert changed.status_code == 200
            call(client, "executionCommand", projectId=project, headers=write(operator, item["tag"]),
                 body=body, expected=403)
            own, = client.get(path, headers=operator).json()["jobs"]
            assert "reproduce" not in own["actions"]
        call(client, "executionCommand", projectId=project, headers=write(who, item["tag"]), body=body)
    run_id = str(db.scalar(select(Referral.run_id).where(Referral.attempt_id == aid)))
    opened = call(client, "getRun", projectId=project, runId=run_id, headers=tester)
    call(client, "reassignRun", projectId=project, runId=run_id, headers=write(tester, opened.headers["etag"]),
         body={"assigneeId": str(job.requested_by)}, expected=403)
    run = opened.json()
    assert run["sourceAttempt"] == str(aid) and run["totals"]["unrecorded"] == 1
    entry = run["cases"][0]
    failed = record(client, project, tester, run_id, entry["runCaseId"], entry["steps"][0]["stepId"],
                    status="failed", actual="Confirmed missing number").json()
    defect = draft(client, project, tester, failed["cases"][0]["steps"][0]["result"]["id"]).json()
    assert defect["state"] == "draft" and str(aid) in defect["reproduction"]


def test_private_api_draft_has_no_dispatch_or_cross_operator_access(client, db, fixture, review_data, make_user):
    from tests.test_m01_contract import call
    from app.models import Execution
    from sqlalchemy import select

    path, operator, reader, version = fixture
    project = review_data[0]
    grant(db, project, join(db, project, make_user("Parker")), "operator")
    other = bearer(client, "Parker")

    def board(who):
        return call(client, "executionBoard", projectId=project, headers=who).json()

    body = {"action": "save_draft", "profile": "api"}
    assert board(operator)["draft"] is None
    assert client.post(path, headers=write(reader), json=body).status_code == 403
    for extra in [{"profile": "web"}, {"profile": "https://example.com"}, {"caseVersionId": version},
                  {"reason": "canary"}, {"authorization": "canary"}]:
        assert client.post(path, headers=write(operator), json={**body, **extra}).status_code == 422
    headers = write(operator)
    first = call(client, "executionCommand", projectId=project, headers=headers, body=body)
    original = board(operator)["draft"]
    assert original == {"profile": "api", "tag": first.headers["etag"]}
    assert board(reader)["draft"] is None and board(other)["draft"] is None
    changed = {**body, "profile": "api-empty"}
    assert client.post(path, headers=write(operator), json=changed).status_code == 428
    replace = client.post(path, headers=write(operator, original["tag"]), json=changed)
    assert replace.status_code == 200 and replace.json() == first.json()
    assert client.post(path, headers=write(operator, original["tag"]), json=body).status_code == 412
    assert client.post(path, headers=headers, json=body).json() == first.json()
    assert board(operator)["draft"]["profile"] == "api-empty"
    assert db.scalar(select(Execution.id).where(Execution.project_id == project)) is None
