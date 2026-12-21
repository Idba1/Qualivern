"""M06 impact comparison and reconciliation (FR-M06.03 to FR-M06.05, QR-06.02).

When an independent reviewer approves a revision that replaces another, M02 calls record() in the
same transaction. Every assertion of every active case on an older revision of that requirement
gets one immutable comparison: its outcome under the old confirmed rules and, where each cited
clause maps to the new revision, under the new rules for the same input. Only identical wording
maps automatically (clause lineage). Anything else is unmapped and held until an independent
reviewer reconciles it by naming the replacement clause, recording that none exists or asking for
the source to be clarified.

Nothing here restores eligibility or carries a decision forward (D3). An author moves a case onto
the approved revision with a rebase, which creates a new case revision that needs fresh M04
validation and M05 approval. Analyst grants are undecided (D2), so any project member can read.
"""

from hashlib import sha256
from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select

from app import generation, reviews, verifier
from app.auth import Db, current_user
from app.cases import _finish, _head, _load_case, _steps, _store, _tag
from app.core import Problem
from app.models import (
    Baseline, CaseVersion, ImpactCheck, ImpactLink, ImpactReconciliation, Membership, Requirement,
    RequirementClause, RequirementVersion, TestCase, User,
)
from app.protocol import Write, check_version, digest
from app.requirements import _approved, _author, _clause_text, _contributors, _replay
from app.validations import _assertions, _rules, lock_baseline
from app.workspaces import _member

METHOD = "impact-v1"
router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Mapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    oldClauseId: UUID
    # None records that the new revision has no replacement for this clause.
    newClauseId: UUID | None


class ReconciliationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["map", "clarify"]
    mappings: list[Mapping] = Field(default_factory=list, max_length=20)
    reason: Reason


class RebaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # The revision the author saw. A newer head means they would move something unseen.
    caseVersionId: UUID


def _outcome(result):
    klass, reason, _, evidence = result
    return {"class": klass, "reason": reason, "evidence": evidence}


def _disposition(prior, current):
    if (prior["class"], prior["reason"]) == (current["class"], current["reason"]):
        return "equivalent"
    if "held" in (prior["class"], current["class"]):
        return "indeterminate"
    return "changed"


def _moved(db, step, version, mapping):
    """The same assertion cited against the new revision. mapping: old clause ID to new clause or None."""
    sources = []
    for item in step["sources"]:
        clause = mapping[item["clause_id"]]
        if clause is None:
            continue
        text = _clause_text(db, version, clause)
        sources.append({"clause_id": str(clause.id), "kind": item["kind"], "start": clause.span_start,
                        "end": clause.span_end, "text": text, "span_matches": True,
                        "fragment_hash": sha256(text.encode()).hexdigest()})
    return {**step, "sources": sources}


def _evaluate(db, step, version, rules, mapping):
    """Current outcome under the new revision, or None when no cited support remains."""
    moved = _moved(db, step, version, mapping)
    if not moved["sources"]:
        return None
    return _outcome(verifier._check(moved, rules, False))


def _link(db, old_version, new_version, old_id, new_clause, relation):
    old = db.get(RequirementClause, UUID(old_id))
    return {"oldClauseId": old_id, "oldText": _clause_text(db, old_version, old) if old else "",
            "newClauseId": str(new_clause.id) if new_clause else None,
            "newText": _clause_text(db, new_version, new_clause) if new_clause else None, "relation": relation}


