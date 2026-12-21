"""M03 rule-based generation and test case versions. Synthetic data in rollback-only transactions."""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import func, select

from app import generation
from app.models import Assertion, AssertionSource, CaseVersion, TestCase, TestStep
from tests.test_requirements import STORY, url
from tests.test_review import confirm, decide, reviewed, submitted
from tests.test_workspaces import write


def approved(client, db, make_user):
    """REQ-1 approved with the 2-second payment rule confirmed by an independent reviewer."""
    project, owner, author, reader, reviewer = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    clauses = result.json()["head"]["frozenClauses"]
    rule = clauses[1]["id"]
    assert confirm(client, project, reviewer, rule).status_code == 201
    done = decide(client, project, reviewer, result)
    assert done.status_code == 200, done.text
    return project, owner, author, reader, reviewer, done.json(), rule


def generate(client, project, headers, requirement, categories, steps=None, version=None):
    return client.post(url(project, "generations"), headers=write(headers), json={
        "requirementId": requirement["id"], "versionId": version or requirement["head"]["id"],
        "categories": categories, "steps": steps or {}})


def test_rule_examples_follow_the_srs_whole_bdt_example():
    rule = {"decision": "confirmed", "condition": "Order total entered", "comparator": "<=",
            "threshold": "5000", "unit": "BDT", "consequence": "Accept the order"}
    clause = {"id": "c1", "source": "body", "start": 0, "end": 26, "text": "Cap the order at 5000 BDT.",
              "ruleDecision": rule}
    result = generation.derive("REQ-9", 1, [clause], ["boundary", "negative", "functional"], {"c1": "1"})
    by = {case.category: case for case in result.cases}
    assert [s.input["value"] for s in by["boundary"].steps] == ["4999", "5000", "5001"]
    assert [s.predicate["holds"] for s in by["boundary"].steps] == [True, True, False]
    assert [s.input["value"] for s in by["functional"].steps] == ["4999"]
    assert [s.input["value"] for s in by["negative"].steps] == ["5001"]
    # Equality has two invalid partitions. Decimal steps keep their scale.
    rule |= {"comparator": "=", "threshold": "2.5"}
    result = generation.derive("REQ-9", 1, [clause], ["negative"], {"c1": "0.5"})
    assert [s.input["value"] for s in result.cases[0].steps] == ["2.0", "3.0"]
    # Without a step the rule is held, never guessed.
    held = generation.derive("REQ-9", 1, [clause], ["boundary"], {})
    assert (held.cases, held.skipped) == ([], [{"category": None, "clauseId": "c1", "reason": "step_required"}])


def test_generation_needs_the_approved_revision_and_an_author(client, db, make_user):
    project, owner, author, reader, reviewer, requirement, rule = approved(client, db, make_user)
    for headers in (owner, reader, reviewer):
        denied = generate(client, project, headers, requirement, ["boundary"], {rule: "1"})
        assert (denied.status_code, denied.json()["code"]) == (403, "author_required")
    # A successor draft does not replace the approved source.
    tag = client.get(url(project, "requirements", requirement["id"]), headers=author).headers["etag"]
    draft = client.post(url(project, "requirements", requirement["id"], "versions"), headers=write(author, tag),
                        json={**STORY, "body": STORY["body"] + " Receipts are emailed."})
    assert draft.status_code == 200
    stale = generate(client, project, author, requirement, ["boundary"], version=draft.json()["head"]["id"])
    assert (stale.status_code, stale.json()["code"]) == (409, "source_not_approved")
    wrong = generate(client, project, author, requirement, ["boundary"], {requirement["head"]["frozenClauses"][0]["id"]: "1"})
    assert (wrong.status_code, wrong.json()["code"]) == (422, "step_without_rule")
    assert generate(client, project, author, requirement, ["boundary", "boundary"]).status_code == 422
    assert client.post(url(str(uuid4()), "generations"), headers=write(author), json={
        "requirementId": requirement["id"], "versionId": requirement["head"]["id"],
        "categories": ["boundary"]}).status_code == 404
    ok = generate(client, project, author, requirement, ["boundary"], {rule: "1"})
    assert ok.status_code == 201, ok.text
    assert ok.json()["revision"] == requirement["head"]["revision"]


