"""M07 manual testing (FR-M07.01 to FR-M07.05).

D2 (owner, 22 December 2026): administrators assign the tester role, which never combines with
author or independent reviewer. A run binds exact case revisions that are approved on the current
baseline to one tester, who must not have created, edited, validated, submitted, reviewed or
reconciled the case or contributed to or decided its requirement. Only that tester records steps.
Step results are append-only: a correction adds an attempt and the latest attempt counts.
Blocked, skipped and unrecorded steps never count as passed.

Assigned testers can attach a sealed status receipt to the latest step. No raw files or free text.
"""

from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select

from app import reviews, execution
from app.auth import Db, current_user
from app.core import Problem
from app.models import (
    Attempt, Execution, Referral, Artifact, Assertion, Baseline, CaseAssessment, CaseDecision, CaseReview, CaseVersion, Defect, ImpactCheck, RegressionScope,
    ImpactReconciliation, Membership, Requirement, ReviewDecision, RunCase, StepResult, TestCase,
    TestRun, TestStep, User, Validation,
)
from app.protocol import Page, Write, check_version, digest, tag
from app.requirements import _contributors, _replay
from app.validations import _names, lock_baseline
from app.workspaces import _member, _roles

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
OPEN = ("assigned", "in_progress")


class LibraryPage(Page):
    requirementId: UUID | None = None
    category: Literal["functional", "negative", "boundary", "edge"] | None = None
    # "open": in a run that is not finished. "none": in no open run.
    assignment: Literal["open", "none"] | None = None


class RunPage(Page):
    state: Literal["assigned", "in_progress", "completed"] | None = None
    mine: bool = False


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assigneeId: UUID
    caseVersionIds: list[UUID] = Field(min_length=1, max_length=200)
    # M12. A regression run must list exactly the scope's included revisions.
    scopeId: UUID | None = None


class AssignmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assigneeId: UUID


class StepInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    runCaseId: UUID
    stepId: UUID
    status: Literal["passed", "failed", "blocked", "skipped"]
    # Required for passed and failed. Blocked and skipped need a reason instead.
    actual: Note | None = None
    reason: Note | None = None


class CompletionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _tester(db, actor, project_id):
    _, membership, roles = _member(db, actor, project_id, write=True)
    if "tester" not in roles:
        raise Problem(403, "tester_required")
    return membership


def _involved(db, case):
    """Users who built, judged or reconciled this case or its requirement. They never test it."""
    requirement = db.get(Requirement, case.requirement_id)
    reviewed = select(CaseReview.id).join(Validation, Validation.id == CaseReview.validation_id).where(
        Validation.case_id == case.id)
    members = set(db.scalars(select(CaseVersion.editor_id).where(CaseVersion.case_id == case.id)))
    members |= set(db.scalars(select(Validation.requested_by).where(Validation.case_id == case.id)))
    members |= set(db.scalars(select(CaseReview.submitted_by).where(CaseReview.id.in_(reviewed))))
    members |= set(db.scalars(select(CaseAssessment.reviewer_id).where(CaseAssessment.review_id.in_(reviewed))))
    members |= set(db.scalars(select(CaseDecision.reviewer_id).where(CaseDecision.review_id.in_(reviewed))))
    members |= set(db.scalars(select(ImpactReconciliation.reviewer_id).join(
        ImpactCheck, ImpactCheck.id == ImpactReconciliation.impact_id).where(ImpactCheck.case_id == case.id)))
    members |= set(db.scalars(select(ReviewDecision.reviewer_id).where(
        ReviewDecision.requirement_id == requirement.id)))
    users = set(db.scalars(select(Membership.user_id).where(Membership.id.in_(members)))) if members else set()
    return users | _contributors(db, requirement) | {case.created_by}


def _assignee(db, project_id, assignee_id, cases, pointer):
    assignee = db.scalar(select(Membership).where(Membership.project_id == project_id, Membership.id == assignee_id,
                                                  Membership.status == "active"))
    if assignee is None or "tester" not in _roles(db, [assignee.id])[assignee.id]:
        raise Problem(422, "assignee_not_tester", errors=[{"pointer": "/assigneeId", "code": "not_tester"}])
    blocked = [index for index, case in enumerate(cases) if assignee.user_id in _involved(db, case)]
    if blocked:
        raise Problem(403, "tester_not_independent",
                      errors=[{"pointer": pointer(index), "code": "tester_involved"} for index in blocked])
    return assignee


