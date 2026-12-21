"""FR-M02.06 and FR-M02.07: independent rule decisions and baseline approval.

D2 (owner, 20 December 2026): authors cannot approve, and administrators assign independent
reviewers. Synthetic accounts only, inside rollback-only transactions.
"""

import pytest
from uuid import uuid4

from sqlalchemy import select

from app.models import AuditEvent, Baseline, BaselineItem, RuleDecision
from tests.test_requirements import STORY, VAGUE, add, analyze, grant, url, workspace
from tests.test_workspaces import bearer, join, write


def reviewed(client, db, make_user):
    """Workspace with an author, a read-only member and an independent reviewer (Jamie)."""
    project, owner, author, reader = workspace(client, db, make_user)
    grant(db, project, join(db, project, make_user("Jamie")), "independent_reviewer")
    return project, owner, author, reader, bearer(client, "Jamie")


def submitted(client, project, author, body=STORY):
    created = add(client, project, author, body)
    head = created.json()["head"]["id"]
    analyze(client, project, author, head)
    tag = client.get(url(project, "requirements", created.json()["id"]), headers=author).headers["etag"]
    result = client.post(url(project, "requirement-versions", head, "submissions"),
                         headers=write(author, tag), json={})
    assert result.status_code == 200, result.text
    return result


def confirm(client, project, headers, clause, **override):
    body = {"decision": "confirmed", "condition": "When payment is submitted", "comparator": "<=",
            "threshold": "2", "unit": "seconds", "consequence": "Show the confirmation", **override}
    return client.post(url(project, "requirement-clauses", clause, "rule-decisions"),
                       headers=write(headers), json=body)


def decide(client, project, headers, result, outcome="approve", reason="Matches the workshop notes."):
    head = result.json()["head"]["id"]
    return client.post(url(project, "requirement-versions", head, "decisions"),
                       headers=write(headers, result.headers["etag"]), json={"outcome": outcome, "reason": reason})


@pytest.mark.migrator_only("reads audit event details")
def test_authors_admins_and_plain_members_cannot_decide(client, db, make_user):
    project, owner, author, reader, reviewer = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    clause = result.json()["head"]["frozenClauses"][1]["id"]
    for headers, code in ((author, "reviewer_required"), (owner, "reviewer_required"),
                          (reader, "reviewer_required")):
        denied = decide(client, project, headers, result)
        assert (denied.status_code, denied.json()["code"]) == (403, code)
        assert confirm(client, project, headers, clause).json()["code"] == code
    assert db.scalar(select(AuditEvent.id).where(AuditEvent.reason_code == "reviewer_required"))
    viewer = client.get(url(project, "requirements", result.json()["id"]), headers=reviewer).json()["viewer"]
    assert viewer == {"author": False, "reviewer": True, "independent": True}

    # The reviewer's role does not reach other projects.
    assert client.post(url(str(uuid4()), "requirement-versions", result.json()["head"]["id"], "decisions"),
                       headers=write(reviewer, result.headers["etag"]),
                       json={"outcome": "approve", "reason": "x"}).status_code == 404


def test_former_author_reassigned_as_reviewer_stays_ineligible(client, db, make_user):
    project, owner, author, _, _ = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    members = client.get(url(project, "memberships"), headers=owner).json()["items"]
    avery = next(item for item in members if item["displayName"] == "Avery")
    path = url(project, "memberships", avery["id"])
    tag = client.get(path, headers=owner).headers["etag"]
    changed = client.put(path, headers=write(owner, tag),
                         json={"roles": ["member", "independent_reviewer"], "state": "active"})
    assert changed.status_code == 200
    denied = decide(client, project, author, result)
    assert (denied.status_code, denied.json()["code"]) == (403, "self_review")
    body = client.get(url(project, "requirements", result.json()["id"]), headers=author).json()
    assert body["viewer"] == {"author": False, "reviewer": True, "independent": False}