def record(db, project_id, old_baseline, new_baseline, requirement, new_version):
    """Compare every affected assertion. Runs inside the M02 activation transaction, so no
    affected case is ever visible against the new baseline without its comparison."""
    new_clauses = {item.lineage_id: item for item in db.scalars(select(RequirementClause).where(
        RequirementClause.requirement_version_id == new_version.id))}
    new_rules = _rules(db, new_version.id)
    cases = db.scalars(select(TestCase).where(TestCase.requirement_id == requirement.id,
                                              TestCase.archived_at.is_(None)).order_by(TestCase.code))
    for case in cases:
        head = _head(db, case.id)
        if head.source_version_id == new_version.id:
            continue
        old_version = db.get(RequirementVersion, head.source_version_id)
        old_rules = _rules(db, old_version.id)
        for step in _assertions(db, head, new_version):
            if step["assertion_id"] is None:
                continue
            mapping, links = {}, []
            for item in step["sources"]:
                old = db.get(RequirementClause, UUID(item["clause_id"]))
                match = new_clauses.get(old.lineage_id) if old else None
                mapping[item["clause_id"]] = match
                links.append(_link(db, old_version, new_version, item["clause_id"], match,
                                   "unchanged" if match else "unmapped"))
            prior = _outcome(verifier._check(step, old_rules, False))
            current = None
            if step["sources"] and all(mapping.values()):
                current = _evaluate(db, step, new_version, new_rules, mapping)
            disposition = _disposition(prior, current) if current else "unmapped"
            evidence = {"method": METHOD, "expected": step["expected"], "input": step["input"],
                        "testData": step["test_data"], "prior": prior, "current": current, "links": links}
            check = ImpactCheck(
                id=uuid4(), project_id=project_id, old_baseline_id=old_baseline.id, new_baseline_id=new_baseline.id,
                requirement_id=requirement.id, old_version_id=old_version.id, new_version_id=new_version.id,
                case_id=case.id, case_version_id=head.id, assertion_id=UUID(step["assertion_id"]),
                step_ordinal=step["ordinal"], method=METHOD, prior_class=prior["class"],
                prior_reason=prior["reason"], current_class=current["class"] if current else None,
                current_reason=current["reason"] if current else None, disposition=disposition,
                evidence=evidence, evidence_hash=digest(METHOD, evidence))
            db.add(check)
            db.flush()
            db.add_all(ImpactLink(impact_id=check.id, old_clause_id=UUID(link["oldClauseId"]),
                                  new_clause_id=UUID(link["newClauseId"]) if link["newClauseId"] else None,
                                  relation=link["relation"]) for link in links)


def _names(db, membership_ids):
    if not membership_ids:
        return {}
    return dict(db.execute(select(Membership.id, User.display_name).join(User, User.id == Membership.user_id)
                           .where(Membership.id.in_(membership_ids))).all())


def _reconciliations(db, check):
    return db.scalars(select(ImpactReconciliation).where(ImpactReconciliation.impact_id == check.id)
                      .order_by(ImpactReconciliation.ordinal)).all()


def _state(check, history):
    final = next((item for item in history if item.decision == "map"), None)
    if final:
        return "reconciled", final.disposition
    if check.disposition != "unmapped":
        return "compared", check.disposition
    if history:
        return "clarification_requested", "unmapped"
    return "needs_reconciliation", "unmapped"


def _independent(db, membership, check):
    """Not a contributor to the requirement and not involved with the case (M05 rules)."""
    requirement = db.get(Requirement, check.requirement_id)
    if membership.user_id in _contributors(db, requirement):
        return False
    return db.scalar(select(TestCase.id).where(TestCase.id == check.case_id,
                                               reviews._independent(membership))) is not None


def _summary(db, check, history, names, viewer, current_baseline):
    case = db.get(TestCase, check.case_id)
    version = db.get(CaseVersion, check.case_version_id)
    old, new = db.get(RequirementVersion, check.old_version_id), db.get(RequirementVersion, check.new_version_id)
    requirement = db.get(Requirement, check.requirement_id)
    state, outcome = _state(check, history)
    final = next((item for item in history if item.decision == "map"), None)
    latest = history[-1] if history else None
    membership, roles = viewer
    can = ("independent_reviewer" in roles and state in ("needs_reconciliation", "clarification_requested")
           and check.new_baseline_id == current_baseline and _independent(db, membership, check))
    return {
        "id": str(check.id), "baselineId": str(check.new_baseline_id), "previousBaselineId": str(check.old_baseline_id),
        "requirementId": str(requirement.id), "requirementCode": requirement.code,
        "oldRevision": old.revision, "newRevision": new.revision, "newVersionId": str(new.id),
        "caseId": str(case.id), "caseCode": case.code, "caseTitle": version.title, "caseRevision": version.revision,
        "step": check.step_ordinal, "assertionId": str(check.assertion_id), "method": check.method,
        "prior": {"class": check.prior_class, "reason": check.prior_reason},
        "current": ({"class": final.current_class, "reason": final.current_reason} if final and final.current_class
                    else None if final else
                    {"class": check.current_class, "reason": check.current_reason} if check.current_class else None),
        "disposition": check.disposition, "outcome": outcome, "state": state,
        "latestReconciliation": None if latest is None else {
            "decision": latest.decision, "reason": latest.reason, "disposition": latest.disposition,
            "reviewerName": names.get(latest.reviewer_id), "createdAt": latest.created_at.isoformat()},
        "canReconcile": bool(can), "createdAt": check.created_at.isoformat(),
    }