def _current_baseline(db, project_id):
    return db.scalar(select(Baseline.id).where(Baseline.project_id == project_id, Baseline.superseded_at.is_(None)))


def _load(db, project_id, run_id, *, lock=False):
    statement = select(TestRun).where(TestRun.project_id == project_id, TestRun.id == run_id)
    run = db.scalar(statement.with_for_update() if lock else statement)
    if run is None:
        raise Problem(404, "run_not_found")
    return run


def _tag(run):
    return tag("run", run, {"run": str(run.id)})


def _results(db, run):
    """Every attempt per (run case, step), oldest first."""
    history = {}
    for item in db.scalars(select(StepResult).where(StepResult.run_id == run.id).order_by(StepResult.attempt)):
        history.setdefault((item.run_case_id, item.step_id), []).append(item)
    return history


def _totals(statuses):
    totals = {"steps": len(statuses), "passed": 0, "failed": 0, "blocked": 0, "skipped": 0, "unrecorded": 0}
    for status in statuses:
        totals[status or "unrecorded"] += 1
    return totals


def _outcome(totals):
    if totals["failed"]:
        return "failed"
    # Blocked, skipped and unrecorded steps prevent a complete pass.
    return "passed" if totals["passed"] == totals["steps"] else "incomplete"


def _run_cases(db, run):
    return db.scalars(select(RunCase).where(RunCase.run_id == run.id).order_by(RunCase.ordinal)).all()


def _body(db, run, membership):
    names = _names(db, {run.requested_by, run.assigned_to})
    recorders = {}
    history = _results(db, run)
    approved = set(db.scalars(reviews.approved_versions(run.project_id)))
    current = _current_baseline(db, run.project_id)
    baseline = db.get(Baseline, run.baseline_id)
    cases, statuses = [], []
    for entry in _run_cases(db, run):
        case = db.get(TestCase, entry.case_id)
        version = db.get(CaseVersion, entry.case_version_id)
        steps = []
        for step in db.scalars(select(TestStep).where(TestStep.case_version_id == version.id)
                               .order_by(TestStep.ordinal)):
            assertion = db.scalar(select(Assertion).where(Assertion.step_id == step.id))
            attempts = history.get((entry.id, step.id), [])
            recorders.update((item.recorded_by, None) for item in attempts)
            statuses.append(attempts[-1].status if attempts else None)
            steps.append({"stepId": str(step.id), "ordinal": step.ordinal, "action": step.action,
                          "testData": step.test_data, "expected": assertion.expected, "attempts": attempts})
        cases.append({"runCaseId": str(entry.id), "caseId": str(case.id), "caseCode": case.code,
                      "caseVersionId": str(version.id), "revision": version.revision, "title": version.title,
                      "preconditions": version.preconditions, "approved": version.id in approved, "steps": steps})
    names |= _names(db, set(recorders))
    evidence = {}
    for item in db.scalars(select(Artifact).join(StepResult).where(
            Artifact.project_id == run.project_id, StepResult.run_id == run.id)):
        try:
            execution.reveal(item)
            evidence[item.result_id] = "Verified status receipt · " + item.digest[:12]
        except Problem:
            evidence[item.result_id] = "Evidence unavailable"
    from app.defects import defects_by_result  # M09 imports this module.
    defects = defects_by_result(db, [step["attempts"][-1].id for case in cases for step in case["steps"]
                                     if step["attempts"]])
    for case in cases:
        for step in case["steps"]:
            step["_attempts"] = step["attempts"]
            attempts = [{"id": str(item.id), "receipt": evidence.get(item.id), "attempt": item.attempt, "status": item.status,
                         "expected": item.expected, "actual": item.actual, "reason": item.reason,
                         "recordedBy": names.get(item.recorded_by), "createdAt": item.created_at.isoformat()}
                        for item in step["attempts"]]
            step["attempts"] = attempts
            step["result"] = attempts[-1] if attempts else None
            # M09. The open defect drafted from the current result, if any.
            step["defect"] = defects.get(step_attempts[-1].id) if (step_attempts := step["_attempts"]) else None
            del step["_attempts"]
    source = db.scalar(select(Referral.attempt_id).where(Referral.run_id == run.id))
    open_ = run.state in OPEN and run.baseline_id == current
    return {
        "id": str(run.id), "code": run.code, "channel": run.channel, "state": run.state, "outcome": run.outcome,
        "baseline": {"id": str(baseline.id), "sequence": baseline.sequence_no, "current": baseline.id == current},
        "requestedBy": {"membershipId": str(run.requested_by), "displayName": names.get(run.requested_by)},
        "assignee": {"membershipId": str(run.assigned_to), "displayName": names.get(run.assigned_to)},
        "createdAt": run.created_at.isoformat(),
        "finishedAt": run.finished_at.isoformat() if run.finished_at else None,
        "totals": _totals(statuses), "summary": run.summary,
        "scope": {"id": str(scope.id), "code": scope.code} if (scope := run.scope_id and db.get(RegressionScope, run.scope_id))
        else None,
        "viewer": {"canRecord": open_ and membership.id == run.assigned_to,
                   "canReassign": open_ and run.state == "assigned",
                   # M09. The assignee drafts defects from failed steps while the baseline is current.
                   "canReport": baseline.id == current and membership.id == run.assigned_to},
        "cases": cases,
        "evidence": "status_receipt", "sourceAttempt": str(source) if source else None,
    }