def test_rule_mapping_must_be_complete_and_sourced(client, db, make_user):
    project, _, author, _, reviewer = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    clauses = result.json()["head"]["frozenClauses"]
    assert [c["mode"] for c in clauses] == ["informal", "formal_candidate", "informal"]
    formal = clauses[1]["id"]

    incomplete = confirm(client, project, reviewer, formal, unit=None, consequence=" ")
    assert incomplete.status_code == 422 and {e["pointer"] for e in incomplete.json()["errors"]} == {
        "/unit", "/consequence"}
    invented = confirm(client, project, reviewer, formal, threshold="3")
    assert (invented.status_code, invented.json()["code"]) == (422, "threshold_not_in_source")
    mixed = client.post(url(project, "requirement-clauses", clauses[0]["id"], "rule-decisions"),
                        headers=write(reviewer), json={"decision": "informal", "threshold": "2"})
    assert mixed.json()["code"] == "informal_has_mapping"

    approved_early = decide(client, project, reviewer, result)
    assert approved_early.status_code == 409 and approved_early.json()["code"] == "rule_decisions_required"
    assert approved_early.json()["errors"] == [{"pointer": "/clauses/2", "code": "undecided"}]

    confirmed = confirm(client, project, reviewer, formal, threshold="2.0")
    assert confirmed.status_code == 201, confirmed.text
    assert confirmed.headers["etag"] == result.headers["etag"]
    rule = confirmed.json()["head"]["frozenClauses"][1]["ruleDecision"]
    assert (rule["decision"], rule["comparator"], rule["threshold"], rule["unit"], rule["reviewerName"]) == (
        "confirmed", "<=", "2", "seconds", "Jamie")
    again = confirm(client, project, reviewer, formal)
    assert again.json()["code"] == "rule_decided"
    informal = client.post(url(project, "requirement-clauses", clauses[0]["id"], "rule-decisions"),
                           headers=write(reviewer), json={"decision": "informal", "reason": "User story framing"})
    assert informal.status_code == 201
    assert db.scalar(select(RuleDecision.threshold).where(RuleDecision.decision == "informal")) is None


def test_clarified_limit_can_be_confirmed_on_an_informal_clause(client, db, make_user):
    project, _, author, _, reviewer = reviewed(client, db, make_user)
    created = add(client, project, author, VAGUE)
    item = url(project, "requirements", created.json()["id"])
    analyzed = analyze(client, project, author, created.json()["head"]["id"])
    tag = analyzed.headers["etag"]
    for question, answer in zip(analyzed.json()["analysis"]["questions"],
                                ["Within 3 seconds.", "Under 2 seconds on 4G."]):
        answered = client.post(url(project, "requirement-questions", question["id"], "clarifications"),
                               headers=write(author, tag), json={"action": "answer", "response": answer})
        assert answered.status_code == 201, answered.text
        tag = answered.headers["etag"]
    head = answered.json()["head"]["id"]
    result = client.post(url(project, "requirement-versions", head, "submissions"),
                         headers=write(author, tag), json={})
    assert result.status_code == 200, result.text
    fast = result.json()["head"]["frozenClauses"][1]
    assert fast["mode"] == "informal"
    ok = confirm(client, project, reviewer, fast["id"], threshold="2", comparator="<")
    assert ok.status_code == 201, ok.text
    assert confirm(client, project, reviewer, result.json()["head"]["frozenClauses"][0]["id"],
                   threshold="5").json()["code"] == "threshold_not_in_source"
    assert client.get(item, headers=reviewer).json()["approvedRevision"] is None


