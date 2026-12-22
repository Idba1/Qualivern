"""M04.06 and M05. Synthetic project members and immutable validation snapshots."""

from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app import validations, verifier
from app.models import CaseAssessment, CaseDecision, CaseReview, Membership, User
from tests.test_cases import approved, generate
from tests.test_m01_contract import call
from tests.test_requirements import STORY, url
from tests.test_review import confirm, decide, submitted
from tests.test_validations import validate
from tests.test_workspaces import write

APPROVE = {"outcome": "approved", "reason": "Checked the source", "confirmedReason": "Checked the source"}
ASSESS = {"findingOrdinal": 3, "interpretation": "No upper behavior specified",
          "evidence": "Clause 2 gives only a success condition", "reason": "Clarify the timeout"}


@pytest.fixture
def review_data(client, db, make_user):
    project, owner, author, reader, reviewer, requirement, rule = approved(client, db, make_user)
    generated = generate(client, project, author, requirement, ["boundary", "functional"], {rule: "1"}).json()
    records = {}
    for item in generated["cases"]:
        opened = client.get(url(project, "cases", item["id"]), headers=author)
        result = validate(client, project, author, item["id"], opened.json()["head"]["id"]).json()
        records[item["category"] if item["origin"] == "rule_example" else "criterion"] = (opened, result)
    return project, owner, author, reader, reviewer, records


def submit(client, project, author, result, key=None):
    return call(client, "submitCaseReview", expected=201, projectId=project, validationId=result["id"],
                headers=write(author, key=key), body={"caseVersionId": result["caseVersionId"]})


def edit(client, project, author, opened, expected=None):
    case = opened.json()
    head = case["head"]
    steps = [{"action": x["action"], "testData": x["testData"], "expected": x["assertion"]["expected"],
              "sourceClauseIds": [s["clauseId"] for s in x["assertion"]["sources"]]} for x in head["steps"]]
    if expected:
        steps[0]["expected"] = expected
    response = client.post(url(project, "cases", case["id"], "versions"), headers=write(author, opened.headers["etag"]),
                           json={"title": "Revised example", "steps": steps})
    assert response.status_code == 200, response.text
    return response.json()


def test_approval_requires_current_confirmation_and_preserves_history(client, db, review_data):
    project, _, author, reader, reviewer, records = review_data
    opened, result = records["functional"]
    key = str(uuid4())
    sent = submit(client, project, author, result, key)
    assert sent.json()["review"]["state"] == "awaiting_review"
    assert sent.json()["previous"] is None and not sent.json()["canReview"]
    assert submit(client, project, author, result, key).json() == sent.json()
    assert db.scalar(select(func.count()).select_from(CaseReview).where(CaseReview.project_id == project)) == 1
    ids = dict(projectId=project, reviewId=sent.json()["review"]["id"])
    queue = call(client, "listCaseReviews", projectId=project, headers=reviewer).json()
    assert queue["total"] == 1 and queue["items"] == [sent.json()["review"]]
    detail = call(client, "getCaseReview", headers=reviewer, **ids)
    assert detail.json()["canApprove"]
    assert detail.json()["validation"] == result
    for who in (reader, author):
        call(client, "decideCaseReview", expected=403, headers=write(who, detail.headers["etag"]), body=APPROVE, **ids)
    call(client, "decideCaseReview", expected=428, headers=write(reviewer), body=APPROVE, **ids)
    for body in ({"outcome": "returned", "reason": " "}, {**APPROVE, "reason": "Changed"},
                 {"outcome": "approved", "reason": "Not confirmed"}):
        call(client, "decideCaseReview", expected=422, headers=write(reviewer, detail.headers["etag"]), body=body, **ids)
    headers = write(reviewer, detail.headers["etag"])
    decision = call(client, "decideCaseReview", headers=headers, body=APPROVE, **ids)
    assert decision.json()["review"]["decision"]["reviewerName"] == "Jamie"
    assert not decision.json()["canApprove"]
    assert call(client, "decideCaseReview", headers=headers, body=APPROVE, **ids).json() == decision.json()
    assert db.scalar(select(func.count()).select_from(CaseDecision).where(CaseDecision.project_id == project)) == 1
    call(client, "decideCaseReview", expected=412, headers=write(reviewer, detail.headers["etag"]), body=APPROVE, **ids)
    assert client.get(url(project, "reviews"), headers=reviewer).json()["total"] == 0
    library = url(project, "cases") + "?approvedOnly=true"
    assert [item["id"] for item in client.get(library, headers=reader).json()["items"]] == [result["caseId"]]
    case = call(client, "getCase", projectId=project, caseId=result["caseId"], headers=reader).json()
    assert case["reviewState"] == "approved"
    successor = edit(client, project, author, opened)
    assert successor["reviewState"] == "draft" and not successor["reviews"][0]["current"]
    assert successor["reviews"][0]["decision"]["reason"] == APPROVE["reason"]
    assert client.get(library, headers=reader).json()["items"] == []
    assert not call(client, "decideCaseReview", headers=headers, body=APPROVE, **ids).json()["review"]["current"]
    fresh = validate(client, project, author, result["caseId"], successor["head"]["id"]).json()
    next_review = submit(client, project, author, fresh).json()
    assert next_review["previous"] == opened.json()["head"]
    assert next_review["proposed"] == successor["head"]