def _summary(db, run):
    names = _names(db, {run.assigned_to})
    return {"id": str(run.id), "code": run.code, "state": run.state, "outcome": run.outcome,
            "assignee": {"membershipId": str(run.assigned_to), "displayName": names.get(run.assigned_to)},
            "caseCount": db.scalar(select(func.count()).select_from(RunCase).where(RunCase.run_id == run.id)),
            "baselineId": str(run.baseline_id), "createdAt": run.created_at.isoformat(),
            "finishedAt": run.finished_at.isoformat() if run.finished_at else None}


def _open_runs(version_ids):
    return (select(RunCase.case_version_id, func.count()).join(TestRun, TestRun.id == RunCase.run_id)
            .where(RunCase.case_version_id.in_(version_ids), TestRun.state.in_(OPEN))
            .group_by(RunCase.case_version_id))


@router.get("/manual-library", operation_id="listManualLibrary")
def list_library(projectId: UUID, db: Db, actor: Actor, page: Annotated[LibraryPage, Query()]):
    """FR-M07.01. Only revisions approved on the current baseline, so stale ones never appear."""
    _member(db, actor, projectId)
    approved = reviews.approved_versions(projectId)
    statement = (select(TestCase, CaseVersion, Requirement.code)
                 .join(CaseVersion, CaseVersion.case_id == TestCase.id)
                 .join(Requirement, Requirement.id == TestCase.requirement_id)
                 .where(TestCase.project_id == projectId, CaseVersion.id.in_(approved)))
    if page.requirementId:
        statement = statement.where(TestCase.requirement_id == page.requirementId)
    if page.category:
        statement = statement.where(CaseVersion.category == page.category)
    planned = select(RunCase.case_version_id).join(TestRun, TestRun.id == RunCase.run_id).where(
        TestRun.state.in_(OPEN))
    if page.assignment == "open":
        statement = statement.where(CaseVersion.id.in_(planned))
    elif page.assignment == "none":
        statement = statement.where(CaseVersion.id.not_in(planned))
    rows, cursor, total = page.rows(db, statement, TestCase, TestCase.code + " " + CaseVersion.title,
                                    ("manual-library", projectId, page.requirementId, page.category,
                                     page.assignment), include_total=True)
    # Planned counts include open runs only. Finished runs are history, not plans.
    counts = dict(db.execute(_open_runs([version.id for _, version, _ in rows])).all()) if rows else {}
    return {"items": [{"caseId": str(case.id), "caseCode": case.code, "requirementCode": code,
                       "caseVersionId": str(version.id), "revision": version.revision, "title": version.title,
                       "category": version.category, "priority": version.priority,
                       "openRuns": counts.get(version.id, 0)} for case, version, code in rows],
            "nextCursor": cursor, "total": total}


