"""M12 regression selection, manual regression runs and baseline comparison.

Uses the M06 refund fixture (V1 then V2 of one requirement) plus an unchanged second requirement.
Synthetic data, rollback only.
"""

from tests.test_cases import generate
from tests.test_impact import V1, V2, approve as approve_requirement, refund_cases
from tests.test_m01_contract import call
from tests.test_requirements import url
from tests.test_review import reviewed, submitted
from tests.test_runs import add_tester, create, record
from tests.test_trace import approve as approve_case
from tests.test_validations import validate
from tests.test_workspaces import bearer, write

PARTIAL = {**V1, "title": "Partial refunds", "body": "The system shall approve refunds of at most 2000 BDT.",
           "criteria": ["The receipt shows the partial amount"]}


def revise(client, project, author, requirement_id, body):
    tag = client.get(url(project, "requirements", requirement_id), headers=author).headers["etag"]
    draft = client.post(url(project, "requirements", requirement_id, "versions"), headers=write(author, tag), json=body)
    assert draft.status_code == 200, draft.text
    head = draft.json()["head"]["id"]
    client.post(url(project, "requirement-versions", head, "analyses"), headers=write(author), json={})
    tag = client.get(url(project, "requirements", requirement_id), headers=author).headers["etag"]
    sent = client.post(url(project, "requirement-versions", head, "submissions"), headers=write(author, tag), json={})
    assert sent.status_code == 200, sent.text
    return sent


def approved_case(client, project, author, reviewer, case_id):
    head = client.get(url(project, "cases", case_id), headers=author).json()["head"]["id"]
    approve_case(client, project, author, reviewer, validate(client, project, author, case_id, head).json())
    return head


def finish(client, project, headers, run, failing=()):
    entry = run["cases"][0]
    for step in entry["steps"]:
        failed = step["ordinal"] in failing
        record(client, project, headers, run["id"], entry["runCaseId"], step["stepId"],
               status="failed" if failed else "passed", actual="Receipt missing" if failed else "As expected")
    opened = call(client, "getRun", projectId=project, runId=run["id"], headers=headers)
    return call(client, "completeRun", projectId=project, runId=run["id"], body={},
                headers=write(headers, opened.headers["etag"])).json()


def setup(client, db, make_user):
    """REQ-1 receipt case TC-2 passes on the old baseline. V2 changes REQ-1 only. REQ-2 stays unchanged."""
    project, owner, author, reader, reviewer = reviewed(client, db, make_user)
    first, rule = approve_requirement(client, project, author, reviewer, submitted(client, project, author, V1), "5000")
    codes = refund_cases(client, project, author, first, rule)
    second, second_rule = approve_requirement(client, project, author, reviewer,
                                              submitted(client, project, author, PARTIAL), "2000")
    made = generate(client, project, author, second, ["functional"], {second_rule: "1"}).json()["cases"]
    other = next(item["id"] for item in made if item["category"] == "functional")
    other_head = approved_case(client, project, author, reviewer, other)
    tc2 = approved_case(client, project, author, reviewer, codes["TC-2"])
    taylor, taylor_headers = add_tester(client, db, project, make_user)
    casey, casey_headers = add_tester(client, db, project, make_user, "Casey")
    done = finish(client, project, casey_headers, create(client, project, taylor_headers, casey, [tc2]).json())
    assert done["outcome"] == "passed", done["totals"]

    approve_requirement(client, project, author, reviewer, revise(client, project, author, first["id"], V2), "10000")
    opened = client.get(url(project, "cases", codes["TC-2"]), headers=author)
    moved = call(client, "rebaseCase", projectId=project, caseId=codes["TC-2"],
                 headers=write(author, opened.headers["etag"]), body={"caseVersionId": opened.json()["head"]["id"]}).json()
    tc2 = approved_case(client, project, author, reviewer, codes["TC-2"])
    assert tc2 == moved["head"]["id"]
    # M05 approvals belong to one baseline, so the unchanged case is validated and approved again.
    assert approved_case(client, project, author, reviewer, other) == other_head
    return dict(project=project, author=author, reader=reader, reviewer=reviewer, codes=codes, tc2=tc2,
                other=other_head, first=first, taylor=taylor, taylor_headers=taylor_headers, casey=casey,
                casey_headers=casey_headers)


