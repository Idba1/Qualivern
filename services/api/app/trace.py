"""M06 trace matrix (FR-M06.01) and the disabled export (FR-M06.06).

Read-only and derived from append-only M02 to M05 records and M07 runs, so nothing here can approve,
clear or carry evidence forward. Any project member may read it while analyst grants stay
open under D2. Approval counts only on the current baseline. Export stays denied under D7.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app import reviews, runs, validations
from app.auth import Db, current_user
from app.cases import _head
from app.core import Problem
from app.models import (
    Execution, Attempt, Assertion, AssertionSource, Baseline, BaselineItem, Requirement, RequirementClause, RequirementVersion,
    ImpactCheck, ImpactReconciliation, RuleDecision, TestCase, TestStep, User,
)
from app.requirements import _clause_text
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
STATES = ("approved", "blocked", "stale", "pending")


class TraceQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baselineId: UUID | None = None
    requirementId: UUID | None = None
    state: Literal["approved", "blocked", "stale", "pending", "uncovered"] | None = None


def _baseline(db, project_id, baseline_id):
    statement = select(Baseline).where(Baseline.project_id == project_id)
    if baseline_id:
        statement = statement.where(Baseline.id == baseline_id)
    else:
        statement = statement.where(Baseline.superseded_at.is_(None))
    return db.scalar(statement)


def _citations(db, head):
    """Clause IDs each step's assertion cites, in step order."""
    rows = db.execute(
        select(TestStep.ordinal, AssertionSource.clause_id)
        .join(Assertion, Assertion.step_id == TestStep.id)
        .join(AssertionSource, AssertionSource.assertion_id == Assertion.id)
        .where(TestStep.case_version_id == head.id).order_by(TestStep.ordinal)).all()
    return rows


def _unreconciled(db, head, version_id):
    """An M06 comparison of this case revision against the baseline's revision still lacks a mapping."""
    final = select(ImpactReconciliation.id).where(ImpactReconciliation.impact_id == ImpactCheck.id,
                                                  ImpactReconciliation.decision == "map")
    return db.scalar(select(ImpactCheck.id).where(
        ImpactCheck.case_version_id == head.id, ImpactCheck.new_version_id == version_id,
        ImpactCheck.disposition == "unmapped", ~final.exists()).limit(1)) is not None


def _case_state(db, case, head, version_id, approved_ids):
    """One state per case. Stale wins: old evidence never counts toward the selected baseline."""
    attempt = validations.latest(db, case, head)
    history = reviews.history(db, case)
    review = next((item for item in history if item["caseVersionId"] == str(head.id) and item["current"]), None)
    if head.source_version_id != version_id:
        state, reason = "stale", ("reconciliation_required" if _unreconciled(db, head, version_id)
                                  else "source_not_in_baseline")
    elif head.id in approved_ids:
        state, reason = "approved", "independent_approval"
    elif attempt and attempt["current"] and attempt["outcome"] == "blocked":
        state, reason = "blocked", "validation_blocked"
    elif review:
        state, reason = "pending", "review_" + review["state"]
    elif attempt and attempt["current"]:
        state, reason = "pending", "validated_" + attempt["outcome"]
    elif attempt:
        state, reason = "pending", "validation_outdated"
    else:
        state, reason = "pending", "not_validated"
    return state, reason, attempt