@router.get("/testers", operation_id="listTesters")
def list_testers(projectId: UUID, db: Db, actor: Actor):
    """FR-M07.02. Testers choose an assignee without the administrator-only membership list."""
    _tester(db, actor, projectId)
    members = db.execute(select(Membership.id, User.display_name).join(User, User.id == Membership.user_id).where(
        Membership.project_id == projectId, Membership.status == "active").order_by(User.display_name)).all()
    roles = _roles(db, [membership_id for membership_id, _ in members]) if members else {}
    return {"items": [{"membershipId": str(membership_id), "displayName": name}
                      for membership_id, name in members if "tester" in roles[membership_id]]}


@router.get("/runs", operation_id="listRuns")
def list_runs(projectId: UUID, db: Db, actor: Actor, page: Annotated[RunPage, Query()]):
    _, membership, _ = _member(db, actor, projectId)
    statement = select(TestRun).where(TestRun.project_id == projectId)
    if page.state:
        statement = statement.where(TestRun.state == page.state)
    if page.mine:
        statement = statement.where(TestRun.assigned_to == membership.id)
    rows, cursor = page.rows(db, statement, TestRun, TestRun.code,
                             ("runs", projectId, page.state, page.mine and str(membership.id)))
    return {"items": [_summary(db, run) for run, in rows], "nextCursor": cursor}


@router.get("/runs/{runId}", operation_id="getRun")
def get_run(projectId: UUID, runId: UUID, response: Response, db: Db, actor: Actor):
    _, membership, _ = _member(db, actor, projectId)
    run = _load(db, projectId, runId)
    response.headers["ETag"] = _tag(run)
    return _body(db, run, membership)


def _finish(write, response, db, action, run, membership, *, created=False):
    db.flush()
    body = _body(db, run, membership)
    return write.finish(response, action, run, body, kind="run", project_id=run.project_id, created=created,
                        etag=_tag(run), location=f"/api/v1/projects/{run.project_id}/runs/{run.id}")