def _detail(db, check, viewer, current_baseline):
    history = _reconciliations(db, check)
    names = _names(db, [item.reviewer_id for item in history])
    body = _summary(db, check, history, names, viewer, current_baseline)
    # Activation links first, then each reconciliation's links in decision order.
    order = {item.id: item.ordinal for item in history}
    links = sorted(db.scalars(select(ImpactLink).where(ImpactLink.impact_id == check.id)),
                   key=lambda item: (order.get(item.reconciliation_id, 0), str(item.old_clause_id)))
    old, new = db.get(RequirementVersion, check.old_version_id), db.get(RequirementVersion, check.new_version_id)

    def text(version, clause_id):
        clause = db.get(RequirementClause, clause_id) if clause_id else None
        return _clause_text(db, version, clause) if clause else None
    body |= {
        "evidence": check.evidence, "evidenceHash": check.evidence_hash,
        "links": [{"oldClauseId": str(item.old_clause_id), "oldText": text(old, item.old_clause_id),
                   "newClauseId": str(item.new_clause_id) if item.new_clause_id else None,
                   "newText": text(new, item.new_clause_id), "relation": item.relation,
                   "reconciliationId": str(item.reconciliation_id) if item.reconciliation_id else None}
                  for item in links],
        "reconciliations": [{"id": str(item.id), "decision": item.decision, "reason": item.reason,
                             "disposition": item.disposition,
                             "current": {"class": item.current_class, "reason": item.current_reason}
                             if item.current_class else None, "evidence": item.evidence,
                             "reviewerName": names.get(item.reviewer_id), "createdAt": item.created_at.isoformat()}
                            for item in history],
    }
    return body


def _load(db, project_id, impact_id):
    check = db.scalar(select(ImpactCheck).where(ImpactCheck.project_id == project_id, ImpactCheck.id == impact_id))
    if check is None:
        raise Problem(404, "impact_not_found")
    return check


def _current_baseline(db, project_id):
    return db.scalar(select(Baseline.id).where(Baseline.project_id == project_id, Baseline.superseded_at.is_(None)))


def _clauses(db, version):
    return [{"id": str(item.id), "ordinal": item.ordinal, "text": _clause_text(db, version, item)}
            for item in db.scalars(select(RequirementClause).where(
                RequirementClause.requirement_version_id == version.id).order_by(RequirementClause.ordinal))]


@router.get("/baselines/{baselineId}/impact", operation_id="getBaselineImpact")
def get_baseline_impact(projectId: UUID, baselineId: UUID, db: Db, actor: Actor):
    _, membership, roles = _member(db, actor, projectId)
    baseline = db.scalar(select(Baseline).where(Baseline.project_id == projectId, Baseline.id == baselineId))
    if baseline is None:
        raise Problem(404, "baseline_not_found")
    current = _current_baseline(db, projectId)
    checks = db.execute(select(ImpactCheck, TestCase.code).join(TestCase, TestCase.id == ImpactCheck.case_id)
                        .where(ImpactCheck.new_baseline_id == baseline.id)).all()
    checks = [check for check, _ in sorted(checks, key=lambda row: (int(row[1].split("-")[1]), row[0].step_ordinal))]
    histories = {check.id: _reconciliations(db, check) for check in checks}
    names = _names(db, list({item.reviewer_id for items in histories.values() for item in items}))
    items = [_summary(db, check, histories[check.id], names, (membership, roles), current) for check in checks]
    totals = {key: 0 for key in ("equivalent", "changed", "indeterminate", "removed", "unmapped")}
    for item in items:
        totals[item["outcome"]] += 1
    totals["clarificationRequested"] = sum(item["state"] == "clarification_requested" for item in items)
    requirements = {}
    for check in checks:
        if check.requirement_id not in requirements:
            version = db.get(RequirementVersion, check.new_version_id)
            requirement = db.get(Requirement, check.requirement_id)
            requirements[check.requirement_id] = {
                "requirementId": str(requirement.id), "code": requirement.code, "newVersionId": str(version.id),
                "newRevision": version.revision, "clauses": _clauses(db, version)}
    return {
        "baseline": {"id": str(baseline.id), "sequence": baseline.sequence_no, "current": baseline.id == current,
                     "previousBaselineId": str(baseline.predecessor_id) if baseline.predecessor_id else None,
                     "createdAt": baseline.created_at.isoformat()},
        "totals": totals, "requirements": list(requirements.values()), "items": items,
    }


