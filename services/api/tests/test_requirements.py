"""M02 requirement tests use synthetic accounts and text inside rollback-only transactions."""

import pytest
from uuid import uuid4

from sqlalchemy import func, select

from app import analysis
from app.core import POLICY
from app.models import (
    AuditEvent, MembershipRole, Receipt, RequirementClause, RequirementVersion,
)
from tests.test_workspaces import API, bearer, create, join, write


STORY = {
    "title": "Pay for an order", "kind": "story", "priority": "high",
    "body": "As a shopper, I want to pay for my order. The system shall confirm payment within 2 seconds.",
    "sourceRef": "Workshop notes 3", "criteria": ["Confirmation shows the order number"],
}
VAGUE = {**STORY, "body": "As a shopper, I want to pay quickly. The page must load fast."}


def grant(db, project_id, membership_id, role="author"):
    db.add(MembershipRole(project_id=project_id, membership_id=membership_id, role=role,
                          policy_version=POLICY))
    db.commit()


def workspace(client, db, make_user):
    """Creator administers. A separate member is the author. Another member only reads."""
    owner = bearer(client, "Morgan")
    project = create(client, owner).json()["id"]
    author = make_user("Avery")
    grant(db, project, join(db, project, author))
    reader = make_user("Riley")
    join(db, project, reader)
    return project, owner, bearer(client, "Avery"), bearer(client, "Riley")


def url(project, *parts):
    return "/".join([f"{API}/projects/{project}", *parts])


def add(client, project, headers, body=STORY):
    response = client.post(url(project, "requirements"), headers=write(headers), json=body)
    assert response.status_code == 201, response.text
    return response


def analyze(client, project, headers, version):
    response = client.post(url(project, "requirement-versions", version, "analyses"),
                           headers=write(headers), json={})
    assert response.status_code == 201, response.text
    return response


def test_rules_analysis_extracts_spans_and_never_invents_limits():
    result = analysis.analyze(VAGUE["body"])
    assert result.actors == ["shopper", "page"]
    assert [(q.kind, q.term) for q in result.questions] == [
        ("missing_limit", "quickly"), ("missing_limit", "fast")]
    assert all(clause.proposal is None for clause in result.clauses)
    for clause in result.clauses:
        assert VAGUE["body"][clause.start:clause.end] == clause.text

    result = analysis.analyze(STORY["body"], STORY["criteria"])
    formal = [c for c in result.clauses if c.mode == "formal_candidate"]
    assert [c.proposal for c in formal] == [
        {"comparator": "<=", "bound": "2", "unit": "seconds", "phrase": "within 2 seconds"}]
    assert result.clauses[-1].source == "criterion:1" and not result.questions

    unitless = analysis.analyze("The cart shall hold at most 50.")
    assert [(q.kind, q.required) for q in unitless.questions] == [("unit", True)]
    assert analysis.analyze("Login").insufficient


def test_author_creates_lists_and_revises_with_history(client, db, make_user):
    project, owner, author, reader = workspace(client, db, make_user)
    for headers in (owner, reader):
        denied = client.post(url(project, "requirements"), headers=write(headers), json=STORY)
        assert denied.status_code == 403 and denied.json()["code"] == "author_required"

    key = str(uuid4())
    first = client.post(url(project, "requirements"), headers=write(author, key=key), json=STORY)
    assert first.status_code == 201
    body = first.json()
    assert body["code"] == "REQ-1" and body["reviewState"] == "draft"
    assert body["approvedRevision"] is None and body["generationEligible"] is False
    assert body["head"]["revision"] == 1 and body["head"]["criteria"] == STORY["criteria"]
    assert first.headers["location"].endswith(f"/requirements/{body['id']}")
    replay = client.post(url(project, "requirements"), headers=write(author, key=key), json=STORY)
    assert replay.json() == body and replay.headers["etag"] == first.headers["etag"]
    assert add(client, project, author, {**STORY, "kind": "feature", "title": "Refund"}).json()["code"] == "REQ-2"

    listing = client.get(url(project, "requirements"), headers=reader).json()["items"]
    assert sorted(item["code"] for item in listing) == ["REQ-1", "REQ-2"]  # One transaction shares now().
    assert client.get(url(project, "requirements") + "?kind=feature", headers=reader).json()["items"][0]["code"] == "REQ-2"
    assert client.get(url(project, "requirements") + "?q=nothing", headers=reader).json() == {
        "items": [], "nextCursor": None}
    assert client.get(url(project, "requirements") + "?kind=bogus", headers=reader).status_code == 422
    dashboard = client.get(url(project, "dashboard"), headers=reader).json()
    assert dashboard["requirementCount"] == 2 and dashboard["qrs"] is None

    item = url(project, "requirements", body["id"])
    versions = item + "/versions"
    assert client.post(versions, headers=write(author), json=STORY).status_code == 428
    tag = client.get(item, headers=reader).headers["etag"]
    assert client.post(versions, headers=write(author, tag), json=STORY).json()["code"] == "no_change"
    blank = client.post(versions, headers=write(author, tag), json={**STORY, "title": "  "})
    assert blank.status_code == 422
    edited = client.post(versions, headers=write(author, tag), json={**STORY, "body": STORY["body"] + " Receipts are emailed."})
    assert edited.status_code == 200
    stale = client.post(versions, headers=write(author, tag), json={**STORY, "body": "Different text here."})
    assert stale.status_code == 412
    head = edited.json()["head"]
    assert head["revision"] == 2 and head["previousId"] == body["head"]["id"]
    assert [r["revision"] for r in edited.json()["revisions"]] == [2, 1]
    old = client.get(versions + "/1", headers=reader).json()
    assert old["body"] == STORY["body"] and old["contentHash"] != head["contentHash"]
    assert client.get(versions + "/9", headers=reader).status_code == 404