@router.post("/manual-runs", status_code=201, operation_id="createManualRun")
def create_run(projectId: UUID, payload: RunInput, request: Request, response: Response, db: Db, actor: Actor):
    """FR-M07.02. Binds the exact approved revisions. A newer or unapproved revision is refused."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    membership = _tester(db, actor, projectId)
    # Serialize with baseline activation so the run never binds a replaced baseline.
    lock_baseline(db, projectId)
    if len(set(payload.caseVersionIds)) != len(payload.caseVersionIds):
        raise Problem(422, "duplicate_case", errors=[{"pointer": "/caseVersionIds", "code": "duplicate"}])
    # A scope from a replaced baseline is invalid before any revision is checked.
    if payload.scopeId:
        from app.regression import included_versions, load_scope  # M12 builds on this module.
        scope = load_scope(db, projectId, payload.scopeId)
        if scope.baseline_id != _current_baseline(db, projectId):
            raise Problem(409, "scope_invalidated")
        if set(payload.caseVersionIds) != included_versions(db, scope):
            raise Problem(409, "scope_mismatch", errors=[{"pointer": "/caseVersionIds", "code": "not_scope"}])
    approved = set(db.scalars(reviews.approved_versions(projectId)))
    stale = [{"pointer": f"/caseVersionIds/{index}", "code": "not_approved"}
             for index, item in enumerate(payload.caseVersionIds) if item not in approved]
    if stale:
        raise Problem(409, "case_not_approved", errors=stale)
    versions = [db.get(CaseVersion, item) for item in payload.caseVersionIds]
    cases = [db.get(TestCase, version.case_id) for version in versions]
    if len({case.id for case in cases}) != len(cases):
        raise Problem(422, "duplicate_case", errors=[{"pointer": "/caseVersionIds", "code": "duplicate"}])
    assignee = _assignee(db, projectId, payload.assigneeId, cases, lambda index: f"/caseVersionIds/{index}")
    run = assign(db, projectId, membership, assignee, versions, cases, payload.scopeId)
    return _finish(write, response, db, "run.created", run, membership, created=True)


def assign(db, projectId, membership, assignee, versions, cases, scope_id=None):
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("run-code", projectId))[:8], signed=True))))
    count = db.scalar(select(func.count()).select_from(TestRun).where(TestRun.project_id == projectId))
    run = TestRun(id=uuid4(), project_id=projectId, code=f"RUN-{count + 1}",
                  baseline_id=_current_baseline(db, projectId), requested_by=membership.id,
                  assigned_to=assignee.id, scope_id=scope_id)
    db.add(run)
    db.flush()
    db.add_all(RunCase(project_id=projectId, run_id=run.id, case_id=case.id, case_version_id=version.id,
                       ordinal=index) for index, (case, version) in enumerate(zip(cases, versions), start=1))
    return run


def _open(db, project_id, run):
    if run.state == "completed":
        raise Problem(409, "run_completed")
    if run.baseline_id != _current_baseline(db, project_id):
        raise Problem(409, "baseline_superseded")


@router.put("/runs/{runId}/assignment", operation_id="reassignRun")
def reassign_run(projectId: UUID, runId: UUID, payload: AssignmentInput, request: Request, response: Response,
                 db: Db, actor: Actor):
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    membership = _tester(db, actor, projectId)
    lock_baseline(db, projectId)
    run = _load(db, projectId, runId, lock=True)
    check_version(write.match, _tag(run))
    _open(db, projectId, run)
    if run.state != "assigned":
        raise Problem(409, "run_started")
    cases = [db.get(TestCase, entry.case_id) for entry in _run_cases(db, run)]
    assignee = _assignee(db, projectId, payload.assigneeId, cases, lambda _: "/assigneeId")
    source_operator = db.scalar(select(Execution.requested_by).select_from(Referral)
                                .join(Attempt, Attempt.id == Referral.attempt_id)
                                .join(Execution, Execution.id == Attempt.job_id)
                                .where(Referral.project_id == projectId, Referral.run_id == run.id))
    if assignee.id == source_operator:
        raise Problem(403, "tester_not_independent",
                      errors=[{"pointer": "/assigneeId", "code": "tester_involved"}])
    if assignee.id != run.assigned_to:
        run.assigned_to = assignee.id
        run.version += 1
    return _finish(write, response, db, "run.reassigned", run, membership)


@router.post("/runs/{runId}/step-results", status_code=201, operation_id="recordStepResult")
def record_step(projectId: UUID, runId: UUID, payload: StepInput, request: Request, response: Response,
                db: Db, actor: Actor):
    """FR-M07.03. Stores the expected text shown to the tester with their actual result."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    membership = _tester(db, actor, projectId)
    lock_baseline(db, projectId)
    run = _load(db, projectId, runId, lock=True)
    if run.assigned_to != membership.id:
        raise Problem(403, "not_assignee")
    _open(db, projectId, run)
    if payload.status in ("passed", "failed"):
        if payload.actual is None:
            raise Problem(422, "actual_required", errors=[{"pointer": "/actual", "code": "required"}])
        if payload.reason is not None:
            raise Problem(422, "reason_not_allowed", errors=[{"pointer": "/reason", "code": "not_allowed"}])
    else:
        if payload.reason is None:
            raise Problem(422, "reason_required", errors=[{"pointer": "/reason", "code": "required"}])
        if payload.actual is not None:
            raise Problem(422, "actual_not_allowed", errors=[{"pointer": "/actual", "code": "not_allowed"}])
    entry = db.scalar(select(RunCase).where(RunCase.run_id == run.id, RunCase.id == payload.runCaseId))
    step = entry and db.scalar(select(TestStep).where(TestStep.id == payload.stepId,
                                                      TestStep.case_version_id == entry.case_version_id))
    if step is None:
        raise Problem(422, "step_not_in_run", errors=[{"pointer": "/stepId", "code": "not_in_run"}])
    assertion = db.scalar(select(Assertion).where(Assertion.step_id == step.id))
    attempt = db.scalar(select(func.count()).select_from(StepResult).where(
        StepResult.run_case_id == entry.id, StepResult.step_id == step.id)) + 1
    db.add(StepResult(project_id=projectId, run_id=run.id, run_case_id=entry.id, step_id=step.id, attempt=attempt,
                      status=payload.status, expected=assertion.expected, actual=payload.actual,
                      reason=payload.reason, recorded_by=membership.id))
    if run.state == "assigned":
        run.state = "in_progress"
    run.version += 1
    return _finish(write, response, db, "run.step_recorded", run, membership, created=True)


