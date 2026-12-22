"""M07 manual runs and the FR-M06.02 trace link.

D2 (owner, 22 December 2026): administrators assign testers, and authors and reviewers cannot
test. Synthetic accounts only, inside rollback-only transactions.
"""

from sqlalchemy import func, select

from app.models import RunCase, StepResult, TestRun as Run
from tests.test_case_reviews import edit, review_data  # noqa: F401 (fixture)
from tests.test_m01_contract import call
from tests.test_requirements import grant, url
from tests.test_trace import approve, trace
from tests.test_workspaces import bearer, join, write


def add_tester(client, db, project, make_user, name="Taylor"):
    membership = join(db, project, make_user(name))
    grant(db, project, membership, "tester")
    return str(membership), bearer(client, name)


def library(client, project, headers, **query):
    return call(client, "listManualLibrary", projectId=project, headers=headers, query=query or None).json()


def create(client, project, headers, assignee, versions, expected=201):
    return call(client, "createManualRun", expected=expected, projectId=project, headers=write(headers),
                body={"assigneeId": assignee, "caseVersionIds": versions})


def record(client, project, headers, run, entry, step, expected=201, **body):
    return call(client, "recordStepResult", expected=expected, projectId=project, runId=run, headers=write(headers),
                body={"runCaseId": entry, "stepId": step, **body})


def test_administrator_assigns_testers_who_never_hold_author_or_reviewer(client, db, review_data, make_user):
    project, owner, author, _, _, _ = review_data
    member = join(db, project, make_user("Casey"))
    path = url(project, "memberships", member)
    opened = client.get(path, headers=owner)
    granted = client.put(path, headers=write(owner, opened.headers["etag"]), json={"roles": ["member", "tester"], "state": "active"})
    assert granted.status_code == 200, granted.text
    assert sorted(granted.json()["roles"]) == ["member", "tester"]
    for roles in (["member", "tester", "author"], ["member", "tester", "independent_reviewer"]):
        again = client.put(path, headers=write(owner, granted.headers["etag"]), json={"roles": roles, "state": "active"})
        assert again.status_code == 403 and again.json()["code"] == "role_not_permitted"
    denied = client.put(path, headers=write(author, granted.headers["etag"]), json={"roles": ["member"], "state": "active"})
    assert denied.status_code in (403, 404)


