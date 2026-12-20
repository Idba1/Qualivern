"""M05. Project reviewers share a queue. All evidence and human decisions are append-only."""

from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import and_, select

from app import cases, validations, verifier
from app.auth import Db, current_user
from app.core import POLICY, Problem
from app.models import (
    Baseline, BaselineItem, CaseAssessment, CaseDecision, CaseReview, CaseVersion, Generation,
    TestCase, User, Validation, ValidationFinding,
)
from app.protocol import Page, Write, check_version, digest, tag
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    caseVersionId: UUID


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    findingOrdinal: int = Field(gt=0, strict=True)
    interpretation: Text
    evidence: Text
    reason: Text


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["approved", "returned", "rejected"]
    reason: Text
    confirmedReason: Text | None = None


class ReviewPage(Page):
    outcome: Literal["clear", "held"] | None = None


# Case version increments once per edit, and once on archive. M02 supersedes the
# baseline in the same transaction as approval. No state needs copying to cases.
def _current():
    return and_(
        TestCase.archived_at.is_(None), TestCase.version == CaseVersion.revision,
        Baseline.superseded_at.is_(None), BaselineItem.requirement_version_id == CaseVersion.source_version_id,
        Validation.method == verifier.METHOD, Validation.outcome.in_(("clear", "held")),
    )


def _records(project_id):
    return (select(CaseReview, Validation, TestCase, CaseVersion, CaseDecision, _current())
            .join_from(CaseReview, Validation, Validation.id == CaseReview.validation_id)
            .join(TestCase, TestCase.id == Validation.case_id)
            .join(CaseVersion, CaseVersion.id == Validation.case_version_id)
            .join(Baseline, Baseline.id == Validation.baseline_id)
            .join(BaselineItem, (BaselineItem.baseline_id == Baseline.id)
                  & (BaselineItem.requirement_id == TestCase.requirement_id))
            .outerjoin(CaseDecision, CaseDecision.review_id == CaseReview.id)
            .where(CaseReview.project_id == project_id, TestCase.project_id == project_id))


def approved_versions(project_id):
    return (_records(project_id).where(
        _current(), Validation.outcome == "clear", CaseDecision.outcome == "approved",
        CaseDecision.snapshot_hash == CaseReview.snapshot_hash,
    ).with_only_columns(Validation.case_version_id, maintain_column_froms=True))


def _independent(member):
    # Authorship survives role changes. Apply this same exclusion before counting or writing.
    edited = select(CaseVersion.case_id).where(CaseVersion.editor_id == member.id).correlate(None)
    requested = select(Validation.case_id).where(Validation.requested_by == member.id).correlate(None)
    submitted = (select(Validation.case_id).join(CaseReview, CaseReview.validation_id == Validation.id)
                 .where(CaseReview.submitted_by == member.id).correlate(None))
    return and_(TestCase.created_by != member.user_id, TestCase.id.not_in(edited),
                TestCase.id.not_in(requested), TestCase.id.not_in(submitted))


def _reviewer(roles):
    return "independent_reviewer" in roles and "author" not in roles


def _summaries(db, rows):
    people = {review.submitted_by for review, *_ in rows}
    people.update(decision.reviewer_id for _, _, _, _, decision, _ in rows if decision)
    names = validations._names(db, people)
    return [{
        "id": str(review.id), "caseId": str(case.id), "caseCode": case.code, "title": version.title,
        "caseVersionId": str(version.id), "caseRevision": version.revision, "contentHash": version.content_hash,
        "validationId": str(attempt.id), "baselineId": str(attempt.baseline_id),
        "validationOutcome": attempt.outcome, "snapshotHash": review.snapshot_hash, "current": current,
        "submittedByName": names[review.submitted_by], "submittedAt": review.created_at.isoformat(),
        "state": decision.outcome if decision else "awaiting_review",
        "decision": None if not decision else {
            "outcome": decision.outcome, "reason": decision.reason, "reviewerName": names[decision.reviewer_id],
            "decidedAt": decision.created_at.isoformat()},
    } for review, attempt, case, version, decision, current in rows]


def history(db, case):
    rows = db.execute(_records(case.project_id).where(TestCase.id == case.id)
                      .order_by(CaseVersion.revision.desc(), Validation.attempt.desc())).all()
    return _summaries(db, rows)


def _snapshot(version, attempt, result):
    return digest("case-review-v1", version.id, version.content_hash, attempt.id, attempt.input_hash,
                  attempt.baseline_id, attempt.method, attempt.outcome, result["findings"])