@router.get("/impact/{impactId}", operation_id="getImpact")
def get_impact(projectId: UUID, impactId: UUID, db: Db, actor: Actor):
    _, membership, roles = _member(db, actor, projectId)
    check = _load(db, projectId, impactId)
    return _detail(db, check, (membership, roles), _current_baseline(db, projectId))


@router.post("/impact/{impactId}/reconciliations", status_code=201, operation_id="reconcileImpact")
def reconcile_impact(projectId: UUID, impactId: UUID, payload: ReconciliationInput, request: Request,
                     response: Response, db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership, roles = _member(db, actor, projectId, write=True)
    if "independent_reviewer" not in roles:
        raise Problem(403, "reviewer_required")
    # Serialize with baseline activation so a mapping never targets a replaced revision.
    lock_baseline(db, projectId)
    # Comparisons are insert-only for the runtime role, so FOR UPDATE is not allowed. One transaction
    # lock per comparison serializes reconciliations, which keeps ordinals and the single mapping safe.
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("impact", impactId))[:8], signed=True))))
    check = db.scalar(select(ImpactCheck).where(ImpactCheck.project_id == projectId, ImpactCheck.id == impactId))
    if check is None:
        raise Problem(404, "impact_not_found")
    if not _independent(db, membership, check):
        raise Problem(403, "self_review")
    if check.new_baseline_id != _current_baseline(db, projectId):
        raise Problem(409, "baseline_superseded")
    if check.disposition != "unmapped":
        raise Problem(409, "mapping_not_required")
    history = _reconciliations(db, check)
    if any(item.decision == "map" for item in history):
        raise Problem(409, "already_reconciled")
    links = db.scalars(select(ImpactLink).where(ImpactLink.impact_id == check.id,
                                                ImpactLink.reconciliation_id.is_(None))).all()
    unmapped = {str(item.old_clause_id) for item in links if item.relation == "unmapped"}
    record = ImpactReconciliation(id=uuid4(), project_id=projectId, impact_id=check.id, ordinal=len(history) + 1,
                                  reviewer_id=membership.id,
                                  decision=payload.decision, reason=payload.reason, evidence={})
    added = []
    if payload.decision == "map":
        given = {str(item.oldClauseId): item.newClauseId for item in payload.mappings}
        if set(given) != unmapped or len(given) != len(payload.mappings):
            raise Problem(422, "mapping_incomplete", errors=[{"pointer": "/mappings", "code": "must_cover_unmapped"}])
        new_version = db.get(RequirementVersion, check.new_version_id)
        options = {item.id: item for item in db.scalars(select(RequirementClause).where(
            RequirementClause.requirement_version_id == new_version.id))}
        bad = [{"pointer": f"/mappings/{index}/newClauseId", "code": "not_in_new_revision"}
               for index, item in enumerate(payload.mappings) if item.newClauseId and item.newClauseId not in options]
        if bad:
            raise Problem(422, "invalid_mapping", errors=bad)
        mapping = {str(item.old_clause_id): options[item.new_clause_id] for item in links if item.new_clause_id}
        mapping |= {key: options[value] if value else None for key, value in given.items()}
        head = db.get(CaseVersion, check.case_version_id)
        step = next(item for item in _assertions(db, head, new_version) if item["assertion_id"] == str(check.assertion_id))
        current = _evaluate(db, step, new_version, _rules(db, new_version.id), mapping)
        prior = check.evidence["prior"]
        record.disposition = _disposition(prior, current) if current else "removed"
        record.current_class = current["class"] if current else None
        record.current_reason = current["reason"] if current else None
        old_version = db.get(RequirementVersion, check.old_version_id)
        record.evidence = {"method": METHOD, "prior": prior, "current": current,
                           "links": [_link(db, old_version, new_version, key, given[key] and options[given[key]],
                                           "replaced" if given[key] else "removed") for key in sorted(given)]}
        added = [(UUID(key), value, "replaced" if value else "removed") for key, value in given.items()]
    elif payload.mappings:
        raise Problem(422, "mapping_not_allowed", errors=[{"pointer": "/mappings", "code": "not_allowed"}])
    db.add(record)
    db.flush()
    db.add_all(ImpactLink(impact_id=check.id, reconciliation_id=record.id, old_clause_id=old, new_clause_id=new,
                          relation=relation) for old, new, relation in added)
    db.flush()
    body = _detail(db, check, (membership, roles), check.new_baseline_id)
    # Reconciliations are immutable, so the receipt version is fixed.
    return write.finish(response, "impact.reconciled", SimpleNamespace(id=record.id, version=1), body,
                        kind="impact", project_id=projectId, created=True,
                        location=f"/api/v1/projects/{projectId}/impact/{check.id}")


