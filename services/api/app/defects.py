"""M09 defect reports, manual paths (FR-M09.01, FR-M09.02, FR-M09.04).

A tester who was assigned a run drafts a defect from the latest failed attempt of one step. The
draft starts from the recorded expected and actual results and the case steps up to the failure.
Its author edits it, then confirms or withdraws it. Confirmation rechecks that the source is still
the step's latest failed attempt, on the current baseline, and that the author is still a tester.
Severity and priority are required to confirm. Confirmed and withdrawn defects never change again.

AI wording (FR-M09.03) stays disabled until D3 allows model calls. Evidence files wait for D4, so
the recorded actual result is the evidence. Severity uses a provisional local scale that gates
nothing until release decisions exist.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select

from app.auth import Db, current_user
from app.core import Problem
from app.models import (
    Referral, Artifact, CaseVersion, Defect, RunCase, StepResult, TestCase, TestRun, TestStep, User,
)
from app.protocol import Page, Write, check_version, digest, tag
from app.requirements import _replay
from app.runs import _current_baseline
from app.validations import _names, lock_baseline
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Severity = Literal["critical", "major", "minor", "trivial"]
Priority = Literal["low", "medium", "high", "critical"]


class DefectPage(Page):
    state: Literal["draft", "confirmed", "withdrawn"] | None = None
    severity: Severity | None = None
    runId: UUID | None = None


class DraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stepResultId: UUID
    severity: Severity | None = None
    priority: Priority | None = None


class DefectInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: Title
    reproduction: Text
    expected: Text
    actual: Text
    severity: Severity | None
    priority: Priority | None


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _tester(db, actor, project_id):
    _, membership, roles = _member(db, actor, project_id, write=True)
    if "tester" not in roles:
        raise Problem(403, "tester_required")
    return membership, roles


def _load(db, project_id, defect_id, *, lock=False):
    statement = select(Defect).where(Defect.project_id == project_id, Defect.id == defect_id)
    defect = db.scalar(statement.with_for_update() if lock else statement)
    if defect is None:
        raise Problem(404, "defect_not_found")
    return defect


def _tag(defect):
    return tag("defect", defect, {"defect": str(defect.id)})


def _latest(db, result):
    """The newest attempt for the same step in the same run case."""
    return db.scalar(select(StepResult).where(StepResult.run_case_id == result.run_case_id,
                                              StepResult.step_id == result.step_id)
                     .order_by(StepResult.attempt.desc()).limit(1))


def _blockers(db, defect, result, run):
    """Reasons the source can no longer support a confirmation. Empty means the source still holds."""
    blockers = []
    latest = _latest(db, result)
    if latest.id != result.id or result.status != "failed":
        blockers.append("source_changed")
    if run.baseline_id != _current_baseline(db, defect.project_id):
        blockers.append("baseline_superseded")
    return blockers


def _missing(defect):
    return [field for field in ("severity", "priority") if getattr(defect, field) is None]


def _source(db, result, run):
    entry = db.get(RunCase, result.run_case_id)
    case = db.get(TestCase, entry.case_id)
    version = db.get(CaseVersion, entry.case_version_id)
    step = db.get(TestStep, result.step_id)
    return {"runId": str(run.id), "runCode": run.code, "runCaseId": str(entry.id), "caseId": str(case.id),
            "caseCode": case.code, "caseVersionId": str(version.id), "revision": version.revision,
            "stepId": str(step.id), "step": step.ordinal, "stepResultId": str(result.id), "attempt": result.attempt,
            "status": result.status, "actual": result.actual, "recordedAt": result.created_at.isoformat()}


def _person(names, membership_id):
    return {"membershipId": str(membership_id), "displayName": names.get(membership_id)} if membership_id else None


def _receipt_status(db, result):
    from app.execution import reveal
    item = db.scalar(select(Artifact).where(Artifact.result_id == result.id, Artifact.project_id == result.project_id))
    if not item:
        return "disabled"
    try:
        reveal(item)
        return "verified"
    except Problem:
        return "unavailable"


def _body(db, defect, membership, roles):
    result = db.get(StepResult, defect.step_result_id)
    run = db.get(TestRun, defect.run_id)
    names = _names(db, {defect.author_id, defect.confirmed_by, defect.withdrawn_by} - {None})
    blockers = _blockers(db, defect, result, run) if defect.state == "draft" else []
    editable = defect.state == "draft" and membership.id == defect.author_id and "tester" in roles
    return {
        "id": str(defect.id), "code": defect.code, "state": defect.state, "summary": defect.summary,
        "reproduction": defect.reproduction, "expected": defect.expected, "actual": defect.actual,
        "severity": defect.severity, "priority": defect.priority, "author": _person(names, defect.author_id),
        "confirmedBy": _person(names, defect.confirmed_by),
        "confirmedAt": defect.confirmed_at.isoformat() if defect.confirmed_at else None,
        "withdrawnBy": _person(names, defect.withdrawn_by),
        "withdrawnAt": defect.withdrawn_at.isoformat() if defect.withdrawn_at else None,
        "createdAt": defect.created_at.isoformat(), "source": _source(db, result, run),
        "missing": _missing(defect) if defect.state == "draft" else [], "blockers": blockers,
        "viewer": {"canEdit": editable, "canConfirm": editable and not blockers and not _missing(defect),
                   "canWithdraw": editable},
        # Recheck the sealed status record on each read.
        "suggestions": "disabled", "evidence": _receipt_status(db, result),
    }


def _summary(defect, case_code, step):
    return {"id": str(defect.id), "code": defect.code, "state": defect.state, "summary": defect.summary,
            "severity": defect.severity, "priority": defect.priority, "caseCode": case_code, "step": step,
            "runId": str(defect.run_id), "createdAt": defect.created_at.isoformat()}


def _finish(write, response, db, action, defect, membership, roles, *, created=False):
    db.flush()
    body = _body(db, defect, membership, roles)
    return write.finish(response, action, defect, body, kind="defect", project_id=defect.project_id,
                        created=created, etag=_tag(defect),
                        location=f"/api/v1/projects/{defect.project_id}/defects/{defect.id}")


def _reproduction(db, result):
    entry = db.get(RunCase, result.run_case_id)
    version = db.get(CaseVersion, entry.case_version_id)
    failed = db.get(TestStep, result.step_id)
    steps = db.scalars(select(TestStep).where(TestStep.case_version_id == version.id,
                                             TestStep.ordinal <= failed.ordinal).order_by(TestStep.ordinal)).all()
    lines = [f"Preconditions: {version.preconditions}"] if version.preconditions else []
    attempt = db.scalar(select(Referral.attempt_id).where(Referral.run_id == result.run_id))
    if attempt:
        lines.insert(0, f"Reproduction of worker attempt {attempt}")
    for step in steps:
        data = ", ".join(f"{item['name']} = {item['value']}" for item in step.test_data or [])
        lines.append(f"{step.ordinal}. {step.action}" + (f" ({data})" if data else ""))
    return "\n".join(lines)


def defects_by_result(db, result_ids):
    """Open (not withdrawn) defects per step result, for run and trace links."""
    if not result_ids:
        return {}
    rows = db.scalars(select(Defect).where(Defect.step_result_id.in_(result_ids), Defect.state != "withdrawn"))
    return {row.step_result_id: {"id": str(row.id), "code": row.code, "state": row.state} for row in rows}


@router.get("/defects", operation_id="listDefects")
def list_defects(projectId: UUID, db: Db, actor: Actor, page: Annotated[DefectPage, Query()]):
    """FR-M09.01. Project members see this project's drafts and confirmed defects only."""
    _member(db, actor, projectId)
    statement = (select(Defect, TestCase.code, TestStep.ordinal)
                 .join(StepResult, StepResult.id == Defect.step_result_id)
                 .join(RunCase, RunCase.id == StepResult.run_case_id)
                 .join(TestCase, TestCase.id == RunCase.case_id)
                 .join(TestStep, TestStep.id == StepResult.step_id)
                 .where(Defect.project_id == projectId))
    if page.state:
        statement = statement.where(Defect.state == page.state)
    if page.severity:
        statement = statement.where(Defect.severity == page.severity)
    if page.runId:
        statement = statement.where(Defect.run_id == page.runId)
    rows, cursor, total = page.rows(db, statement, Defect, Defect.code + " " + Defect.summary,
                                    ("defects", projectId, page.state, page.severity, page.runId), include_total=True)
    return {"items": [_summary(defect, code, ordinal) for defect, code, ordinal in rows], "nextCursor": cursor,
            "total": total}


