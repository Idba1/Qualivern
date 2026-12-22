"""M04 validation attempts. Authors request them; any project member can read them.

An attempt checks the case's head revision against the rules confirmed on its source revision and
the requirement's revision in the current baseline. Attempts and findings are append-only. An
attempt is current only while the case revision, approved revision and rules it used are
unchanged, so an old attempt never clears a newer draft (FR-M04.05). Model advice stays disabled
until D3. Routing to the M05 review queue (FR-M04.06) comes with M05.
"""

from types import SimpleNamespace
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app import verifier
from app.auth import Db, current_user
from app.cases import _head, _load_case
from app.core import Problem
from app.models import (
    Assertion, AssertionSource, Baseline, CaseVersion, Membership, RequirementClause, RequirementVersion,
    RuleDecision, TestCase, TestStep, User, Validation, ValidationFinding,
)
from app.protocol import Write, digest, tag
from app.requirements import _approved, _author, _clause_text, _replay
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]


class ValidationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # The revision the author saw. A newer head means they would validate something unseen.
    caseVersionId: UUID


def _rules(db, source_version_id):
    rules = {}
    for item in db.scalars(select(RuleDecision).where(
            RuleDecision.requirement_version_id == source_version_id, RuleDecision.decision == "confirmed")):
        rules[str(item.clause_id)] = {
            "id": str(item.id), "clauseId": str(item.clause_id), "condition": item.condition,
            "comparator": item.comparator, "threshold": format(item.threshold.normalize(), "f"),
            "unit": item.unit, "consequence": item.consequence, "otherwise": item.otherwise}
    return rules


def _context(db, case, head):
    """The approved source and rules for this head. Baseline identity is checked separately."""
    approved = _approved(db, case.requirement_id)
    rules = _rules(db, head.source_version_id)
    stale = approved is None or approved.id != head.source_version_id
    hash_ = digest("validation-v1", verifier.METHOD, head.id, head.content_hash, head.source_version_id,
                   approved.id if approved else None, sorted(item["id"] for item in rules.values()))
    return approved, rules, stale, hash_


def _assertions(db, head, approved):
    source = db.get(RequirementVersion, head.source_version_id)
    clauses = {item.id: item for item in db.scalars(select(RequirementClause).where(
        RequirementClause.requirement_version_id == source.id))}

    def citation(item):
        clause = clauses.get(item.clause_id)
        return {
            "clause_id": str(item.clause_id), "kind": item.support_kind,
            "start": item.span_start, "end": item.span_end,
            "text": _clause_text(db, source, clause) if clause else "",
            "span_matches": clause is not None and (item.span_start, item.span_end) ==
                            (clause.span_start, clause.span_end),
            "fragment_hash": item.fragment_hash,
        }

    steps = []
    for step in db.scalars(select(TestStep).where(TestStep.case_version_id == head.id).order_by(TestStep.ordinal)):
        assertion = db.scalar(select(Assertion).where(Assertion.step_id == step.id))
        if assertion is None:
            steps.append({"ordinal": step.ordinal, "assertion_id": None, "expected": None, "sources": []})
            continue
        citations = db.scalars(select(AssertionSource).where(AssertionSource.assertion_id == assertion.id)
                               .order_by(AssertionSource.span_start)).all()
        steps.append({
            "ordinal": step.ordinal, "assertion_id": str(assertion.id), "expected": assertion.expected,
            "input": assertion.input, "predicate": assertion.predicate, "test_data": step.test_data,
            "source_version_id": str(source.id), "approved_version_id": str(approved.id) if approved else None,
            "sources": [citation(item) for item in citations],
        })
    return steps


def _summary(db, record, current_hash, head_id, names, baseline_id):
    version = db.get(CaseVersion, record.case_version_id)
    return {
        "id": str(record.id), "caseId": str(record.case_id), "caseVersionId": str(record.case_version_id),
        "attempt": record.attempt, "caseRevision": version.revision, "sourceVersionId": str(version.source_version_id),
        "baselineId": str(record.baseline_id), "method": record.method, "origin": "deterministic",
        "outcome": record.outcome, "inputHash": record.input_hash,
        "current": (record.case_version_id == head_id and record.input_hash == current_hash
                    and record.baseline_id == baseline_id),
        "requestedByName": names.get(record.requested_by), "createdAt": record.created_at.isoformat(),
    }


def _names(db, membership_ids):
    if not membership_ids:
        return {}
    return dict(db.execute(select(Membership.id, User.display_name).join(User, User.id == Membership.user_id)
                           .where(Membership.id.in_(membership_ids))).all())


def current_baseline(db, project_id):
    return db.scalar(select(Baseline.id).where(Baseline.project_id == project_id, Baseline.superseded_at.is_(None)))


def lock_baseline(db, project_id):
    # M02 activation takes the exclusive lock with the same key.
    db.execute(select(func.pg_advisory_xact_lock_shared(
        int.from_bytes(bytes.fromhex(digest("baseline", project_id))[:8], signed=True))))