def candidates(client, project, headers):
    return call(client, "listRegressionCandidates", projectId=project, headers=headers).json()


def freeze(client, project, headers, expected=201, **body):
    return call(client, "createRegressionScope", expected=expected, projectId=project, headers=write(headers),
                body={"rationale": "Refund cap raised to 10000 BDT", **body})


def run_scope(client, s, scope, versions, expected=201):
    return call(client, "createManualRun", expected=expected, projectId=s["project"], headers=write(s["casey_headers"]),
                body={"assigneeId": s["taylor"], "caseVersionIds": versions, "scopeId": scope})


def test_reviewer_ranks_and_freezes_and_testers_run_exactly_the_scope(client, db, make_user):
    s = setup(client, db, make_user)
    project, reviewer, tc2, other = s["project"], s["reviewer"], s["tc2"], s["other"]

    # TC-2 is affected. TC-1 waits for reconciliation, so it is unresolved and never selectable.
    listed = candidates(client, project, s["reader"])
    assert listed["changedRequirements"] == 1 and not listed["viewer"]["canSelect"]
    assert [(item["caseCode"], item["rank"], item["reasons"]) for item in listed["affected"]] == [
        ("TC-2", 1, ["requirement_changed"])]
    assert [item["caseVersionId"] for item in listed["unaffected"]] == [other]
    assert [item["caseCode"] for item in listed["unresolved"]] == ["TC-1"]
    assert candidates(client, project, reviewer)["viewer"]["canSelect"]

    # Only an independent reviewer freezes. Additions and exclusions need reasons. Nothing is left out.
    for headers in (s["author"], s["reader"], s["taylor_headers"]):
        assert freeze(client, project, headers, 403, included=[{"caseVersionId": tc2}]).json()["code"] == "reviewer_required"
    assert freeze(client, project, reviewer, 422, included=[{"caseVersionId": tc2}],
                  excluded=[{"caseVersionId": tc2, "reason": "x"}]).json()["code"] == "duplicate_case"
    tc1 = client.get(url(project, "cases", s["codes"]["TC-1"]), headers=s["author"]).json()["head"]["id"]
    bad = freeze(client, project, reviewer, 422, included=[{"caseVersionId": tc1}, {"caseVersionId": other}],
                 excluded=[{"caseVersionId": tc2}, {"caseVersionId": other, "reason": "y"}]).json()
    assert bad["code"] == "duplicate_case"
    bad = freeze(client, project, reviewer, 422, included=[{"caseVersionId": tc1}, {"caseVersionId": other}],
                 excluded=[{"caseVersionId": tc2}]).json()
    assert bad["code"] == "invalid_selection"
    assert sorted(error["code"] for error in bad["errors"]) == ["not_approved", "reason_required", "reason_required"]
    assert freeze(client, project, reviewer, 422, included=[{"caseVersionId": other, "reason": "Shares the receipt"}]
                  ).json()["code"] == "selection_incomplete"
    scope = freeze(client, project, reviewer, included=[
        {"caseVersionId": tc2}, {"caseVersionId": other, "reason": "Shares the receipt template"}]).json()
    assert scope["code"] == "REG-1" and scope["baseline"]["current"] and scope["scopeHash"]
    assert [(item["caseCode"], item["decision"], item["basis"], item["rank"]) for item in scope["items"]][0] == (
        "TC-2", "included", "impact", 1)
    assert scope["items"][1]["basis"] == "discretionary" and scope["items"][1]["reason"] == "Shares the receipt template"
    assert not scope["viewer"]["canRun"]
    totals = scope["comparison"]["totals"]
    assert (totals["included"], totals["observed"], totals["unobserved"], totals["passed"]) == (2, 0, 2, 0)

    # The run must list exactly the included revisions.
    assert run_scope(client, s, scope["id"], [tc2], 409).json()["code"] == "scope_mismatch"
    run = run_scope(client, s, scope["id"], [tc2, other]).json()
    assert run["scope"] == {"id": scope["id"], "code": "REG-1"}
    ids = dict(projectId=project, scopeId=scope["id"])
    assert call(client, "getRegressionScope", headers=s["casey_headers"], **ids).json()["viewer"]["canRun"]

    # Taylor fails TC-2 (passed before: a regression) and leaves the other case unrecorded.
    entry = run["cases"][0] if run["cases"][0]["caseVersionId"] == tc2 else run["cases"][1]
    for step in entry["steps"]:
        record(client, project, s["taylor_headers"], run["id"], entry["runCaseId"], step["stepId"],
               status="failed", actual="Receipt missing the refund number")
    opened = call(client, "getRun", projectId=project, runId=run["id"], headers=s["taylor_headers"])
    call(client, "completeRun", projectId=project, runId=run["id"], body={},
         headers=write(s["taylor_headers"], opened.headers["etag"]))
    compared = call(client, "getRegressionScope", headers=s["reader"], **ids).json()
    rows = {item["caseId"]: item for item in compared["comparison"]["items"]}
    affected = rows[s["codes"]["TC-2"]]
    assert (affected["previous"]["outcome"], affected["current"]["outcome"], affected["change"]) == (
        "passed", "failed", "regressed")
    added = next(item for key, item in rows.items() if key != s["codes"]["TC-2"])
    # The other case never ran before and has no passing steps now: new, and never a pass.
    assert added["change"] == "new" and added["current"]["outcome"] == "incomplete"
    totals = compared["comparison"]["totals"]
    assert (totals["regressed"], totals["failed"], totals["passed"], totals["new"]) == (1, 1, 0, 1)
    listed = call(client, "listRegressionScopes", projectId=project, headers=s["reader"]).json()["items"]
    assert [(item["code"], item["included"], item["current"]) for item in listed] == [("REG-1", 2, True)]


