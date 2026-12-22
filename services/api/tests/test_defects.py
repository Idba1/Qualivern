"""M09 defect reports from failed manual steps (FR-M09.01, FR-M09.02, FR-M09.04).

Testers draft, edit and confirm or withdraw their own reports. AI wording (D3) and evidence files
(D4) stay disabled. Synthetic accounts only, inside rollback-only transactions.
"""

from tests.test_case_reviews import review_data  # noqa: F401 (fixture)
from tests.test_m01_contract import call
from tests.test_requirements import STORY, url
from tests.test_review import confirm, decide
from tests.test_runs import add_tester, create, library, record
from tests.test_trace import approve, trace
from tests.test_workspaces import bearer, write


def failed_run(client, db, review_data, make_user):
    """Taylor runs the approved TC-1 and fails its first step."""
    project, owner, author, reader, reviewer, records = review_data
    approve(client, project, author, reviewer, records["functional"][1])
    taylor, taylor_headers = add_tester(client, db, project, make_user)
    casey, casey_headers = add_tester(client, db, project, make_user, "Casey")
    version = library(client, project, reader)["items"][0]["caseVersionId"]
    run = create(client, project, casey_headers, taylor, [version]).json()
    entry = run["cases"][0]
    step = entry["steps"][0]
    failed = record(client, project, taylor_headers, run["id"], entry["runCaseId"], step["stepId"],
                    status="failed", actual="No confirmation after 9 seconds").json()
    result = failed["cases"][0]["steps"][0]["result"]
    return project, reader, author, reviewer, run, entry, step, result, taylor_headers, casey_headers


def draft(client, project, headers, result_id, expected=201, **extra):
    return call(client, "createDefect", expected=expected, projectId=project, headers=write(headers),
                body={"stepResultId": result_id, **extra})


def new_baseline(client, project, author, reviewer):
    requirement = client.get(url(project, "requirements"), headers=author).json()["items"][0]["id"]
    tag = client.get(url(project, "requirements", requirement), headers=author).headers["etag"]
    revised = client.post(url(project, "requirements", requirement, "versions"), headers=write(author, tag),
                          json={**STORY, "body": STORY["body"] + " Receipts are emailed."}).json()
    client.post(url(project, "requirement-versions", revised["head"]["id"], "analyses"), headers=write(author), json={})
    tag = client.get(url(project, "requirements", requirement), headers=author).headers["etag"]
    sent = client.post(url(project, "requirement-versions", revised["head"]["id"], "submissions"),
                       headers=write(author, tag), json={})
    assert confirm(client, project, reviewer, sent.json()["head"]["frozenClauses"][1]["id"]).status_code == 201
    assert decide(client, project, reviewer, client.get(url(project, "requirements", requirement),
                                                        headers=author)).status_code == 200


def test_assignee_drafts_from_the_failure_and_confirms_after_rechecks(client, db, review_data, make_user):
    project, reader, author, reviewer, run, entry, step, result, taylor, casey = failed_run(client, db, review_data, make_user)

    # Only the run's assignee, holding the tester role, drafts. Passed or replaced results are refused.
    assert draft(client, project, author, result["id"], 403).json()["code"] == "tester_required"
    assert draft(client, project, casey, result["id"], 403).json()["code"] == "not_assignee"
    made = draft(client, project, taylor, result["id"], severity="major")
    defect = made.json()
    assert defect["code"] == "BUG-1" and defect["state"] == "draft"
    assert defect["expected"] == step["expected"] and defect["actual"] == "No confirmation after 9 seconds"
    assert step["action"] in defect["reproduction"] and defect["summary"] == "TC-1 step 1 failed"
    assert defect["source"]["stepResultId"] == result["id"] and defect["source"]["runCode"] == "RUN-1"
    assert defect["missing"] == ["priority"] and defect["blockers"] == []
    assert defect["viewer"] == {"canEdit": True, "canConfirm": False, "canWithdraw": True}
    assert defect["suggestions"] == "disabled" and defect["evidence"] == "disabled"
    assert draft(client, project, taylor, result["id"], 409).json()["code"] == "defect_exists"
    ids = dict(projectId=project, defectId=defect["id"])

    # The run and trace link the draft. Members read it. Only the author edits.
    opened = call(client, "getRun", projectId=project, runId=run["id"], headers=reader).json()
    assert opened["cases"][0]["steps"][0]["defect"] == {"id": defect["id"], "code": "BUG-1", "state": "draft"}
    linked = next(item for item in trace(client, project, reader)["requirements"][0]["cases"]
                  if item["code"] == "TC-1")["run"]
    assert linked["defects"] == [{"id": defect["id"], "code": "BUG-1", "state": "draft"}]
    seen = call(client, "getDefect", headers=reader, **ids).json()
    assert not seen["viewer"]["canEdit"]
    edited_body = {**{key: defect[key] for key in ("summary", "reproduction", "expected", "actual")},
                   "summary": "Payment confirmation never appears", "severity": "major", "priority": "high"}
    call(client, "replaceDefect", expected=428, headers=write(taylor), body=edited_body, **ids)
    assert call(client, "replaceDefect", expected=403, headers=write(casey, made.headers["etag"]),
                body=edited_body, **ids).json()["code"] == "not_author"
    call(client, "replaceDefect", expected=422, headers=write(taylor, made.headers["etag"]),
         body={**edited_body, "actual": "  "}, **ids)
    edited = call(client, "replaceDefect", headers=write(taylor, made.headers["etag"]), body=edited_body, **ids)
    assert edited.json()["priority"] == "high" and edited.json()["viewer"]["canConfirm"]
    call(client, "confirmDefect", expected=412, headers=write(taylor, made.headers["etag"]), body={}, **ids)

    # AI wording is disabled and the draft stays available.
    assert call(client, "suggestDefectWording", expected=403, headers=write(taylor), body={},
                **ids).json()["code"] == "ai_disabled"

    confirmed = call(client, "confirmDefect", headers=write(taylor, edited.headers["etag"]), body={}, **ids).json()
    assert confirmed["state"] == "confirmed" and confirmed["confirmedBy"]["displayName"] == "Taylor"
    assert confirmed["confirmedAt"] and confirmed["viewer"]["canEdit"] is False
    again = call(client, "getDefect", headers=taylor, **ids)
    assert call(client, "replaceDefect", expected=409, headers=write(taylor, again.headers["etag"]),
                body=edited_body, **ids).json()["code"] == "defect_closed"
    listed = call(client, "listDefects", projectId=project, headers=reader, query={"state": "confirmed"}).json()
    assert [(item["code"], item["caseCode"], item["step"]) for item in listed["items"]] == [("BUG-1", "TC-1", 1)]
    assert listed["total"] == 1

    from tests.test_readiness import readiness
    previous = readiness(client, project, reader)["baseline"]["id"]
    new_baseline(client, project, author, reviewer)
    current = readiness(client, project, reader)
    history = readiness(client, project, reader, baselineId=previous)
    for body, count in ((history, 1), (current, 0)):
        gate = next(g for g in body["gates"] if g["key"] == "defects")
        assert gate["figures"]["confirmed"] == count
    assert {"kind": "prior_confirmed_defects", "count": 1, "link": "defects"} in current["blockers"]
    assert all(b["kind"] != "confirmed_defects" for b in current["blockers"])