def test_run_binds_approved_revisions_and_only_the_assignee_records(client, db, review_data, make_user):
    project, owner, author, reader, reviewer, records = review_data
    approve(client, project, author, reviewer, records["functional"][1])
    taylor, taylor_headers = add_tester(client, db, project, make_user)
    casey, casey_headers = add_tester(client, db, project, make_user, "Casey")

    testers = call(client, "listTesters", projectId=project, headers=taylor_headers).json()["items"]
    assert sorted(item["displayName"] for item in testers) == ["Casey", "Taylor"]
    call(client, "listTesters", expected=403, projectId=project, headers=reader)
    items = library(client, project, reader)["items"]
    assert [item["caseCode"] for item in items] == ["TC-1"] and items[0]["openRuns"] == 0
    version = items[0]["caseVersionId"]
    unapproved = records["boundary"][1]["caseVersionId"]

    # Only testers create runs. Assignees must be active testers. Unapproved revisions are refused.
    for who in (author, reader, reviewer, owner):
        call(client, "createManualRun", expected=403, projectId=project, headers=write(who),
             body={"assigneeId": taylor, "caseVersionIds": [version]})
    author_membership = client.get(url(project, "memberships"), headers=owner).json()["items"]
    avery = next(item["id"] for item in author_membership if item["displayName"] == "Avery")
    assert create(client, project, casey_headers, avery, [version], 422).json()["code"] == "assignee_not_tester"
    assert create(client, project, casey_headers, taylor, [unapproved], 409).json()["code"] == "case_not_approved"
    assert create(client, project, casey_headers, taylor, [version, version], 422).json()["code"] == "duplicate_case"

    made = create(client, project, casey_headers, taylor, [version])
    run = made.json()
    assert run["code"] == "RUN-1" and run["state"] == "assigned" and run["evidence"] == "status_receipt"
    assert run["requestedBy"]["displayName"] == "Casey" and run["assignee"]["displayName"] == "Taylor"
    assert not run["viewer"]["canRecord"] and run["viewer"]["canReassign"]
    assert library(client, project, reader, assignment="open")["items"][0]["openRuns"] == 1
    assert library(client, project, reader, assignment="none")["items"] == []
    entry = run["cases"][0]
    assert entry["caseVersionId"] == version and entry["approved"]
    steps = entry["steps"]
    ids = dict(projectId=project, runId=run["id"])

    # Reassignment before start keeps history in the audit and needs the current version.
    call(client, "reassignRun", expected=428, headers=write(casey_headers), body={"assigneeId": casey}, **ids)
    moved = call(client, "reassignRun", headers=write(casey_headers, made.headers["etag"]), body={"assigneeId": casey}, **ids)
    assert moved.json()["assignee"]["displayName"] == "Casey"
    back = call(client, "reassignRun", headers=write(casey_headers, moved.headers["etag"]), body={"assigneeId": taylor}, **ids)

    # Only the assignee records. Executed steps need an actual. Blocked and skipped need a reason.
    first = steps[0]["stepId"]
    assert record(client, project, casey_headers, run["id"], entry["runCaseId"], first, 403,
                  status="passed", actual="Shown").json()["code"] == "not_assignee"
    assert record(client, project, taylor_headers, run["id"], entry["runCaseId"], first, 422,
                  status="passed").json()["code"] == "actual_required"
    assert record(client, project, taylor_headers, run["id"], entry["runCaseId"], first, 422,
                  status="blocked").json()["code"] == "reason_required"
    assert record(client, project, taylor_headers, run["id"], entry["runCaseId"], records["boundary"][1]["id"], 422,
                  status="skipped", reason="n/a").json()["code"] == "step_not_in_run"
    failed = record(client, project, taylor_headers, run["id"], entry["runCaseId"], first,
                    status="failed", actual="No confirmation").json()
    assert failed["state"] == "in_progress" and failed["totals"]["failed"] == 1
    result = failed["cases"][0]["steps"][0]["result"]
    assert result["expected"] == steps[0]["expected"] and result["recordedBy"] == "Taylor"
    current = call(client, "getRun", headers=casey_headers, **ids)
    assert current.headers["etag"] != back.headers["etag"]
    started = call(client, "reassignRun", expected=409, headers=write(casey_headers, current.headers["etag"]),
                   body={"assigneeId": casey}, **ids)
    assert started.json()["code"] == "run_started"

    # A correction adds an attempt. The earlier one stays readable.
    corrected = record(client, project, taylor_headers, run["id"], entry["runCaseId"], first,
                       status="passed", actual="Confirmation shown").json()
    attempts = corrected["cases"][0]["steps"][0]["attempts"]
    assert [item["status"] for item in attempts] == ["failed", "passed"]
    assert db.scalar(select(func.count()).select_from(StepResult).where(StepResult.project_id == project)) == 2

    # Trace shows the run without an outcome while it is open.
    case = trace(client, project, reader)["requirements"][0]["cases"]
    linked = next(item for item in case if item["code"] == "TC-1")["run"]
    assert linked["code"] == "RUN-1" and linked["outcome"] is None

    # Completion with an unrecorded or blocked step is never a pass.
    opened = call(client, "getRun", headers=taylor_headers, **ids)
    call(client, "completeRun", expected=403, headers=write(casey_headers, opened.headers["etag"]), body={}, **ids)
    if len(steps) > 1:
        record(client, project, taylor_headers, run["id"], entry["runCaseId"], steps[1]["stepId"],
               status="blocked", reason="Payment sandbox down")
        opened = call(client, "getRun", headers=taylor_headers, **ids)
    done = call(client, "completeRun", headers=write(taylor_headers, opened.headers["etag"]), body={}, **ids).json()
    assert done["state"] == "completed" and done["finishedAt"]
    expected = "incomplete" if len(steps) > 1 else "passed"
    assert done["outcome"] == expected
    assert len(done["summary"]["unresolved"]) == len(steps) - 1
    assert not done["viewer"]["canRecord"]
    assert record(client, project, taylor_headers, run["id"], entry["runCaseId"], first, 409,
                  status="passed", actual="Again").json()["code"] == "run_completed"
    linked = next(item for item in trace(client, project, reader)["requirements"][0]["cases"]
                  if item["code"] == "TC-1")["run"]
    assert linked["outcome"] == expected
    listed = call(client, "listRuns", projectId=project, headers=reader, query={"state": "completed"}).json()
    assert [item["code"] for item in listed["items"]] == ["RUN-1"]
    mine = call(client, "listRuns", projectId=project, headers=casey_headers, query={"mine": "true"}).json()
    assert mine["items"] == []