def test_excluded_cases_keep_reasons_and_a_newer_baseline_invalidates_the_scope(client, db, make_user):
    s = setup(client, db, make_user)
    project, reviewer = s["project"], s["reviewer"]
    scope = freeze(client, project, reviewer, included=[{"caseVersionId": s["other"], "reason": "Smoke check"}],
                   excluded=[{"caseVersionId": s["tc2"], "reason": "Covered by the release run"}]).json()
    excluded = next(item for item in scope["items"] if item["decision"] == "excluded")
    assert (excluded["basis"], excluded["rank"], excluded["reason"]) == ("impact", 1, "Covered by the release run")
    assert scope["comparison"]["totals"]["included"] == 1

    v3 = {**V2, "criteria": V2["criteria"] + ["The refund is logged"]}
    approve_requirement(client, project, s["author"], reviewer, revise(client, project, s["author"], s["first"]["id"], v3),
                        "10000")
    ids = dict(projectId=project, scopeId=scope["id"])
    stale = call(client, "getRegressionScope", headers=s["casey_headers"], **ids).json()
    assert not stale["baseline"]["current"] and not stale["viewer"]["canRun"]
    assert run_scope(client, s, scope["id"], [s["other"]], 409).json()["code"] == "scope_invalidated"
    assert call(client, "listRegressionScopes", projectId=project, headers=s["reader"]).json()["items"][0]["current"] is False


def test_strangers_see_no_candidates_or_scopes(client, db, make_user):
    s = setup(client, db, make_user)
    make_user("Sam")
    stranger = bearer(client, "Sam")
    call(client, "listRegressionCandidates", expected=404, projectId=s["project"], headers=stranger)
    call(client, "listRegressionScopes", expected=404, projectId=s["project"], headers=stranger)