def _targets(db, case, head, approved):
    """Old clause ID to (new clause or None) for every clause the head cites, or the missing IDs."""
    old_clauses = {str(item.id): item for item in db.scalars(select(RequirementClause).where(
        RequirementClause.requirement_version_id == head.source_version_id))}
    new_by_lineage = {item.lineage_id: item for item in db.scalars(select(RequirementClause).where(
        RequirementClause.requirement_version_id == approved.id))}
    reconciled = {}
    links = db.scalars(select(ImpactLink).join(ImpactCheck, ImpactCheck.id == ImpactLink.impact_id).where(
        ImpactCheck.case_id == case.id, ImpactCheck.new_version_id == approved.id,
        ImpactLink.reconciliation_id.is_not(None)))
    for link in links:
        reconciled.setdefault(str(link.old_clause_id), set()).add(link.new_clause_id)
    mapping, missing = {}, []
    for key, clause in old_clauses.items():
        if (match := new_by_lineage.get(clause.lineage_id)) is not None:
            mapping[key] = match
        elif len(reconciled.get(key, ())) == 1:
            target = next(iter(reconciled[key]))
            mapping[key] = db.get(RequirementClause, target) if target else None
        else:
            # Unreconciled, or reviewers mapped the same clause differently for different steps.
            missing.append(key)
    return mapping, missing


@router.post("/cases/{caseId}/rebases", operation_id="rebaseCase")
def rebase_case(projectId: UUID, caseId: UUID, payload: RebaseInput, request: Request, response: Response,
                db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership = _author(db, actor, projectId)
    lock_baseline(db, projectId)
    case = _load_case(db, projectId, caseId, lock=True)
    check_version(write.match, _tag(case))
    if case.archived_at:
        raise Problem(409, "case_archived")
    head = _head(db, case.id)
    if head.id != payload.caseVersionId:
        raise Problem(409, "case_version_not_current", errors=[{"pointer": "/caseVersionId", "code": "not_head"}])
    approved = _approved(db, case.requirement_id)
    if approved is None or approved.id == head.source_version_id:
        raise Problem(409, "source_current")
    mapping, missing = _targets(db, case, head, approved)
    steps = _steps(db, head)
    cited = [(index, source["clauseId"]) for index, step in enumerate(steps)
             for source in step["assertion"]["sources"]]
    if unresolved := [(index, key) for index, key in cited if key in missing]:
        raise Problem(409, "reconciliation_required", errors=[
            {"pointer": f"/steps/{index}/sourceClauseIds", "code": "unmapped"} for index, _ in unresolved])
    moved = []
    for index, step in enumerate(steps):
        sources = []
        for source in step["assertion"]["sources"]:
            clause = mapping[source["clauseId"]]
            if clause is None:
                continue
            sources.append(generation.Source(str(clause.id), source["kind"], clause.span_start, clause.span_end,
                                             _clause_text(db, approved, clause)))
        if not sources:
            raise Problem(409, "source_removed", errors=[{"pointer": f"/steps/{index}/sourceClauseIds",
                                                          "code": "no_replacement"}])
        moved.append({"action": step["action"], "data": step["testData"], "expected": step["assertion"]["expected"],
                      "sources": sources, "input": step["assertion"]["input"],
                      "predicate": step["assertion"]["predicate"]})
    # The rebased revision keeps every step, claim and expectation but no eligibility.
    _store(db, case, head, membership, head.generation_id, approved.id, "rebased", head.category, head.title,
           head.priority, head.preconditions, moved)
    case.version += 1
    return _finish(write, response, db, "case.rebased", case)