def test_approval_pins_baseline_and_successor_replaces_it_atomically(client, db, make_user):
    project, _, author, reader, reviewer = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    requirement = result.json()["id"]
    item = url(project, "requirements", requirement)
    formal = result.json()["head"]["frozenClauses"][1]["id"]
    assert confirm(client, project, reviewer, formal).status_code == 201

    stale = client.post(url(project, "requirement-versions", result.json()["head"]["id"], "decisions"),
                        headers=write(reviewer, '"stale"'), json={"outcome": "approve", "reason": "Fine"})
    assert stale.status_code == 412
    blank = decide(client, project, reviewer, result, reason="   ")
    assert blank.status_code == 422
    approved = decide(client, project, reviewer, result)
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert (body["reviewState"], body["approvedRevision"], body["generationEligible"]) == ("approved", 1, True)
    assert body["head"]["decision"]["outcome"] == "approved"
    assert body["head"]["decision"]["reviewerName"] == "Jamie" and body["head"]["decision"]["replacedRevision"] is None
    assert decide(client, project, reviewer, approved).json()["code"] == "revision_not_submitted"
    first = db.scalar(select(Baseline).where(Baseline.project_id == project))
    assert first.sequence_no == 1 and first.superseded_at is None

    # A second requirement joins the next baseline. The first stays pinned.
    other = submitted(client, project, author, {**STORY, "title": "Refund", "body": "The clerk shall refund the order to the original card."})
    assert decide(client, project, reviewer, other).status_code == 200

    # A pending edit never replaces the approved revision.
    revised = client.post(f"{item}/versions", headers=write(author, approved.headers["etag"]),
                          json={**STORY, "priority": "low"})
    assert revised.status_code == 200, revised.text
    assert (revised.json()["reviewState"], revised.json()["approvedRevision"]) == ("draft", 1)
    assert client.get(item, headers=reader).json()["approvedRevision"] == 1

    head = revised.json()["head"]["id"]
    analyze(client, project, author, head)
    submitted_again = client.post(url(project, "requirement-versions", head, "submissions"),
                                  headers=write(author, revised.headers["etag"]), json={})
    formal = submitted_again.json()["head"]["frozenClauses"][1]["id"]
    assert confirm(client, project, reviewer, formal).status_code == 201
    second = decide(client, project, reviewer, submitted_again, reason="Priority change accepted.")
    assert second.status_code == 200, second.text
    assert second.json()["approvedRevision"] == 2
    assert second.json()["head"]["decision"]["replacedRevision"] == 1

    db.expire_all()
    baselines = db.scalars(select(Baseline).where(Baseline.project_id == project)
                           .order_by(Baseline.sequence_no)).all()
    assert [b.sequence_no for b in baselines] == [1, 2, 3]
    assert [b.superseded_at is None for b in baselines] == [False, False, True]
    pinned = db.scalars(select(BaselineItem).where(BaselineItem.baseline_id == baselines[-1].id)).all()
    assert len(pinned) == 2
    assert client.get(url(project, "requirements") + "?state=approved", headers=reader).json()["items"][0][
        "code"] in {"REQ-1", "REQ-2"}


def test_return_and_reject_need_reason_and_successor(client, db, make_user):
    project, _, author, _, reviewer = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    returned = decide(client, project, reviewer, result, "return", "State who receives the confirmation.")
    assert returned.status_code == 200, returned.text
    assert (returned.json()["reviewState"], returned.json()["approvedRevision"]) == ("returned", None)
    head = returned.json()["head"]["id"]
    resubmit = client.post(url(project, "requirement-versions", head, "submissions"),
                           headers=write(author, returned.headers["etag"]), json={})
    assert resubmit.json()["code"] == "revision_submitted"
    assert confirm(client, project, reviewer, returned.json()["head"]["frozenClauses"][1]["id"]).json()[
        "code"] == "revision_not_submitted"
    assert not db.scalar(select(Baseline.id).where(Baseline.project_id == project))

    other = submitted(client, project, author, {**STORY, "title": "Other"})
    rejected = decide(client, project, reviewer, other, "reject", "Duplicate of REQ-1.")
    assert rejected.json()["reviewState"] == "rejected"
    assert rejected.json()["head"]["decision"]["reason"] == "Duplicate of REQ-1."