@router.get("/defects/{defectId}", operation_id="getDefect")
def get_defect(projectId: UUID, defectId: UUID, response: Response, db: Db, actor: Actor):
    _, membership, roles = _member(db, actor, projectId)
    defect = _load(db, projectId, defectId)
    response.headers["ETag"] = _tag(defect)
    return _body(db, defect, membership, roles)


@router.post("/defects", status_code=201, operation_id="createDefect")
def create_defect(projectId: UUID, payload: DraftInput, request: Request, response: Response, db: Db, actor: Actor):
    """FR-M09.02. The run's assignee drafts from the latest failed attempt of a step."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    membership, roles = _tester(db, actor, projectId)
    lock_baseline(db, projectId)
    result = db.scalar(select(StepResult).where(StepResult.project_id == projectId,
                                                StepResult.id == payload.stepResultId))
    if result is None:
        raise Problem(404, "step_result_not_found")
    run = db.get(TestRun, result.run_id)
    if run.assigned_to != membership.id:
        raise Problem(403, "not_assignee")
    if result.status != "failed":
        raise Problem(409, "step_not_failed", errors=[{"pointer": "/stepResultId", "code": "not_failed"}])
    if _latest(db, result).id != result.id:
        raise Problem(409, "source_changed", errors=[{"pointer": "/stepResultId", "code": "not_latest"}])
    if run.baseline_id != _current_baseline(db, projectId):
        raise Problem(409, "baseline_superseded")
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("defect-code", projectId))[:8], signed=True))))
    if db.scalar(select(Defect.id).where(Defect.step_result_id == result.id, Defect.state != "withdrawn")):
        raise Problem(409, "defect_exists")
    count = db.scalar(select(func.count()).select_from(Defect).where(Defect.project_id == projectId))
    case = db.get(TestCase, db.get(RunCase, result.run_case_id).case_id)
    step = db.get(TestStep, result.step_id)
    defect = Defect(id=uuid4(), project_id=projectId, code=f"BUG-{count + 1}", run_id=run.id,
                    step_result_id=result.id, author_id=membership.id,
                    summary=f"{case.code} step {step.ordinal} failed", reproduction=_reproduction(db, result),
                    expected=result.expected, actual=result.actual, severity=payload.severity,
                    priority=payload.priority)
    db.add(defect)
    return _finish(write, response, db, "defect.drafted", defect, membership, roles, created=True)


def _editable(db, actor, project_id, defect_id, write):
    membership, roles = _tester(db, actor, project_id)
    lock_baseline(db, project_id)
    defect = _load(db, project_id, defect_id, lock=True)
    check_version(write.match, _tag(defect))
    if defect.state != "draft":
        raise Problem(409, "defect_closed")
    if defect.author_id != membership.id:
        raise Problem(403, "not_author")
    return defect, membership, roles


@router.put("/defects/{defectId}", operation_id="replaceDefect")
def replace_defect(projectId: UUID, defectId: UUID, payload: DefectInput, request: Request, response: Response,
                   db: Db, actor: Actor):
    """FR-M09.02. The author edits a draft. The source failure never changes."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    defect, membership, roles = _editable(db, actor, projectId, defectId, write)
    values = payload.model_dump()
    if any(getattr(defect, key) != value for key, value in values.items()):
        for key, value in values.items():
            setattr(defect, key, value)
        defect.version += 1
    return _finish(write, response, db, "defect.edited", defect, membership, roles)


