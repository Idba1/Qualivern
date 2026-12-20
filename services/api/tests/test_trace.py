"""M06 trace matrix and disabled export. Synthetic data in rollback-only transactions."""

from tests.test_case_reviews import APPROVE, review_data, submit  # noqa: F401 (fixture)
from tests.test_m01_contract import call
from tests.test_requirements import STORY, url
from tests.test_review import confirm, decide
from tests.test_workspaces import bearer, write


def trace(client, project, headers, **query):
    return call(client, "getTrace", projectId=project, headers=headers, query=query or None).json()


def approve(client, project, author, reviewer, result):
    ids = dict(projectId=project, reviewId=submit(client, project, author, result).json()["review"]["id"])
    detail = call(client, "getCaseReview", headers=reviewer, **ids)
    call(client, "decideCaseReview", headers=write(reviewer, detail.headers["etag"]), body=APPROVE, **ids)


def test_trace_links_clauses_cases_and_keeps_states_distinct(client, db, review_data):
    project, _, author, reader, reviewer, records = review_data
    approve(client, project, author, reviewer, records["functional"][1])
    body = trace(client, project, reader)
    assert body["baseline"]["current"] and body["export"]["status"] == "disabled"
    entry, = body["requirements"]
    states = {case["code"]: (case["state"], case["reason"]) for case in entry["cases"]}
    assert states == {"TC-1": ("approved", "independent_approval"), "TC-2": ("pending", "validated_held"),
                      "TC-3": ("pending", "validated_clear")}
    clauses = {clause["ordinal"]: clause for clause in entry["clauses"]}
    assert not clauses[1]["covered"] and clauses[1]["cases"] == []
    assert sorted(link["caseCode"] for link in clauses[2]["cases"]) == ["TC-1", "TC-2"]
    assert body["totals"] == {"requirements": 1, "clauses": 3, "uncovered": 1, "cases": 3, "unresolved": 0,
                              "approved": 1, "blocked": 0, "stale": 0, "pending": 2}
    assert trace(client, project, reader, state="approved")["totals"]["cases"] == 3
    assert trace(client, project, reader, state="stale")["requirements"] == []

    # Editing a validated case makes its attempt outdated. It is pending, never still "held" or "clear".
    case_id = next(case["id"] for case in entry["cases"] if case["code"] == "TC-3")
    opened = client.get(url(project, "cases", case_id), headers=author)
    steps = [{"action": s["action"], "testData": s["testData"], "expected": s["assertion"]["expected"],
              "sourceClauseIds": [x["clauseId"] for x in s["assertion"]["sources"]]} for s in opened.json()["head"]["steps"]]
    edited = client.post(url(project, "cases", case_id, "versions"), headers=write(author, opened.headers["etag"]),
                         json={"title": "Renamed case", "priority": None, "preconditions": None, "steps": steps})
    assert edited.status_code == 200, edited.text
    after = {case["code"]: (case["state"], case["reason"]) for case in trace(client, project, reader)["requirements"][0]["cases"]}
    assert after["TC-3"] == ("pending", "validation_outdated")


def test_a_new_baseline_makes_cases_stale_and_old_approval_historical(client, db, review_data):
    project, _, author, reader, reviewer, records = review_data
    approve(client, project, author, reviewer, records["functional"][1])
    first = trace(client, project, reader)["baseline"]["id"]
    requirement = client.get(url(project, "requirements"), headers=author).json()["items"][0]["id"]
    tag = client.get(url(project, "requirements", requirement), headers=author).headers["etag"]
    draft = client.post(url(project, "requirements", requirement, "versions"), headers=write(author, tag),
                        json={**STORY, "body": STORY["body"] + " Receipts are emailed."}).json()
    client.post(url(project, "requirement-versions", draft["head"]["id"], "analyses"), headers=write(author), json={})
    tag = client.get(url(project, "requirements", requirement), headers=author).headers["etag"]
    sent = client.post(url(project, "requirement-versions", draft["head"]["id"], "submissions"),
                       headers=write(author, tag), json={})
    assert confirm(client, project, reviewer, sent.json()["head"]["frozenClauses"][1]["id"]).status_code == 201
    assert decide(client, project, reviewer, client.get(url(project, "requirements", requirement),
                                                        headers=author)).status_code == 200

    body = trace(client, project, reader)
    entry, = body["requirements"]
    assert {(case["state"], case["reason"]) for case in entry["cases"]} == {("stale", "source_not_in_baseline")}
    # Unchanged wording still links through lineage, but stale cases never count as coverage.
    clauses = {clause["ordinal"]: clause for clause in entry["clauses"]}
    assert sorted(link["caseCode"] for link in clauses[2]["cases"]) == ["TC-1", "TC-2"]
    assert not any(clause["covered"] for clause in entry["clauses"])
    assert body["totals"]["stale"] == 3 and body["totals"]["approved"] == 0
    assert body["totals"]["uncovered"] == len(entry["clauses"]) and entry["unresolved"] == []
    # The superseded baseline stays readable as history, without current approval.
    old = trace(client, project, reader, baselineId=first)
    assert not old["baseline"]["current"] and old["totals"]["approved"] == 0
    assert [item["current"] for item in old["baselines"]] == [True, False]


def test_trace_is_member_only_and_export_is_denied(client, db, review_data, make_user):
    project, owner, author, reader, *_ = review_data
    make_user("Quinn")
    call(client, "getTrace", expected=404, projectId=project, headers=bearer(client, "Quinn"))
    call(client, "getTrace", expected=404, projectId=project, headers=reader,
         query={"baselineId": "00000000-0000-4000-8000-000000000000"})
    for headers in (owner, author, reader):
        denied = call(client, "exportTrace", expected=403, projectId=project, headers=write(headers), body={})
        assert denied.json()["code"] == "export_disabled"