def _body(db, record, case):
    head = _head(db, case.id)
    _, _, _, current_hash = _context(db, case, head)
    body = _summary(db, record, current_hash, head.id, _names(db, [record.requested_by]),
                    current_baseline(db, case.project_id))
    findings = db.scalars(select(ValidationFinding).where(ValidationFinding.validation_id == record.id)
                          .order_by(ValidationFinding.ordinal)).all()
    body["caseCode"] = case.code
    body["findings"] = [{
        "ordinal": item.ordinal, "step": item.step_ordinal,
        "assertionId": str(item.assertion_id) if item.assertion_id else None,
        "clauseId": str(item.clause_id) if item.clause_id else None, "origin": item.origin,
        "class": item.class_, "reasonCode": item.reason_code, "blocking": item.class_ in verifier.BLOCKING,
        "evidence": item.evidence} for item in findings]
    # Model advice is a separate, empty lane until D3 approves a route.
    body["advice"] = {"status": "disabled", "reason": "model_route_required", "items": []}
    return body


def latest(db, case, head):
    """Newest attempt for the case, for the case detail. None before the first attempt."""
    record = db.scalar(select(Validation).where(Validation.case_id == case.id)
                       .order_by(Validation.attempt.desc()).limit(1))
    if record is None:
        return None
    _, _, _, current_hash = _context(db, case, head)
    return _summary(db, record, current_hash, head.id, _names(db, [record.requested_by]),
                    current_baseline(db, case.project_id))


@router.post("/cases/{caseId}/validations", status_code=201, operation_id="createValidation")
def create_validation(projectId: UUID, caseId: UUID, payload: ValidationInput, request: Request,
                      response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        # The immutable findings replay, but freshness must reflect intervening edits.
        return get_validation(projectId, UUID(replayed["id"]), db, actor)
    _, membership = _author(db, actor, projectId)
    case = _load_case(db, projectId, caseId, lock=True)
    if case.archived_at:
        raise Problem(409, "case_archived")
    head = _head(db, case.id)
    if head.id != payload.caseVersionId:
        raise Problem(409, "case_version_not_current",
                      errors=[{"pointer": "/caseVersionId", "code": "not_head"}])
    lock_baseline(db, projectId)
    approved, rules, stale, hash_ = _context(db, case, head)
    steps = _assertions(db, head, approved)
    try:
        outcome, findings = verifier.evaluate(steps, rules, stale)
    except (TimeoutError, ConnectionError):
        # The attempt persists as a blocking pending check. No verdict, review or automatic resubmission.
        outcome = "blocked"
        findings = [dict(step=None, assertion_id=None, clause_id=None, **{
            "class": "structural", "reason": "validation_pending", "evidence": {}})]
    baseline = current_baseline(db, projectId)
    attempt = (db.scalar(select(func.max(Validation.attempt)).where(Validation.case_id == case.id)) or 0) + 1
    record = Validation(id=uuid4(), project_id=projectId, case_id=case.id, case_version_id=head.id, attempt=attempt,
                        baseline_id=baseline, requested_by=membership.id, method=verifier.METHOD,
                        input_hash=hash_, outcome=outcome)
    db.add(record)
    db.flush()
    db.add_all(ValidationFinding(
        validation_id=record.id, ordinal=ordinal, step_ordinal=item["step"],
        assertion_id=UUID(item["assertion_id"]) if item["assertion_id"] else None,
        clause_id=UUID(item["clause_id"]) if item["clause_id"] else None, origin="deterministic",
        class_=item["class"], reason_code=item["reason"], evidence=item["evidence"])
        for ordinal, item in enumerate(findings, 1))
    db.flush()
    body = _body(db, record, case)
    receipt = SimpleNamespace(id=record.id, version=1)
    return write.finish(response, "validation.created", receipt, body, kind="validation", project_id=projectId,
                        created=True, etag=tag("validation", receipt, {"id": body["id"]}),
                        location=f"/api/v1/projects/{projectId}/validations/{record.id}")


@router.get("/cases/{caseId}/validations", operation_id="listValidations")
def list_validations(projectId: UUID, caseId: UUID, db: Db, actor: Actor):
    _member(db, actor, projectId)
    case = _load_case(db, projectId, caseId)
    head = _head(db, case.id)
    _, _, _, current_hash = _context(db, case, head)
    records = db.scalars(select(Validation).where(Validation.case_id == case.id)
                         .order_by(Validation.attempt.desc())).all()
    names = _names(db, list({item.requested_by for item in records}))
    baseline_id = current_baseline(db, projectId)
    return {"items": [_summary(db, item, current_hash, head.id, names, baseline_id) for item in records]}


@router.get("/validations/{validationId}", operation_id="getValidation")
def get_validation(projectId: UUID, validationId: UUID, db: Db, actor: Actor):
    _member(db, actor, projectId)
    record = db.scalar(select(Validation).where(Validation.project_id == projectId, Validation.id == validationId))
    if record is None:
        raise Problem(404, "validation_not_found")
    return _body(db, record, db.get(TestCase, record.case_id))