@router.post("/runs/{runId}/completions", operation_id="completeRun")
def complete_run(projectId: UUID, runId: UUID, payload: CompletionInput, request: Request, response: Response,
                 db: Db, actor: Actor):
    """FR-M07.05. Stores the outcome and every unresolved step. Finished runs stay readable."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    membership = _tester(db, actor, projectId)
    lock_baseline(db, projectId)
    run = _load(db, projectId, runId, lock=True)
    if run.assigned_to != membership.id:
        raise Problem(403, "not_assignee")
    check_version(write.match, _tag(run))
    _open(db, projectId, run)
    history = _results(db, run)
    statuses, unresolved = [], []
    for entry in _run_cases(db, run):
        code = db.scalar(select(TestCase.code).where(TestCase.id == entry.case_id))
        for step in db.scalars(select(TestStep).where(TestStep.case_version_id == entry.case_version_id)
                               .order_by(TestStep.ordinal)):
            attempts = history.get((entry.id, step.id))
            status = attempts[-1].status if attempts else None
            statuses.append(status)
            if status != "passed":
                unresolved.append({"caseCode": code, "runCaseId": str(entry.id), "stepId": str(step.id),
                                   "step": step.ordinal, "status": status or "unrecorded"})
    totals = _totals(statuses)
    run.state, run.outcome = "completed", _outcome(totals)
    run.summary = {"totals": totals, "unresolved": unresolved}
    run.finished_at = func.now()
    run.version += 1
    db.flush()
    db.refresh(run)
    return _finish(write, response, db, "run.completed", run, membership)


class EvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resultId: UUID
    status: Literal["passed", "failed", "skipped", "blocked"]


@router.post("/runs/{runId}/artifacts", operation_id="attachRunEvidence")
def attach_evidence(projectId: UUID, runId: UUID, payload: EvidenceInput, request: Request,
                    response: Response, db: Db, actor: Actor):
    import json
    from app.defects import _latest
    member = _tester(db, actor, projectId)
    run = _load(db, projectId, runId, lock=True)
    if run.assigned_to != member.id:
        raise Problem(403, "not_assignee")
    write = Write(db, request, actor, payload)
    if write.replay(response):
        response.headers["ETag"] = _tag(run)
        return _body(db, run, member)
    check_version(write.match, _tag(run))
    lock_baseline(db, projectId)
    _open(db, projectId, run)
    result = db.scalar(select(StepResult).where(StepResult.id == payload.resultId,
        StepResult.run_id == run.id, StepResult.project_id == projectId))
    if (not result or result.recorded_by != member.id or _latest(db, result).id != result.id
            or result.status != payload.status):
        raise Problem(409, "source_changed")
    if db.scalar(select(Artifact.id).where(Artifact.result_id == result.id)):
        raise Problem(409, "already_attached")
    data = json.dumps(dict(status=result.status, attempt=result.attempt, step=str(result.step_id),
                           observed=result.created_at.isoformat()), sort_keys=True).encode()
    execution.retain(db, projectId, "application/json", data, result=result.id)
    run.version += 1
    return _finish(write, response, db, "evidence.attached", run, member)


def latest_runs(db, version_ids, baseline_id):
    """FR-M06.02. Newest run per case revision on one baseline. Open runs show no outcome."""
    rows = db.execute(select(RunCase, TestRun).join(TestRun, TestRun.id == RunCase.run_id)
                      .where(RunCase.case_version_id.in_(version_ids), TestRun.baseline_id == baseline_id)
                      .order_by(TestRun.created_at, TestRun.id)).all() if version_ids else []
    latest = {}
    for entry, run in rows:
        latest[entry.case_version_id] = (entry, run)
    result = {}
    for version_id, (entry, run) in latest.items():
        # Defects drafted from this case's failures in the run. Withdrawn drafts are history only.
        defects = db.execute(select(Defect.id, Defect.code, Defect.state)
                             .join(StepResult, StepResult.id == Defect.step_result_id)
                             .where(StepResult.run_case_id == entry.id, Defect.state != "withdrawn")
                             .order_by(Defect.created_at, Defect.id)).all()
        result[version_id] = {"id": str(run.id), "code": run.code, "state": run.state, "outcome": run.outcome,
                              "defects": [{"id": str(id_), "code": code, "state": state}
                                          for id_, code, state in defects]}
    return result