def test_involved_testers_are_refused_and_raw_files_are_disabled(client, db, review_data, make_user):
    project, owner, author, reader, reviewer, records = review_data
    approve(client, project, author, reviewer, records["functional"][1])
    taylor, taylor_headers = add_tester(client, db, project, make_user)
    version = library(client, project, reader)["items"][0]["caseVersionId"]
    # Jamie approved the requirement and the case. Becoming a tester later never makes Jamie independent.
    members = client.get(url(project, "memberships"), headers=owner).json()["items"]
    jamie = next(item["id"] for item in members if item["displayName"] == "Jamie")
    opened = client.get(url(project, "memberships", jamie), headers=owner)
    changed = client.put(url(project, "memberships", jamie), headers=write(owner, opened.headers["etag"]),
                         json={"roles": ["member", "tester"], "state": "active"})
    assert changed.status_code == 200, changed.text
    casey, casey_headers = add_tester(client, db, project, make_user, "Casey")
    refused = create(client, project, taylor_headers, jamie, [version], 403).json()
    assert refused["code"] == "tester_not_independent"
    assert refused["errors"] == [{"pointer": "/caseVersionIds/0", "code": "tester_involved"}]

    run = create(client, project, casey_headers, taylor, [version]).json()
    path = url(project, "runs", run["id"], "artifacts")
    assert client.post(path, headers=write(taylor_headers), json={"file": "canary"}).status_code == 422
    entry = run["cases"][0]
    saved = record(client, project, taylor_headers, run["id"], entry["runCaseId"], entry["steps"][0]["stepId"],
                   status="failed", actual="canary")
    result = saved.json()["cases"][0]["steps"][0]["result"]
    body = {"resultId": result["id"], "status": "failed"}
    assert client.post(path, headers=write(casey_headers), json=body).status_code == 403
    headers = write(taylor_headers, saved.headers["etag"])
    for _ in range(2):
        receipt = client.post(path, headers=headers, json=body)
        assert receipt.status_code == 200, receipt.text
        assert receipt.json()["cases"][0]["steps"][0]["result"]["receipt"].startswith("Verified")
    from app.models import Artifact
    from app.execution import reveal
    assert b"canary" not in reveal(db.scalar(select(Artifact).where(Artifact.result_id == result["id"])))
    # Non-members see nothing.
    make_user("Sam")
    stranger = bearer(client, "Sam")
    call(client, "getRun", expected=404, projectId=project, runId=run["id"], headers=stranger)
    assert db.scalar(select(func.count()).select_from(Run).where(Run.project_id == project)) == 1
    assert db.scalar(select(func.count()).select_from(RunCase).where(RunCase.project_id == project)) == 1


def test_a_new_baseline_closes_open_runs_and_hides_old_revisions(client, db, review_data, make_user):
    project, owner, author, reader, reviewer, records = review_data
    approve(client, project, author, reviewer, records["functional"][1])
    taylor, taylor_headers = add_tester(client, db, project, make_user)
    casey, casey_headers = add_tester(client, db, project, make_user, "Casey")
    version = library(client, project, reader)["items"][0]["caseVersionId"]
    run = create(client, project, casey_headers, taylor, [version]).json()
    # A new revision of the case is no longer approved. The old run still binds the old one.
    opened = client.get(url(project, "cases", records["functional"][1]["caseId"]), headers=author)
    edit(client, project, author, opened)
    assert library(client, project, reader)["items"] == []
    body = call(client, "getRun", projectId=project, runId=run["id"], headers=taylor_headers).json()
    assert body["cases"][0]["caseVersionId"] == version and not body["cases"][0]["approved"]
    assert create(client, project, casey_headers, taylor, [version], 409).json()["code"] == "case_not_approved"