def test_other_projects_and_non_members_cannot_see_requirements(client, db, make_user):
    project, _, author, _ = workspace(client, db, make_user)
    requirement = add(client, project, author).json()
    outsider = make_user("Quinn", creator=True)
    other = bearer(client, "Quinn")
    assert client.get(url(project, "requirements"), headers=other).status_code == 404
    assert client.get(url(project, "requirements", requirement["id"]), headers=other).status_code == 404
    own = create(client, other, "Elsewhere").json()["id"]
    assert client.get(url(own, "requirements", requirement["id"]), headers=other).status_code == 404
    assert client.post(url(own, "requirement-versions", requirement["head"]["id"], "analyses"),
                       headers=write(other), json={}).status_code == 403
    grant(db, own, db.scalar(select(MembershipRole.membership_id).where(
        MembershipRole.project_id == own)), "author")
    assert client.post(url(own, "requirement-versions", requirement["head"]["id"], "analyses"),
                       headers=write(other), json={}).status_code == 404
    assert outsider.id


@pytest.mark.migrator_only("reads audit event details")
def test_clarification_successor_preserves_wording_and_unblocks_submission(client, db, make_user):
    project, _, author, reader = workspace(client, db, make_user)
    created = add(client, project, author, VAGUE).json()
    item = url(project, "requirements", created["id"])
    version = created["head"]["id"]

    submit = url(project, "requirement-versions", version, "submissions")
    tag = client.get(item, headers=author).headers["etag"]
    assert client.post(submit, headers=write(author, tag), json={}).json()["code"] == "analysis_required"

    analyzed = analyze(client, project, author, version)
    assert analyzed.headers["etag"] == tag  # Analysis leaves the authored text and its tag unchanged.
    questions = analyzed.json()["analysis"]["questions"]
    assert [(q["term"], q["status"], q["required"]) for q in questions] == [
        ("quickly", "open", True), ("fast", "open", True)]
    blocked = client.post(submit, headers=write(author, tag), json={})
    assert blocked.status_code == 409 and blocked.json()["code"] == "clarification_required"

    first, second = (url(project, "requirement-questions", q["id"], "clarifications") for q in questions)
    assert client.post(first, headers=write(author, tag), json={"action": "answer", "response": " "}).status_code == 422
    assert client.post(first, headers=write(reader, tag), json={"action": "defer"}).status_code == 403
    deferred = client.post(first, headers=write(author), json={"action": "defer"})
    assert deferred.status_code == 201
    assert deferred.json()["analysis"]["questions"][0]["status"] == "deferred"
    assert client.post(first, headers=write(author), json={"action": "defer"}).json()["code"] == "question_deferred"
    assert client.post(submit, headers=write(author, tag), json={}).status_code == 409

    answered = client.post(first, headers=write(author, tag), json={
        "action": "answer", "response": "Payment completes within 3 seconds.", "sourceRef": "Product owner call"})
    assert answered.status_code == 201
    head = answered.json()["head"]
    assert head["revision"] == 2 and head["body"] == VAGUE["body"]
    assert head["contentHash"] != created["head"]["contentHash"]
    tag = answered.headers["etag"]
    # The analysis stays current on the successor because its wording is unchanged.
    assert [(q["term"], q["status"]) for q in answered.json()["analysis"]["questions"]] == [
        ("quickly", "answered"), ("fast", "open")]
    # Earlier questions stay answerable while the wording is unchanged.
    answered = client.post(second, headers=write(author, tag), json={
        "action": "answer", "response": "The page loads within 1 second."})
    assert answered.status_code == 201
    head = answered.json()["head"]
    assert client.post(first, headers=write(author, answered.headers["etag"]),
                       json={"action": "answer", "response": "Again"}).status_code == 409

    old_submit = client.post(submit, headers=write(author, answered.headers["etag"]), json={})
    assert old_submit.status_code == 409 and old_submit.json()["code"] == "revision_not_current"
    reanalyzed = analyze(client, project, author, head["id"]).json()["analysis"]
    assert [q["status"] for q in reanalyzed["questions"]] == ["answered", "answered"]
    assert [c["response"] for c in reanalyzed["clarifications"]] == [
        "Payment completes within 3 seconds.", "The page loads within 1 second."]

    submit = url(project, "requirement-versions", head["id"], "submissions")
    submitted = client.post(submit, headers=write(author, answered.headers["etag"]), json={})
    assert submitted.status_code == 200, submitted.text
    result = submitted.json()
    assert result["reviewState"] == "awaiting_review" and result["generationEligible"] is False
    assert [c["mode"] for c in result["head"]["frozenClauses"]] == ["informal", "informal", "informal"]
    assert client.post(submit, headers=write(author, submitted.headers["etag"]), json={}).json()["code"] == "revision_submitted"

    # Frozen rows are append-only for the runtime role and ordered by exact spans.
    clauses = db.scalars(select(RequirementClause).join(RequirementVersion).where(
        RequirementVersion.id == head["id"]).order_by(RequirementClause.ordinal)).all()
    assert [(c.source, VAGUE["body"][c.span_start:c.span_end]) for c in clauses[:2]] == [
        ("body", "As a shopper, I want to pay quickly."), ("body", "The page must load fast.")]
    assert clauses[2].source == "criterion:1" and clauses[2].span_end == len(VAGUE["criteria"][0])
    assert db.scalar(select(func.count()).select_from(AuditEvent).where(
        AuditEvent.project_id == project, AuditEvent.action == "requirement.submitted")) == 1
    assert db.scalar(select(func.count()).select_from(Receipt).where(
        Receipt.route == submit)) == 1