def _complete(proposed, result):
    steps, findings = proposed["steps"], result["findings"]
    if not steps or len(steps) != len(findings):
        return False
    for step, finding in zip(steps, findings):
        assertion = step["assertion"]
        evidence = finding["evidence"]
        if (finding["step"] != step["ordinal"] or not finding["assertionId"]
                or finding["class"] not in ("supported", "held") or not assertion["sources"]
                or evidence.get("expected") != assertion["expected"]
                or evidence.get("sources") != assertion["sources"]):
            return False
    held = any(item["class"] == "held" for item in findings)
    return result["outcome"] == ("held" if held else "clear")


def _record(db, project_id, review_id):
    row = db.execute(_records(project_id).where(CaseReview.id == review_id)).one_or_none()
    if row is None:
        raise Problem(404, "review_not_found")
    return row


def _detail(db, row, member, roles):
    review, attempt, case, version, decision, current = row
    summary, = _summaries(db, [row])
    generation = db.get(Generation, version.generation_id)
    proposed = cases._version(db, version)
    result = validations._body(db, attempt, case)
    summary["current"] = current and result["current"]
    complete = (_complete(proposed, result) and review.snapshot_hash == _snapshot(version, attempt, result))
    assessments = db.execute(select(CaseAssessment, ValidationFinding.ordinal)
                             .join(ValidationFinding, ValidationFinding.id == CaseAssessment.finding_id)
                             .where(CaseAssessment.review_id == review.id)
                             .order_by(ValidationFinding.ordinal)).all()
    names = validations._names(db, [item.reviewer_id for item, _ in assessments])
    independent = _reviewer(roles) and bool(db.scalar(
        select(TestCase.id).where(TestCase.id == case.id, _independent(member))))
    actionable = independent and summary["current"] and not decision
    body = {
        "review": summary, "proposed": proposed,
        "previous": cases._version(db, db.get(CaseVersion, version.previous_id)) if version.previous_id else None,
        "generationMethod": generation.method, "validation": result, "evidenceComplete": complete,
        "canReview": actionable, "canApprove": actionable and complete and attempt.outcome == "clear",
        "assessments": [{"findingOrdinal": ordinal, "reviewerName": names[item.reviewer_id],
                         "interpretation": item.interpretation, "evidence": item.evidence,
                         "reason": item.reason, "createdAt": item.created_at.isoformat()}
                        for item, ordinal in assessments],
    }
    version_ref = SimpleNamespace(id=review.id, version=1 + len(assessments) + int(decision is not None))
    etag = tag("case-review", version_ref, [review.snapshot_hash, summary["current"], complete,
                                           [item.id for item, _ in assessments], decision.id if decision else None])
    return body, version_ref, etag


@router.get("/reviews", operation_id="listCaseReviews")
def queue(projectId: UUID, db: Db, actor: Actor, page: Annotated[ReviewPage, Query()]):
    _, member, roles = _member(db, actor, projectId)
    if not _reviewer(roles):
        raise Problem(403, "reviewer_required")
    statement = _records(projectId).where(_current(), CaseDecision.id.is_(None), _independent(member))
    if page.outcome:
        statement = statement.where(Validation.outcome == page.outcome)
    rows, cursor, total = page.rows(db, statement, CaseReview, TestCase.code + " " + CaseVersion.title,
                                    ["case-reviews", projectId, member.id, page.outcome], include_total=True)
    return {"items": _summaries(db, rows), "nextCursor": cursor, "total": total}


@router.get("/reviews/{reviewId}", operation_id="getCaseReview")
def get_review(projectId: UUID, reviewId: UUID, db: Db, actor: Actor, response: Response):
    _, member, roles = _member(db, actor, projectId)
    body, _, etag = _detail(db, _record(db, projectId, reviewId), member, roles)
    response.headers["ETag"] = etag
    return body


def _finish(db, write, response, project_id, review_id, member, roles, action, *, created=False):
    db.flush()
    body, ref, etag = _detail(db, _record(db, project_id, review_id), member, roles)
    return write.finish(response, action, ref, body, kind="case-review", project_id=project_id, etag=etag,
                        created=created, location=f"/api/v1/projects/{project_id}/reviews/{review_id}")