@router.post("/defects/{defectId}/confirmations", operation_id="confirmDefect")
def confirm_defect(projectId: UUID, defectId: UUID, payload: DecisionInput, request: Request, response: Response,
                   db: Db, actor: Actor):
    """FR-M09.04. Rechecks the source and access, then records the human confirmation."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    defect, membership, roles = _editable(db, actor, projectId, defectId, write)
    if missing := _missing(defect):
        raise Problem(422, "defect_incomplete", errors=[{"pointer": "/" + field, "code": "required"}
                                                        for field in missing])
    result = db.get(StepResult, defect.step_result_id)
    if blockers := _blockers(db, defect, result, db.get(TestRun, defect.run_id)):
        raise Problem(409, blockers[0])
    defect.state, defect.confirmed_by, defect.confirmed_at = "confirmed", membership.id, datetime.now(UTC)
    defect.version += 1
    return _finish(write, response, db, "defect.confirmed", defect, membership, roles)


@router.post("/defects/{defectId}/withdrawals", operation_id="withdrawDefect")
def withdraw_defect(projectId: UUID, defectId: UUID, payload: DecisionInput, request: Request, response: Response,
                    db: Db, actor: Actor):
    """FR-M09.04 alternative. The author withdraws a draft. It stays readable as history."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    defect, membership, roles = _editable(db, actor, projectId, defectId, write)
    defect.state, defect.withdrawn_by, defect.withdrawn_at = "withdrawn", membership.id, datetime.now(UTC)
    defect.version += 1
    return _finish(write, response, db, "defect.withdrawn", defect, membership, roles)


@router.post("/defects/{defectId}/suggestions", operation_id="suggestDefectWording")
def suggest_wording(projectId: UUID, defectId: UUID, db: Db, actor: Actor):
    """FR-M09.03. Always refused until D3 allows model calls. The manual draft stays available."""
    _member(db, actor, projectId)
    _load(db, projectId, defectId)
    raise Problem(403, "ai_disabled")