def test_changed_sources_block_confirmation_and_withdrawn_drafts_free_the_failure(client, db, review_data, make_user):
    project, reader, author, reviewer, run, entry, step, result, taylor, _ = failed_run(
        client, db, review_data, make_user)
    made = draft(client, project, taylor, result["id"], severity="minor", priority="low")
    ids = dict(projectId=project, defectId=made.json()["id"])

    # A later attempt replaces the failure. The draft cannot be confirmed and the old result cannot be reported.
    corrected = record(client, project, taylor, run["id"], entry["runCaseId"], step["stepId"],
                       status="passed", actual="Confirmation shown").json()
    newest = corrected["cases"][0]["steps"][0]
    assert newest["defect"] is None
    opened = call(client, "getDefect", headers=taylor, **ids)
    assert opened.json()["blockers"] == ["source_changed"] and not opened.json()["viewer"]["canConfirm"]
    assert call(client, "confirmDefect", expected=409, headers=write(taylor, opened.headers["etag"]), body={},
                **ids).json()["code"] == "source_changed"
    assert draft(client, project, taylor, newest["result"]["id"], 409).json()["code"] == "step_not_failed"

    # Withdrawal keeps the draft as history. A new failure can be reported again.
    withdrawn = call(client, "withdrawDefect", headers=write(taylor, opened.headers["etag"]), body={}, **ids).json()
    assert withdrawn["state"] == "withdrawn" and withdrawn["withdrawnBy"]["displayName"] == "Taylor"
    refailed = record(client, project, taylor, run["id"], entry["runCaseId"], step["stepId"],
                      status="failed", actual="Timed out again").json()
    second = draft(client, project, taylor, refailed["cases"][0]["steps"][0]["result"]["id"]).json()
    assert second["code"] == "BUG-2"
    assert draft(client, project, taylor, result["id"], 409).json()["code"] == "source_changed"
    every = call(client, "listDefects", projectId=project, headers=reader).json()
    assert sorted(item["state"] for item in every["items"]) == ["draft", "withdrawn"]

    # A new baseline makes the failure historical, so the draft cannot be confirmed.
    new_baseline(client, project, author, reviewer)
    ids = dict(projectId=project, defectId=second["id"])
    opened = call(client, "getDefect", headers=taylor, **ids)
    assert "baseline_superseded" in opened.json()["blockers"]
    body = {key: second[key] for key in ("summary", "reproduction", "expected", "actual")}
    edited = call(client, "replaceDefect", headers=write(taylor, opened.headers["etag"]),
                  body={**body, "severity": "major", "priority": "high"}, **ids)
    assert call(client, "confirmDefect", expected=409, headers=write(taylor, edited.headers["etag"]), body={},
                **ids).json()["code"] == "baseline_superseded"


def test_defects_are_project_scoped(client, db, review_data, make_user):
    project, reader, _, _, _, _, _, result, taylor, _ = failed_run(client, db, review_data, make_user)
    defect = draft(client, project, taylor, result["id"]).json()
    make_user("Sam")
    stranger = bearer(client, "Sam")
    call(client, "getDefect", expected=404, projectId=project, defectId=defect["id"], headers=stranger)
    call(client, "listDefects", expected=404, projectId=project, headers=stranger)
    incomplete = call(client, "getDefect", projectId=project, defectId=defect["id"], headers=taylor)
    assert incomplete.json()["missing"] == ["severity", "priority"]
    assert call(client, "confirmDefect", expected=422, headers=write(taylor, incomplete.headers["etag"]), body={},
                projectId=project, defectId=defect["id"]).json()["code"] == "defect_incomplete"


def test_receipt_stays_bound_to_failed_attempt(client, db, review_data, make_user):
    project, _, _, _, run, _, _, result, tester, _ = failed_run(client, db, review_data, make_user)
    path = url(project, "runs", run["id"])
    current = client.get(path, headers=tester)
    attached = client.post(path + "/artifacts", headers=write(tester, current.headers["etag"]),
                           json={"resultId": result["id"], "status": "failed"})
    assert attached.status_code == 200
    assert draft(client, project, tester, result["id"]).json()["evidence"] == "verified"