def test_held_assessment_never_overwrites_findings_or_waives_review(client, db, review_data):
    project, _, author, _, reviewer, records = review_data
    _, result = records["boundary"]
    sent = submit(client, project, author, result)
    ids = dict(projectId=project, reviewId=sent.json()["review"]["id"])
    tag = sent.headers["etag"]
    for body in ({**ASSESS, "findingOrdinal": 1}, {**ASSESS, "findingOrdinal": 99}):
        call(client, "assessCaseFinding", expected=409, headers=write(reviewer, tag), body=body, **ids)
    assessed = call(client, "assessCaseFinding", headers=write(reviewer, tag), body=ASSESS, **ids)
    body = assessed.json()
    assert body["validation"] == result
    assert body["assessments"][0]["reviewerName"] == "Jamie"
    assert body["assessments"][0]["evidence"] == ASSESS["evidence"]
    assert body["canReview"] and not body["canApprove"]
    assert db.scalar(select(func.count()).select_from(CaseAssessment).where(CaseAssessment.project_id == project)) == 1
    call(client, "decideCaseReview", expected=412, headers=write(reviewer, tag), body=APPROVE, **ids)
    tag = assessed.headers["etag"]
    call(client, "decideCaseReview", expected=409, headers=write(reviewer, tag), body=APPROVE, **ids)
    call(client, "assessCaseFinding", expected=409, headers=write(reviewer, tag), body=ASSESS, **ids)
    returned = call(client, "decideCaseReview", headers=write(reviewer, tag),
                    body={"outcome": "returned", "reason": "Clarify timeout"}, **ids)
    assert returned.json()["review"]["state"] == "returned"
    call(client, "decideCaseReview", expected=409, headers=write(reviewer, returned.headers["etag"]),
         body={"outcome": "rejected", "reason": "Too late"}, **ids)


def test_queue_count_filters_and_independence_after_role_change(client, db, review_data):
    project, owner, author, reader, reviewer, records = review_data
    for _, attempt in records.values():
        submit(client, project, author, attempt)
    path = url(project, "reviews")
    for who in (owner, reader, author):
        assert client.get(path, headers=who).status_code == 403
    first = client.get(path + "?outcome=clear&limit=1", headers=reviewer).json()
    assert first["total"] == 2 and len(first["items"]) == 1
    second = client.get(path, params={"outcome": "clear", "limit": 1, "cursor": first["nextCursor"]},
                        headers=reviewer).json()
    assert second["total"] == 2 and second["nextCursor"] is None
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert client.get(path + "?q=boundary", headers=reviewer).json()["total"] == 1
    assert client.get(path + "?q=missing", headers=reviewer).json()["total"] == 0
    assert client.get(path + "?outcome=held", headers=reviewer).json()["total"] == 1
    member = db.scalar(select(Membership.id).join(User).where(User.display_name == "Avery"))
    access = url(project, "memberships", str(member))
    changed = client.put(access, headers=write(owner, client.get(access, headers=owner).headers["etag"]),
                         json={"roles": ["member", "independent_reviewer"], "state": "active"})
    assert changed.status_code == 200
    assert client.get(path, headers=author).json() == {"items": [], "total": 0, "nextCursor": None}
    review = path + "/" + first["items"][0]["id"]
    detail = client.get(review, headers=author)
    assert not detail.json()["canReview"]
    denied = client.post(review + "/decisions", headers=write(author, detail.headers["etag"]), json=APPROVE)
    assert (denied.status_code, denied.json()["code"]) == (403, "self_review")
    assert client.get(url(str(uuid4()), "reviews", first["items"][0]["id"]), headers=reviewer).status_code == 404