def test_resubmitted_revision_keeps_lineage_for_unchanged_clauses(client, db, make_user):
    project, _, author, _ = workspace(client, db, make_user)
    created = add(client, project, author).json()
    item = url(project, "requirements", created["id"])
    analyze(client, project, author, created["head"]["id"])
    tag = client.get(item, headers=author).headers["etag"]
    first = client.post(url(project, "requirement-versions", created["head"]["id"], "submissions"),
                        headers=write(author, tag), json={})
    assert first.status_code == 200
    frozen = first.json()["head"]["frozenClauses"]
    assert [c["mode"] for c in frozen] == ["informal", "formal_candidate", "informal"]
    assert frozen[1]["proposal"]["comparator"] == "<="

    changed = {**STORY, "body": "As a shopper, I want to pay for my order. The system shall confirm payment within 5 seconds."}
    revised = client.post(item + "/versions", headers=write(author, first.headers["etag"]), json=changed).json()
    assert revised["reviewState"] == "draft" and revised["revisions"][1]["state"] == "submitted"
    analyze(client, project, author, revised["head"]["id"])
    second = client.post(url(project, "requirement-versions", revised["head"]["id"], "submissions"),
                         headers=write(author, client.get(item, headers=author).headers["etag"]), json={})
    later = second.json()["head"]["frozenClauses"]
    assert later[0]["lineageId"] == frozen[0]["lineageId"]
    assert later[1]["lineageId"] != frozen[1]["lineageId"]
    assert later[2]["lineageId"] == frozen[2]["lineageId"]


def test_removing_author_role_blocks_writes(client, db, make_user):
    project, _, author, reader = workspace(client, db, make_user)
    created = add(client, project, author).json()
    role = db.scalar(select(MembershipRole).where(MembershipRole.project_id == project,
                                                  MembershipRole.role == "author"))
    role.ended_at = func.now()
    db.commit()
    denied = client.post(url(project, "requirement-versions", created["head"]["id"], "analyses"),
                         headers=write(author), json={})
    assert denied.status_code == 403
    assert client.get(url(project, "requirements", created["id"]), headers=author).status_code == 200
    assert reader