def _item(db, project_id, baseline, item, approved_ids):
    requirement = db.get(Requirement, item.requirement_id)
    version = db.get(RequirementVersion, item.requirement_version_id)
    clauses = db.scalars(select(RequirementClause).where(RequirementClause.requirement_version_id == version.id)
                         .order_by(RequirementClause.ordinal)).all()
    by_lineage = {clause.lineage_id: clause for clause in clauses}
    rules = {rule.clause_id: rule.decision for rule in db.scalars(select(RuleDecision).where(
        RuleDecision.requirement_version_id == version.id))}
    links = {clause.id: [] for clause in clauses}
    cases, unresolved = [], []
    for case in db.scalars(select(TestCase).where(TestCase.requirement_id == requirement.id,
                                                  TestCase.archived_at.is_(None)).order_by(TestCase.code)):
        head = _head(db, case.id)
        state, reason, attempt = _case_state(db, case, head, version.id, approved_ids)
        run = runs.latest_runs(db, [head.id], baseline.id).get(head.id)
        source = db.get(RequirementVersion, head.source_version_id)
        cited = {}
        for step, clause_id in _citations(db, head):
            # A case on an older revision links through unchanged wording (lineage). Changed or
            # removed wording leaves the link unresolved for reconciliation (FR-M06.03).
            target = clause_id
            if head.source_version_id != version.id:
                old = db.get(RequirementClause, clause_id)
                match = by_lineage.get(old.lineage_id)
                target = match.id if match else None
            if target is None:
                unresolved.append({"caseCode": case.code, "step": step, "clauseId": str(clause_id)})
                continue
            cited.setdefault(target, []).append(step)
        for target, steps in cited.items():
            links[target].append({"caseId": str(case.id), "caseCode": case.code, "state": state, "steps": steps})
        cases.append({
            "id": str(case.id), "code": case.code, "title": head.title, "category": head.category,
            "revision": head.revision, "sourceRevision": source.revision, "state": state, "reason": reason,
            "validation": None if attempt is None else {
                "id": attempt["id"], "outcome": attempt["outcome"], "current": attempt["current"]},
            # FR-M06.02. The newest manual run of this exact revision on this baseline. Open runs
            # carry no outcome, so planned work never reads as a pass.
            "run": run,
            "automation": [f"{job.profile} · {job.id} · {outcome if job.state == 'completed' else job.state}"
                           for job, outcome in db.execute(select(Execution, Attempt.outcome).outerjoin(Attempt).where(
                               Execution.case_version_id == head.id, Execution.project_id == case.project_id,
                               Execution.baseline_id == baseline.id).order_by(Execution.created_at.desc(),
                               Attempt.number.desc()).limit(1))],
        })
    trace_clauses = []
    for clause in clauses:
        covering = [link for link in links[clause.id] if link["state"] != "stale"]
        trace_clauses.append({
            "id": str(clause.id), "ordinal": clause.ordinal, "source": clause.source,
            "text": _clause_text(db, version, clause), "rule": rules.get(clause.id),
            "covered": bool(covering), "cases": links[clause.id],
        })
    return {
        "requirementId": str(requirement.id), "code": requirement.code, "title": version.title,
        "versionId": str(version.id), "revision": version.revision,
        "clauses": trace_clauses, "cases": cases, "unresolved": unresolved,
    }


def _matches(entry, state):
    if state == "uncovered":
        return any(not clause["covered"] for clause in entry["clauses"])
    return any(case["state"] == state for case in entry["cases"])


@router.get("/trace", operation_id="getTrace")
def get_trace(projectId: UUID, db: Db, actor: Actor, query: Annotated[TraceQuery, Query()]):
    _member(db, actor, projectId)
    return assemble(db, projectId, query.baselineId, query.requirementId, query.state)


def assemble(db, projectId, baseline_id=None, requirement_id=None, state=None):
    """The trace matrix for one baseline. M10 readiness reads the same figures."""
    baseline = _baseline(db, projectId, baseline_id)
    if baseline_id and baseline is None:
        raise Problem(404, "baseline_not_found")
    history = [{"id": str(item.id), "sequence": item.sequence_no, "current": item.superseded_at is None,
                "createdAt": item.created_at.isoformat()}
               for item in db.scalars(select(Baseline).where(Baseline.project_id == projectId)
                                      .order_by(Baseline.sequence_no.desc()))]
    totals = {"requirements": 0, "clauses": 0, "uncovered": 0, "cases": 0, "unresolved": 0} | dict.fromkeys(STATES, 0)
    body = {"baseline": None, "baselines": history, "totals": totals, "requirements": [],
            "export": {"status": "disabled", "reason": "distribution_policy_required"}}
    if baseline is None:
        return body
    body["baseline"] = next(item for item in history if item["id"] == str(baseline.id))
    # Approval is current state, so a superseded baseline shows none (FR-M06.01, QR-06).
    approved_ids = (set(db.scalars(reviews.approved_versions(projectId)))
                    if baseline.superseded_at is None else set())
    statement = select(BaselineItem).join(Requirement, Requirement.id == BaselineItem.requirement_id).where(
        BaselineItem.baseline_id == baseline.id, Requirement.project_id == projectId).order_by(Requirement.code)
    if requirement_id:
        statement = statement.where(BaselineItem.requirement_id == requirement_id)
    for item in db.scalars(statement):
        entry = _item(db, projectId, baseline, item, approved_ids)
        if state and not _matches(entry, state):
            continue
        body["requirements"].append(entry)
        totals["requirements"] += 1
        totals["clauses"] += len(entry["clauses"])
        totals["uncovered"] += sum(not clause["covered"] for clause in entry["clauses"])
        totals["cases"] += len(entry["cases"])
        totals["unresolved"] += len(entry["unresolved"])
        for case in entry["cases"]:
            totals[case["state"]] += 1
    return body


@router.post("/trace/exports", operation_id="exportTrace")
def export_trace(projectId: UUID, db: Db, actor: Actor):
    _member(db, actor, projectId)
    # FR-M06.06. No downloadable trace artifact exists until D7 approves distribution.
    raise Problem(403, "export_disabled")