def test_generation_records_cases_provenance_citations_and_skips(client, db, make_user):
    project, _, author, reader, _, requirement, rule = approved(client, db, make_user)
    held = generate(client, project, author, requirement, ["boundary", "edge"])
    assert held.json()["cases"] == []
    assert {item["reason"] for item in held.json()["skipped"]} == {"step_required", "model_route_required"}

    created = generate(client, project, author, requirement, ["functional", "negative", "boundary", "edge"], {rule: "1"})
    assert created.status_code == 201, created.text
    body = created.json()
    assert created.headers["location"].endswith("/generations/" + body["id"])
    assert (body["route"], body["method"]) == ("rules_only", "rules-v1")
    assert body["coverage"] == {"functional": 2, "negative": 1, "boundary": 1, "edge": 0}
    assert [(c["code"], c["category"], c["origin"]) for c in body["cases"]] == [
        ("TC-1", "functional", "rule_example"), ("TC-2", "negative", "rule_example"),
        ("TC-3", "boundary", "rule_example"), ("TC-4", "functional", "criterion")]
    assert client.get(url(project, "generations", body["id"]), headers=reader).json() == body

    boundary = client.get(url(project, "cases", body["cases"][2]["id"]), headers=reader)
    case = boundary.json()
    assert case["reviewState"] == "draft" and case["generation"]["id"] == body["id"]
    assert case["head"]["sourceRevision"] == requirement["head"]["revision"]
    steps = case["head"]["steps"]
    assert [s["testData"][0]["value"] for s in steps] == ["1 seconds", "2 seconds", "3 seconds"]
    assert [s["assertion"]["predicate"]["holds"] for s in steps] == [True, True, False]
    source, = steps[0]["assertion"]["sources"]
    assert (source["clauseId"], source["kind"], source["text"]) == (
        rule, "rule", "The system shall confirm payment within 2 seconds.")
    criterion = client.get(url(project, "cases", body["cases"][3]["id"]), headers=reader).json()
    assert criterion["head"]["steps"][0]["assertion"]["expected"] == "Confirmation shows the order number"
    assert criterion["head"]["steps"][0]["testData"] == []

    # Repeating the request creates nothing new and reports each duplicate.
    again = generate(client, project, author, requirement, ["functional", "negative", "boundary"], {rule: "1"})
    assert again.status_code == 201, again.text
    assert again.json()["cases"] == []
    assert sorted(item["caseCode"] for item in again.json()["skipped"]) == ["TC-1", "TC-2", "TC-3", "TC-4"]
    dashboard = client.get(url(project, "dashboard"), headers=reader).json()
    assert (dashboard["caseCount"], dashboard["qrs"]) == (4, None)
    listed = client.get(url(project, "cases") + "?category=functional", headers=reader).json()["items"]
    assert sorted(item["code"] for item in listed) == ["TC-1", "TC-4"]


def test_editing_creates_a_successor_and_archive_keeps_history(client, db, make_user):
    project, _, author, reader, _, requirement, rule = approved(client, db, make_user)
    body = generate(client, project, author, requirement, ["boundary"], {rule: "1"}).json()
    case_id = body["cases"][0]["id"]
    opened = client.get(url(project, "cases", case_id), headers=author)
    steps = opened.json()["head"]["steps"]
    edit = {"title": "Payment confirmation timing", "priority": "high", "preconditions": "Signed-in shopper",
            "steps": [{"action": s["action"], "testData": s["testData"], "expected": s["assertion"]["expected"],
                       "sourceClauseIds": [rule]} for s in steps]}
    edit["steps"][2]["expected"] = "Payment is flagged as slow."
    path = url(project, "cases", case_id, "versions")
    assert client.post(path, headers=write(reader, opened.headers["etag"]), json=edit).status_code == 403
    assert client.post(path, headers=write(author), json=edit).status_code == 428
    bad = {**edit, "steps": [{**edit["steps"][0], "sourceClauseIds": [str(uuid4())]}]}
    assert client.post(path, headers=write(author, opened.headers["etag"]), json=bad).json()["code"] == "invalid_source"
    revised = client.post(path, headers=write(author, opened.headers["etag"]), json=edit)
    assert revised.status_code == 200, revised.text
    head = revised.json()["head"]
    assert (head["revision"], head["origin"], head["priority"]) == (2, "edited", "high")
    # Unchanged steps keep their structured rule input. The edited expectation loses it.
    assert [s["assertion"]["predicate"] is not None for s in head["steps"]] == [True, True, False]
    assert head["steps"][0]["assertion"]["sources"][0]["kind"] == "rule"
    stale = client.post(path, headers=write(author, opened.headers["etag"]), json=edit)
    assert stale.status_code == 412
    same = client.post(path, headers=write(author, revised.headers["etag"]), json=edit)
    assert same.json()["code"] == "no_change"
    original = db.scalar(select(CaseVersion).where(CaseVersion.case_id == case_id, CaseVersion.revision == 1))
    assert original.origin == "rule_example" and original.priority is None

    archive = url(project, "cases", case_id, "archives")
    archived = client.post(archive, headers=write(author, revised.headers["etag"]), json={})
    assert archived.status_code == 200 and archived.json()["archivedAt"]
    assert client.get(url(project, "cases"), headers=reader).json()["items"] == []
    assert [i["code"] for i in client.get(url(project, "cases") + "?archived=true", headers=reader).json()["items"]] == ["TC-1"]
    assert client.post(path, headers=write(author, archived.headers["etag"]), json=edit).json()["code"] == "case_archived"
    assert client.post(archive, headers=write(author, archived.headers["etag"]), json={}).json()["code"] == "case_archived"
    kept = db.scalar(select(func.count()).select_from(AssertionSource).join(Assertion).join(TestStep).join(
        CaseVersion).where(CaseVersion.case_id == case_id))
    assert kept == 6
    assert db.get(TestCase, case_id).archived_at is not None
    assert client.get(url(project, "dashboard"), headers=reader).json()["caseCount"] == 0
    assert client.get(url(str(uuid4()), "cases", case_id), headers=author).status_code == 404