@router.post("/validations/{validationId}/submissions", status_code=201, operation_id="submitCaseReview")
def submit(projectId: UUID, validationId: UUID, payload: Submission, db: Db, actor: Actor,
           request: Request, response: Response):
    _, member, roles = _member(db, actor, projectId, write=True)
    if "author" not in roles:
        raise Problem(403, "author_required")
    write = Write(db, request, actor, payload)
    if replay := write.replay(response):
        return get_review(projectId, UUID(replay["review"]["id"]), db, actor, response)
    attempt = db.scalar(select(Validation).where(Validation.project_id == projectId, Validation.id == validationId))
    if attempt is None:
        raise Problem(404, "validation_not_found")
    case = cases._load_case(db, projectId, attempt.case_id, lock=True)
    validations.lock_baseline(db, projectId)
    if case.archived_at:
        raise Problem(409, "case_archived")
    version = cases._head(db, case.id)
    latest = validations.latest(db, case, version)
    if (payload.caseVersionId != version.id or not latest or latest["id"] != str(attempt.id) or not latest["current"]
            or validations._context(db, case, version)[2]):
        raise Problem(409, "validation_not_current")
    result = validations._body(db, attempt, case)
    if attempt.outcome == "blocked" or not _complete(cases._version(db, version), result):
        raise Problem(409, "validation_blocked")
    if db.execute(_records(projectId).where(TestCase.id == case.id, _current())).first():
        raise Problem(409, "already_submitted")
    review = CaseReview(project_id=projectId, validation_id=attempt.id, submitted_by=member.id,
                        snapshot_hash=_snapshot(version, attempt, result))
    db.add(review)
    db.flush()
    return _finish(db, write, response, projectId, review.id, member, roles, "review.submitted", created=True)


def _respond(project_id, review_id, payload, request, response, db, actor):
    _, member, roles = _member(db, actor, project_id, write=True)
    if not _reviewer(roles):
        raise Problem(403, "reviewer_required")
    write = Write(db, request, actor, payload)
    replay = write.replay(response)
    # Serialize with edits, archives and concurrent decisions. Read state again after locking.
    case_id = _record(db, project_id, review_id)[2].id
    cases._load_case(db, project_id, case_id, lock=True)
    validations.lock_baseline(db, project_id)
    row = _record(db, project_id, review_id)
    if not db.scalar(select(TestCase.id).where(TestCase.id == case_id, _independent(member))):
        raise Problem(403, "self_review")
    if replay:
        return get_review(project_id, review_id, db, actor, response)
    body, _, etag = _detail(db, row, member, roles)
    check_version(write.match, etag)
    if not body["canReview"]:
        raise Problem(409, "review_closed")
    review, attempt, *_ = row
    if isinstance(payload, Assessment):
        finding = db.scalar(select(ValidationFinding).where(
            ValidationFinding.validation_id == attempt.id, ValidationFinding.ordinal == payload.findingOrdinal,
            ValidationFinding.class_ == "held"))
        if not finding or not body["evidenceComplete"]:
            raise Problem(409, "finding_not_assessable")
        if any(item["findingOrdinal"] == payload.findingOrdinal for item in body["assessments"]):
            raise Problem(409, "already_assessed")
        db.add(CaseAssessment(project_id=project_id, review_id=review_id, reviewer_id=member.id,
                              finding_id=finding.id, interpretation=payload.interpretation,
                              evidence=payload.evidence, reason=payload.reason))
        action = "review.assessed"
    else:
        if payload.outcome == "approved":
            if not body["canApprove"]:
                raise Problem(409, "approval_held")
            if payload.confirmedReason != payload.reason:
                raise Problem(422, "confirmation_required")
        db.add(CaseDecision(project_id=project_id, review_id=review_id, reviewer_id=member.id,
                            outcome=payload.outcome, reason=payload.reason, snapshot_hash=review.snapshot_hash,
                            policy_version=POLICY))
        action = "review." + payload.outcome
    return _finish(db, write, response, project_id, review_id, member, roles, action)


@router.post("/reviews/{reviewId}/assessments", operation_id="assessCaseFinding")
def assess(projectId: UUID, reviewId: UUID, payload: Assessment, request: Request, response: Response,
           db: Db, actor: Actor):
    return _respond(projectId, reviewId, payload, request, response, db, actor)


@router.post("/reviews/{reviewId}/decisions", operation_id="decideCaseReview")
def decide(projectId: UUID, reviewId: UUID, payload: Decision, request: Request, response: Response,
           db: Db, actor: Actor):
    return _respond(projectId, reviewId, payload, request, response, db, actor)