def test_blocked_superseded_duplicate_and_archived_submissions_are_refused(client, review_data):
    project, _, author, reader, reviewer, records = review_data
    opened, attempt = records["functional"]

    def send(item, who=author):
        return client.post(url(project, "validations", item["id"], "submissions"),
                           json={"caseVersionId": item["caseVersionId"]}, headers=write(who))

    assert send(attempt, reader).status_code == 403
    assert send(attempt, reviewer).status_code == 403
    changed = edit(client, project, author, opened, "Allow settlement after 9 days")
    assert send(attempt).json()["code"] == "validation_not_current"
    blocked = validate(client, project, author, attempt["caseId"], changed["head"]["id"]).json()
    assert send(blocked).json()["code"] == "validation_blocked"
    opened, attempt = records["criterion"]
    sent = submit(client, project, author, attempt)
    assert send(attempt).json()["code"] == "already_submitted"
    assert client.post(url(project, "cases", attempt["caseId"], "archives"),
                       headers=write(author, opened.headers["etag"]), json={}).status_code == 200
    assert send(attempt).json()["code"] == "case_archived"
    assert client.get(url(project, "reviews"), headers=reviewer).json()["total"] == 0
    review = url(project, "reviews", sent.json()["review"]["id"])
    assert client.post(review + "/decisions", headers=write(reviewer, sent.headers["etag"]), json=APPROVE).status_code == 412


def test_baseline_change_closes_queue_and_prevents_stale_approval(client, review_data):
    project, _, author, _, reviewer, records = review_data
    _, attempt = records["functional"]
    sent = submit(client, project, author, attempt)
    replacement = submitted(client, project, author, {**STORY, "title": "Another requirement"})
    assert confirm(client, project, reviewer, replacement.json()["head"]["frozenClauses"][1]["id"]).status_code == 201
    assert decide(client, project, reviewer, replacement).status_code == 200
    path = url(project, "reviews", sent.json()["review"]["id"])
    assert client.post(path + "/decisions", headers=write(reviewer, sent.headers["etag"]), json=APPROVE).status_code == 412
    assert not client.get(path, headers=reviewer).json()["review"]["current"]
    assert client.get(url(project, "reviews"), headers=reviewer).json()["total"] == 0
    fresh = validate(client, project, author, attempt["caseId"], attempt["caseVersionId"]).json()
    sent = submit(client, project, author, fresh)
    decision = client.post(url(project, "reviews", sent.json()["review"]["id"], "decisions"),
                           headers=write(reviewer, sent.headers["etag"]),
                           json={"outcome": "rejected", "reason": "Wrong requirement"})
    assert decision.json()["review"]["state"] == "rejected"


def test_missing_evidence_blocks_approval_even_with_a_fresh_tag(client, review_data, monkeypatch):
    project, _, author, _, reviewer, records = review_data
    sent = submit(client, project, author, records["functional"][1])
    path = url(project, "reviews", sent.json()["review"]["id"])
    original = validations._body

    def incomplete(*args):
        body = original(*args)
        body["findings"][0]["evidence"] = {}
        return body

    monkeypatch.setattr(validations, "_body", incomplete)
    detail = client.get(path, headers=reviewer)
    assert not detail.json()["evidenceComplete"] and not detail.json()["canApprove"]
    result = client.post(path + "/decisions", headers=write(reviewer, detail.headers["etag"]), json=APPROVE)
    assert result.status_code == 409 and result.json()["code"] == "approval_held"


def test_verifier_change_removes_old_approvals_and_pending_items(client, review_data, monkeypatch):
    project, _, author, reader, reviewer, records = review_data
    _, attempt = records["functional"]
    sent = submit(client, project, author, attempt)
    path = url(project, "reviews", sent.json()["review"]["id"])
    assert client.post(path + "/decisions", headers=write(reviewer, sent.headers["etag"]), json=APPROVE).status_code == 200
    submit(client, project, author, records["criterion"][1])
    monkeypatch.setattr(verifier, "METHOD", "future-rules")
    assert client.get(url(project, "reviews"), headers=reviewer).json()["total"] == 0
    assert client.get(url(project, "cases") + "?approvedOnly=true", headers=reader).json()["items"] == []
    case = client.get(url(project, "cases", attempt["caseId"]), headers=reader).json()
    assert case["reviewState"] == "draft" and not case["latestValidation"]["current"]
    assert case["reviews"][0]["state"] == "approved" and not case["reviews"][0]["current"]
