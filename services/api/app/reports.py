"""M16 report generation as protected previews (FR-M16.01 to FR-M16.03).

A member binds one of four templates to an exact baseline. The server assembles the sections from
the same records as the trace, runs, defects and readiness pages, and freezes them as a snapshot
with its time, author and hash. Reopening a snapshot shows what was seen then, and says whether its
baseline has since been replaced. Planned and executed totals stay separate, missing evidence is
unavailable with a reason, and no score is ever inferred (QR-05). Only recent, current, administrator-owned aggregate summaries support local export.
Publication remains disabled. Analyst grants are undecided (D2), so any project
member may preview, as with the trace matrix.
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.auth import Db, current_user
from app.core import Problem, audit
from app.models import Execution, Attempt, Baseline, Defect, ReportSnapshot, RunCase, TestRun, User
from app.protocol import Page, Write, digest, tag
from app.readiness import readiness_body
from app.requirements import _replay
from app.trace import assemble
from app.validations import _names, lock_baseline
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Template = Literal["test_summary", "defects", "coverage", "readiness"]
TITLES = {"test_summary": "Test summary", "defects": "Defects", "coverage": "Requirement coverage",
          "readiness": "Release readiness"}
DISTRIBUTION = {"status": "disabled", "reason": "distribution_policy_required", "decision": "D7"}


class ReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template: Template
    baselineId: UUID | None = None


def _text(value):
    return "" if value is None else str(value)


def _section(key, title, state, reason, columns, rows, figures=None, source_time=None, link=None):
    return {"key": key, "title": title, "state": state, "reason": reason, "figures": figures or {},
            "sourceTime": source_time.isoformat() if source_time else None, "link": link, "columns": columns,
            "rows": [{"cells": [_text(cell) for cell in cells], "link": target} for cells, target in rows]}


def _coverage(trace, fresh, reason):
    totals = trace["totals"]
    rows = [([entry["code"], entry["title"], entry["revision"], len(entry["clauses"]),
              sum(not clause["covered"] for clause in entry["clauses"]), len(entry["cases"]),
              sum(case["state"] == "approved" for case in entry["cases"])], "trace") for entry in trace["requirements"]]
    return [_section("coverage", "Requirement coverage", fresh, reason,
                     ["Requirement", "Title", "Revision", "Clauses", "Uncovered", "Cases", "Approved"], rows,
                     {key: totals[key] for key in ("requirements", "clauses", "uncovered", "cases", "unresolved")},
                     link="trace")]


def _planned(trace, fresh, reason):
    totals = trace["totals"]
    rows = [([case["code"], case["title"], case["revision"], case["state"]], "cases/" + case["id"])
            for entry in trace["requirements"] for case in entry["cases"]]
    return _section("planned", "Planned cases", fresh, reason, ["Case", "Title", "Revision", "State"], rows,
                    {key: totals[key] for key in ("cases", "approved", "pending", "stale", "blocked")}, link="trace")


def _executed(db, project_id, baseline_id, fresh, reason):
    runs = db.scalars(select(TestRun).where(TestRun.project_id == project_id, TestRun.baseline_id == baseline_id)
                      .order_by(TestRun.created_at, TestRun.id)).all()
    counts = dict(db.execute(select(RunCase.run_id, func.count()).where(
        RunCase.run_id.in_([run.id for run in runs])).group_by(RunCase.run_id)).all()) if runs else {}
    finished = [run for run in runs if run.state == "completed"]
    executed = db.scalar(select(func.count(func.distinct(RunCase.case_version_id))).where(
        RunCase.run_id.in_([run.id for run in finished]))) if finished else 0
    figures = {"runs": len(runs), "open": len(runs) - len(finished), "casesExecuted": executed} | {
        outcome: sum(run.outcome == outcome for run in finished) for outcome in ("passed", "failed", "incomplete")}
    rows = [([run.code, run.state, run.outcome, counts.get(run.id, 0),
              run.finished_at.isoformat() if run.finished_at else None], "runs/" + str(run.id)) for run in runs]
    columns = ["Run", "State", "Outcome", "Cases", "Finished"]
    if not finished:
        # Open runs are planned work, never executed evidence.
        return _section("executed", "Executed runs", "unavailable", "no_completed_run", columns, rows, figures,
                        link="runs")
    return _section("executed", "Executed runs", fresh, reason, columns, rows, figures,
                    max(run.finished_at for run in finished), "runs")


def _defects(db, project_id, baseline_id, fresh, reason):
    defects = db.execute(select(Defect, TestRun.code).join(TestRun, TestRun.id == Defect.run_id).where(
        Defect.project_id == project_id, TestRun.baseline_id == baseline_id)
        .order_by(Defect.created_at, Defect.id)).all()
    figures = {state: sum(defect.state == state for defect, _ in defects) for state in ("draft", "confirmed", "withdrawn")}
    newest = max((defect.confirmed_at or defect.withdrawn_at or defect.created_at for defect, _ in defects), default=None)
    rows = [([defect.code, defect.summary, defect.state, defect.severity, defect.priority, run], "defects/" + str(defect.id))
            for defect, run in defects]
    return _section("defects", "Defects", fresh, reason, ["Defect", "Summary", "State", "Severity", "Priority", "Run"],
                    rows, figures, newest, "defects")


def _readiness(db, project_id, trace):
    body = readiness_body(db, project_id, trace=trace)
    gates = [([gate["label"], gate["state"], gate["reason"], ", ".join(gate["decisions"])], gate["link"])
             for gate in body["gates"]]
    blockers = [([item["kind"], item["count"]], item["link"]) for item in body["blockers"]]
    fresh = "available" if trace["baseline"]["current"] else "stale"
    reason = "derived" if trace["baseline"]["current"] else "baseline_superseded"
    return [
        _section("gates", "Gates", fresh, reason, ["Gate", "State", "Reason", "Decisions"], gates, link="readiness"),
        _section("blockers", "Blockers", fresh, reason, ["Blocker", "Count"], blockers,
                 {"blockers": sum(item["count"] for item in body["blockers"])}, link="readiness"),
        # No release policy exists (D5), so the snapshot records the withheld decision, never a verdict.
        _section("decision", "Release decision", "unavailable", "release_policy_required", ["Decision", "Reason"],
                 [([body["decision"]["state"], body["decision"]["reason"]], None)]),
    ]


def _assemble(db, project_id, template, baseline_id):
    trace = assemble(db, project_id, baseline_id)
    if trace["baseline"] is None:
        raise Problem(409, "baseline_required")
    baseline = UUID(trace["baseline"]["id"])
    current = trace["baseline"]["current"]
    fresh, reason = ("available", "derived") if current else ("stale", "baseline_superseded")
    if template == "coverage":
        sections = _coverage(trace, fresh, reason)
    elif template == "test_summary":
        sections = [_planned(trace, fresh, reason), _executed(db, project_id, baseline, fresh, reason),
                    _defects(db, project_id, baseline, fresh, reason)]
        attempts = db.execute(select(Execution, Attempt).join(Attempt).where(
            Execution.project_id == project_id, Execution.baseline_id == baseline,
            Attempt.finished.is_not(None)).order_by(Attempt.finished, Attempt.id)).all()
        if attempts:
            sections.append(_section("automation", "Automated attempts", fresh, reason,
                ["Profile", "Attempt", "Outcome", "Finished"],
                [([job.profile, attempt.id, attempt.outcome, attempt.finished.isoformat()], "execution")
                 for job, attempt in attempts],
                {state: sum(attempt.outcome == state for _, attempt in attempts)
                 for state in ("passed", "failed", "incomplete", "interrupted", "cancelled")},
                attempts[-1][1].finished, "execution"))
    elif template == "defects":
        sections = [_defects(db, project_id, baseline, fresh, reason)]
    else:
        sections = _readiness(db, project_id, trace)
    return baseline, {"sections": sections}


def can_save_local(snapshot, baseline, member, roles):
    return ("administrator" in roles and member.id == snapshot.created_by
            and snapshot.created_at + timedelta(hours=24) > datetime.now(UTC)
            and baseline.project_id == snapshot.project_id and baseline.superseded_at is None)


def _body(db, snapshot, member, roles):
    baseline = db.get(Baseline, snapshot.baseline_id)
    names = _names(db, {snapshot.created_by})
    current = baseline.superseded_at is None
    return {
        "id": str(snapshot.id), "code": snapshot.code, "template": snapshot.template,
        "title": TITLES[snapshot.template], "contentHash": snapshot.content_hash,
        "createdAt": snapshot.created_at.isoformat(),
        "createdBy": {"membershipId": str(snapshot.created_by), "displayName": names.get(snapshot.created_by)},
        "baseline": {"id": str(baseline.id), "sequence": baseline.sequence_no, "current": current},
        # Freshness is judged when the snapshot is opened. The snapshot itself never changes.
        "freshness": "current" if current else "baseline_superseded",
        "canSaveLocal": can_save_local(snapshot, baseline, member, roles),
        "score": None, "sections": snapshot.content["sections"], "distribution": DISTRIBUTION,
    }


def _receipt(snapshot):
    # Snapshots never change, so every representation is version 1.
    return SimpleNamespace(id=snapshot.id, version=1)


def _tag(snapshot):
    return tag("report-preview", _receipt(snapshot), {"report": str(snapshot.id)})


def _load(db, project_id, report_id):
    snapshot = db.scalar(select(ReportSnapshot).where(ReportSnapshot.project_id == project_id,
                                                      ReportSnapshot.id == report_id))
    if snapshot is None:
        raise Problem(404, "report_not_found")
    if snapshot.content_hash != digest("report-snapshot-v1", snapshot.template, snapshot.baseline_id, snapshot.content):
        raise Problem(409, "snapshot_corrupt")
    return snapshot


@router.get("/report-previews", operation_id="listReportPreviews")
def list_reports(projectId: UUID, db: Db, actor: Actor, page: Annotated[Page, Query()]):
    """FR-M16.02. Snapshot history, newest last unless sorted otherwise."""
    _member(db, actor, projectId)
    statement = select(ReportSnapshot).where(ReportSnapshot.project_id == projectId)
    rows, cursor = page.rows(db, statement, ReportSnapshot, ReportSnapshot.code, ("report-previews", projectId))
    snapshots = [snapshot for snapshot, in rows]
    baselines = {row.id: row for row in db.scalars(select(Baseline).where(
        Baseline.id.in_({snapshot.baseline_id for snapshot in snapshots})))} if snapshots else {}
    names = _names(db, {snapshot.created_by for snapshot in snapshots})
    return {"items": [{
        "id": str(snapshot.id), "code": snapshot.code, "template": snapshot.template, "title": TITLES[snapshot.template],
        "baseline": {"id": str(snapshot.baseline_id), "sequence": baselines[snapshot.baseline_id].sequence_no,
                     "current": baselines[snapshot.baseline_id].superseded_at is None},
        "createdBy": names.get(snapshot.created_by), "createdAt": snapshot.created_at.isoformat(),
    } for snapshot in snapshots], "nextCursor": cursor}


@router.post("/report-previews", status_code=201, operation_id="createReportPreview")
def create_report(projectId: UUID, payload: ReportInput, request: Request, response: Response, db: Db, actor: Actor):
    """FR-M16.01. Binds a template to an exact baseline and freezes what it shows."""
    write = Write(db, request, actor, payload)
    _, membership, roles = _member(db, actor, projectId, write=True)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        snapshot = _load(db, projectId, UUID(replayed["id"]))
        return _body(db, snapshot, membership, roles)
    baseline_id, content = _assemble(db, projectId, payload.template, payload.baselineId)
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("report-code", projectId))[:8], signed=True))))
    count = db.scalar(select(func.count()).select_from(ReportSnapshot).where(ReportSnapshot.project_id == projectId))
    snapshot = ReportSnapshot(id=uuid4(), project_id=projectId, code=f"RPT-{count + 1}", template=payload.template,
                              baseline_id=baseline_id, created_by=membership.id, content=content,
                              content_hash=digest("report-snapshot-v1", payload.template, baseline_id, content))
    db.add(snapshot)
    db.flush()
    body = _body(db, snapshot, membership, roles)
    return write.finish(response, "report.preview_created", _receipt(snapshot), body, kind="report-preview",
                        project_id=projectId, created=True, etag=_tag(snapshot),
                        location=f"/api/v1/projects/{projectId}/report-previews/{snapshot.id}")


@router.get("/report-previews/{reportId}", operation_id="getReportPreview")
def get_report(projectId: UUID, reportId: UUID, response: Response, db: Db, actor: Actor):
    """FR-M16.02. Reopens a snapshot with its original time. Nothing is reassembled."""
    _, member, roles = _member(db, actor, projectId)
    snapshot = _load(db, projectId, reportId)
    response.headers["ETag"] = _tag(snapshot)
    return _body(db, snapshot, member, roles)


@router.post("/report-previews/{reportId}/exports", operation_id="exportReport")
def export_report(projectId: UUID, reportId: UUID, request: Request, response: Response, db: Db, actor: Actor):
    """Audited, local summary only. No source text, links, names, identifiers of users or raw artifacts."""
    _, member, roles = _member(db, actor, projectId, write=True)
    lock_baseline(db, projectId)
    snapshot = _load(db, projectId, reportId)
    baseline = db.get(Baseline, snapshot.baseline_id)
    if not can_save_local(snapshot, baseline, member, roles):
        raise Problem(403, "export_disabled")
    audit(db, request, "report.local_export", actor_id=actor.id, project_id=projectId, subject_id=snapshot.id)
    response.headers["Content-Disposition"] = f'attachment; filename="{snapshot.code}.json"'
    return {"format": "qualivern-summary-v1", "template": snapshot.template, "code": snapshot.code,
            "createdAt": snapshot.created_at.isoformat(), "baseline": baseline.sequence_no,
            "digest": snapshot.content_hash,
            "sections": [{"key": section["key"], "state": section["state"], "figures": section["figures"]}
                         for section in snapshot.content["sections"]]}


@router.post("/report-previews/{reportId}/publications", operation_id="publishReport")
def publish_report(projectId: UUID, reportId: UUID, db: Db, actor: Actor):
    """FR-M16.03. No public link or published artifact exists until D7 approves distribution."""
    _member(db, actor, projectId)
    _load(db, projectId, reportId)
    raise Problem(403, "publication_disabled")
