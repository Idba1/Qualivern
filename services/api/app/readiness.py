"""M10 release readiness, read-only (FR-M10.01 to FR-M10.03).

No release policy is approved (D5), so the page shows facts and never a decision, score or override.
Each gate is available, stale or unavailable. No gate is ever marked passed, because passing needs a
policy. An empty local job history is different from a disabled lab. Release
reviewer grants are undecided (D2), so any project member may read, as with the trace matrix.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.auth import Db, current_user
from app.core import Problem
from app import release_policy, execution, lab
from app.models import Execution, Attempt, Defect, ImpactCheck, ImpactReconciliation, RegressionScope, TestRun, User
from app.trace import assemble
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]

AUTOMATION = [
    ("web_automation", "Web automation (M08)", []),
    ("api_testing", "API testing (M11)", []),
    ("mobile_testing", "Mobile app testing (M17)", ["D8"]),
    ("non_functional", "Non-functional testing (M14)", []),
]


class ReadinessQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baselineId: UUID | None = None


def _gate(key, label, state, reason, figures=None, source_time=None, link=None, decisions=None):
    return {"key": key, "label": label, "state": state, "reason": reason, "figures": figures or {},
            "sourceTime": source_time.isoformat() if source_time else None, "link": link, "decisions": decisions or []}


@router.get("/readiness", operation_id="getReadiness")
def get_readiness(projectId: UUID, db: Db, actor: Actor, query: Annotated[ReadinessQuery, Query()]):
    _member(db, actor, projectId)
    return readiness_body(db, projectId, query.baselineId)


def readiness_body(db, projectId, baseline_id=None, trace=None):
    """The readiness facts for one baseline. M16 reports snapshot the same body."""
    trace = trace or assemble(db, projectId, baseline_id)
    body = {"baseline": trace["baseline"], "baselines": trace["baselines"],
            "policy": {"id": None, "state": "not_approved", "decision": "D5"},
            "score": None, "decision": {"state": "withheld", "reason": "release_policy_required"},
            "gates": [], "blockers": [], "viewer": {"canDecide": False, "canOverride": False}}
    if trace["baseline"] is None:
        body["gates"] = [_gate("traceability", "Requirement coverage (M06)", "unavailable", "baseline_required")]
        return release_policy.inspect(body, execution.now())
    baseline_id = UUID(trace["baseline"]["id"])
    current = trace["baseline"]["current"]
    # Evidence on a replaced baseline is history: it shows as stale, never as current.
    fresh = "available" if current else "stale"
    totals = trace["totals"]
    gates, blockers = body["gates"], body["blockers"]
    gates.append(_gate("traceability", "Requirement coverage (M06)", fresh, "derived" if current else "baseline_superseded",
                       {key: totals[key] for key in ("requirements", "clauses", "uncovered", "cases", "approved",
                                                     "pending", "stale", "blocked")},
                       source_time=datetime.fromisoformat(trace["baseline"]["createdAt"]), link="trace"))
    if totals["uncovered"]:
        blockers.append({"kind": "uncovered_clauses", "count": totals["uncovered"], "link": "trace"})
    if totals["stale"] or totals["blocked"]:
        blockers.append({"kind": "cases_not_approved", "count": totals["stale"] + totals["blocked"], "link": "trace"})

    unmapped = db.scalar(select(func.count()).select_from(ImpactCheck).where(
        ImpactCheck.project_id == projectId, ImpactCheck.new_baseline_id == baseline_id,
        ImpactCheck.disposition == "unmapped",
        ~select(ImpactReconciliation.id).where(ImpactReconciliation.impact_id == ImpactCheck.id,
                                               ImpactReconciliation.decision == "map").exists()))
    if unmapped:
        blockers.append({"kind": "unreconciled_impact", "count": unmapped, "link": "impact"})

    runs = db.execute(select(TestRun.outcome, func.count(), func.max(TestRun.finished_at)).where(
        TestRun.project_id == projectId, TestRun.baseline_id == baseline_id, TestRun.state == "completed")
        .group_by(TestRun.outcome)).all()
    finished = {outcome: count for outcome, count, _ in runs}
    latest = max((when for _, _, when in runs), default=None)
    open_runs = db.scalar(select(func.count()).select_from(TestRun).where(
        TestRun.project_id == projectId, TestRun.baseline_id == baseline_id, TestRun.state != "completed"))
    figures = {"passed": finished.get("passed", 0), "failed": finished.get("failed", 0),
               "incomplete": finished.get("incomplete", 0), "open": open_runs}
    if finished:
        gates.append(_gate("manual_testing", "Manual testing (M07)", fresh, "derived" if current else "baseline_superseded",
                           figures, latest, "runs"))
    else:
        gates.append(_gate("manual_testing", "Manual testing (M07)", "unavailable", "no_completed_run", figures, link="runs"))
    if figures["failed"]:
        blockers.append({"kind": "failed_runs", "count": figures["failed"], "link": "runs"})

    # Historical reviews use the same baseline scope as frozen report sections. Retain unresolved
    # older defects as explicit project blockers on the current baseline.
    defect_scope = (Defect.project_id == projectId, TestRun.baseline_id == baseline_id)
    defects = dict(db.execute(select(Defect.state, func.count()).join(TestRun, TestRun.id == Defect.run_id)
                              .where(*defect_scope).group_by(Defect.state)).all())
    newest = db.scalar(select(func.max(func.coalesce(Defect.confirmed_at, Defect.withdrawn_at, Defect.created_at)))
                       .join(TestRun, TestRun.id == Defect.run_id).where(*defect_scope))
    gates.append(_gate("defects", "Defects (M09)", fresh, "derived" if current else "baseline_superseded",
                       {"confirmed": defects.get("confirmed", 0), "draft": defects.get("draft", 0)}, newest, "defects"))
    if defects.get("confirmed"):
        blockers.append({"kind": "confirmed_defects", "count": defects["confirmed"], "link": "defects"})
    if current:
        older = db.scalar(select(func.count()).select_from(Defect).join(TestRun, TestRun.id == Defect.run_id)
                          .where(Defect.project_id == projectId, Defect.state == "confirmed",
                                 TestRun.baseline_id != baseline_id))
        if older:
            blockers.append({"kind": "prior_confirmed_defects", "count": older, "link": "defects"})

    scope = db.scalar(select(RegressionScope).where(RegressionScope.project_id == projectId,
                                                    RegressionScope.baseline_id == baseline_id)
                      .order_by(RegressionScope.created_at.desc(), RegressionScope.id.desc()).limit(1))
    if scope is None:
        gates.append(_gate("regression", "Regression (M12)", "unavailable", "no_scope", link="regression"))
    else:
        from app.regression import scope_comparison  # Read-only reuse of the M12 comparison.
        compared = scope_comparison(db, scope)["totals"]
        manual_time = db.scalar(select(func.max(TestRun.finished_at)).where(TestRun.scope_id == scope.id))
        worker_time = db.scalar(select(func.max(Attempt.finished)).join(Execution).where(
            Execution.project_id == projectId, Execution.baseline_id == baseline_id,
            Execution.binding["scope"].astext == str(scope.id),
            Execution.state.in_(("completed", "incomplete"))))
        observed_at = max((t for t in (manual_time, worker_time) if t), default=None)
        gates.append(_gate("regression", "Regression (M12)", fresh if compared["observed"] else "unavailable",
                           ("derived" if current else "baseline_superseded") if compared["observed"] else "no_observed_run",
                           compared, observed_at, "regression"))
        if compared["regressed"]:
            blockers.append({"kind": "regressions", "count": compared["regressed"], "link": "regression"})
    channels = {"web_automation": ("web", "web-regression", "web-moved", "web-verify"),
                "api_testing": ("api", "api-empty", "api-timeout"), "mobile_testing": ("mobile",),
                "non_functional": ("latency", "latency-slow", "headers", "access")}
    failed_attempts = 0
    for key, label, decisions in AUTOMATION:
        results = db.execute(select(Attempt.outcome, Attempt.finished).join(Execution).where(
            Execution.project_id == projectId, Execution.baseline_id == baseline_id,
            Execution.profile.in_(channels[key]), Attempt.finished.is_not(None))).all()
        if not results:
            if key == "mobile_testing" and not lab.inventory():
                gates.append(_gate(key, label, "unavailable", "lab_unavailable", decisions=decisions, link="execution"))
            else:
                gates.append(_gate(key, label, "unavailable", "no_completed_run", link="execution"))
            continue
        counts = {status: sum(value == status for value, _ in results)
                  for status in ("passed", "failed", "incomplete", "interrupted", "cancelled")}
        measured = counts["passed"] + counts["failed"]
        gates.append(_gate(key, label, fresh if measured else "unavailable",
                           ("derived" if current else "baseline_superseded") if measured else "no_completed_run",
                           counts, max((when for outcome, when in results if outcome in ("passed", "failed")),
                                       default=None), "execution"))
        failed_attempts += counts["failed"]
    if failed_attempts:
        blockers.append({"kind": "failed_attempts", "count": failed_attempts, "link": "execution"})
    return release_policy.inspect(body, execution.now())


@router.post("/release-decisions", operation_id="recordReleaseDecision")
def record_decision(projectId: UUID, db: Db, actor: Actor):
    """FR-M10.03. Always refused until D5 approves a release policy. Nothing is written."""
    _member(db, actor, projectId)
    raise Problem(403, "release_policy_required")
