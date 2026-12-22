"""M12 regression testing on the manual channel (FR-M12.01, FR-M12.02, FR-M12.04, and FR-M12.03
through M07 manual runs).

When a baseline replaces another, approved cases of requirements whose pinned revision changed are
directly affected. They are ranked by how many assertions changed truth in the M06 impact
comparison. An independent reviewer who never contributed to a changed requirement freezes a scope:
every affected case is included or excluded with a reason, and unaffected cases join only with a
reason. Cases that are not approved on the current baseline are listed as unresolved and never run.
A tester then creates a manual run of exactly the included revisions. A newer baseline invalidates
the scope. Comparison reads observed runs only, so a selection never creates a pass.
"""

from types import SimpleNamespace
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import false, func, select

from app import reviews
from app.auth import Db, current_user
from app.core import Problem
from app.models import (
    Attempt, Execution,
    Baseline, BaselineItem, CaseVersion, ImpactCheck, RegressionItem, RegressionScope, Requirement, RunCase,
    StepResult, TestCase, TestRun, TestStep, User,
)
from app.protocol import Page, Write, digest, tag, check_version
from app.requirements import _contributors, _replay
from app.runs import _current_baseline
from app.validations import _names, lock_baseline
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}")
Actor = Annotated[User, Depends(current_user)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    caseVersionId: UUID
    reason: Note | None = None


class ScopeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rationale: Note
    included: list[Choice] = Field(min_length=1, max_length=200)
    excluded: list[Choice] = Field(default_factory=list, max_length=200)


def _baseline(db, project_id):
    baseline = db.scalar(select(Baseline).where(Baseline.project_id == project_id, Baseline.superseded_at.is_(None)))
    if baseline is None:
        raise Problem(409, "baseline_required")
    return baseline


def _changes(db, baseline):
    """Requirements whose pinned revision this baseline added or replaced."""
    def pinned(baseline_id):
        return dict(db.execute(select(BaselineItem.requirement_id, BaselineItem.requirement_version_id)
                               .where(BaselineItem.baseline_id == baseline_id)).all())
    current = pinned(baseline.id)
    previous = pinned(baseline.predecessor_id) if baseline.predecessor_id else {}
    return {requirement: "requirement_added" if requirement not in previous else "requirement_changed"
            for requirement, version in current.items() if previous.get(requirement) != version}


def _independent(db, membership, changes):
    return all(membership.user_id not in _contributors(db, db.get(Requirement, requirement)) for requirement in changes)


def _candidates(db, project_id, baseline):
    changes = _changes(db, baseline)
    approved = set(db.scalars(reviews.approved_versions(project_id)))
    rows = db.execute(select(TestCase, CaseVersion, Requirement.code)
                      .join(CaseVersion, CaseVersion.case_id == TestCase.id)
                      .join(Requirement, Requirement.id == TestCase.requirement_id)
                      .where(TestCase.project_id == project_id, CaseVersion.id.in_(approved))).all() if approved else []
    changed = dict(db.execute(select(ImpactCheck.case_id, func.count()).where(
        ImpactCheck.new_baseline_id == baseline.id, ImpactCheck.disposition == "changed")
        .group_by(ImpactCheck.case_id)).all())
    affected, unaffected = [], []
    for case, version, code in rows:
        item = {"caseId": str(case.id), "caseCode": case.code, "caseVersionId": str(version.id),
                "revision": version.revision, "title": version.title, "requirementCode": code,
                "changedOutcomes": changed.get(case.id, 0)}
        if case.requirement_id in changes:
            item["reasons"] = [changes[case.requirement_id]] + (["outcome_changed"] if item["changedOutcomes"] else [])
            affected.append(item)
        else:
            unaffected.append(item)
    order = lambda item: (int(item["caseCode"].split("-")[1]), item["caseCode"])  # noqa: E731
    affected.sort(key=lambda item: (-item["changedOutcomes"], order(item)))
    for rank, item in enumerate(affected, start=1):
        item["rank"] = rank
    unaffected.sort(key=order)
    # Live cases of changed requirements without a current approval cannot run.
    covered = {item["caseId"] for item in affected}
    unresolved = [{"caseId": str(case.id), "caseCode": case.code, "requirementCode": code}
                  for case, code in db.execute(select(TestCase, Requirement.code)
                                               .join(Requirement, Requirement.id == TestCase.requirement_id)
                                               .where(TestCase.project_id == project_id,
                                                      TestCase.requirement_id.in_(changes) if changes else false(),
                                                      TestCase.archived_at.is_(None))).all()
                  if str(case.id) not in covered]
    unresolved.sort(key=order)
    return changes, affected, unaffected, unresolved


@router.get("/regression-candidates", operation_id="listRegressionCandidates")
def list_candidates(projectId: UUID, db: Db, actor: Actor):
    """FR-M12.01. Ranked affected cases, unaffected approved cases and unresolved cases."""
    _, membership, roles = _member(db, actor, projectId)
    baseline = _baseline(db, projectId)
    changes, affected, unaffected, unresolved = _candidates(db, projectId, baseline)
    reviewer = "independent_reviewer" in roles and "author" not in roles
    return {"baseline": {"id": str(baseline.id), "sequence": baseline.sequence_no},
            "changedRequirements": len(changes), "affected": affected, "unaffected": unaffected,
            "unresolved": unresolved,
            "viewer": {"canSelect": reviewer and _independent(db, membership, changes)}}


def _outcome(db, entry):
    """A case's outcome in one run from the latest attempt of each step. Never passed unless all passed."""
    steps = db.scalar(select(func.count()).select_from(TestStep).where(TestStep.case_version_id == entry.case_version_id))
    latest = {}
    for result in db.scalars(select(StepResult).where(StepResult.run_case_id == entry.id).order_by(StepResult.attempt)):
        latest[result.step_id] = result.status
    statuses = list(latest.values())
    if "failed" in statuses:
        return "failed"
    return "passed" if len(statuses) == steps and all(status == "passed" for status in statuses) else "incomplete"


def _observed(db, statement):
    """Newest finished run per case among the given rows."""
    found = {}
    for entry, run in db.execute(statement.order_by(TestRun.finished_at, TestRun.id)).all():
        found[entry.case_id] = {"runId": str(run.id), "runCode": run.code, "caseVersionId": str(entry.case_version_id),
                                "outcome": _outcome(db, entry)}
    return found


def _comparison(db, scope, items, baseline):
    finished = select(RunCase, TestRun).join(TestRun, TestRun.id == RunCase.run_id).where(TestRun.state == "completed")
    current = _observed(db, finished.where(TestRun.scope_id == scope.id))
    previous = _observed(db, finished.where(TestRun.baseline_id == baseline.predecessor_id)) \
        if baseline.predecessor_id else {}
    # Compare automation only against a matching channel. A manual observation is not its baseline.
    jobs = db.execute(select(Execution, Attempt).join(Attempt).where(
        Execution.project_id == scope.project_id, Execution.baseline_id == baseline.id,
        Execution.binding["scope"].astext == str(scope.id), Execution.state.in_(("completed", "incomplete")),
        Attempt.finished.is_not(None)).order_by(Attempt.finished, Attempt.id))
    for job, result in jobs:
        prior = current.get(job.case_id)
        if prior and prior["runCode"].startswith("RUN-") and db.get(TestRun, UUID(prior["runId"])).finished_at > result.finished:
            continue
        def observation(entry, attempt):
            return dict(runId=str(entry.id), runCode=entry.profile + "-" + str(entry.id)[:8],
                        caseVersionId=str(entry.case_version_id), outcome=attempt.outcome)
        current[job.case_id] = observation(job, result)
        previous.pop(job.case_id, None)
        if baseline.predecessor_id:
            before = db.execute(select(Execution, Attempt).join(Attempt).where(
                Execution.project_id == scope.project_id, Execution.baseline_id == baseline.predecessor_id,
                Execution.profile == job.profile, Execution.case_id == job.case_id,
                Execution.state == "completed", Attempt.outcome.in_(("passed", "failed")))
                .order_by(Attempt.finished.desc()).limit(1)).first()
            if before:
                previous[job.case_id] = observation(*before)
    rows, totals = [], {"included": 0, "observed": 0, "passed": 0, "failed": 0, "incomplete": 0, "unobserved": 0,
                        "regressed": 0, "fixed": 0, "new": 0}
    for item in items:
        if item.decision != "included":
            continue
        now, before = current.get(item.case_id), previous.get(item.case_id)
        if now is None:
            change = "unobserved"
        elif before is None:
            change = "new"
        elif before["outcome"] == "passed" and now["outcome"] == "failed":
            change = "regressed"
        elif before["outcome"] == "failed" and now["outcome"] == "passed":
            change = "fixed"
        else:
            change = "same" if before["outcome"] == now["outcome"] else "changed"
        totals["included"] += 1
        if now:
            totals["observed"] += 1
            totals[now["outcome"]] += 1
        else:
            totals["unobserved"] += 1
        if change in ("regressed", "fixed", "new"):
            totals[change] += 1
        rows.append({"caseId": str(item.case_id), "current": now, "previous": before, "change": change})
    return {"items": rows, "totals": totals}


def scope_comparison(db, scope):
    items = db.scalars(select(RegressionItem).where(RegressionItem.scope_id == scope.id)).all()
    return _comparison(db, scope, items, db.get(Baseline, scope.baseline_id))


def _body(db, scope, roles):
    baseline = db.get(Baseline, scope.baseline_id)
    items = db.scalars(select(RegressionItem).where(RegressionItem.scope_id == scope.id)).all()
    details = {row.id: row for row in db.scalars(select(CaseVersion).where(
        CaseVersion.id.in_([item.case_version_id for item in items])))}
    codes = dict(db.execute(select(TestCase.id, TestCase.code).where(
        TestCase.id.in_([item.case_id for item in items]))).all())
    names = _names(db, {scope.reviewer_id})
    current = baseline.id == _current_baseline(db, scope.project_id)
    order = lambda item: (item.rank or 10 ** 6, int(codes[item.case_id].split("-")[1]))  # noqa: E731
    runs = db.scalars(select(TestRun).where(TestRun.scope_id == scope.id).order_by(TestRun.created_at, TestRun.id))
    return {
        "id": str(scope.id), "code": scope.code, "rationale": scope.rationale, "scopeHash": scope.scope_hash,
        "baseline": {"id": str(baseline.id), "sequence": baseline.sequence_no, "current": current},
        "reviewer": {"membershipId": str(scope.reviewer_id), "displayName": names.get(scope.reviewer_id)},
        "createdAt": scope.created_at.isoformat(),
        "items": [{"caseId": str(item.case_id), "caseCode": codes[item.case_id], "caseVersionId": str(item.case_version_id),
                   "revision": details[item.case_version_id].revision, "title": details[item.case_version_id].title,
                   "decision": item.decision, "basis": item.basis, "rank": item.rank, "reason": item.reason}
                  for item in sorted(items, key=order)],
        "runs": [{"id": str(run.id), "code": run.code, "state": run.state, "outcome": run.outcome} for run in runs],
        "comparison": _comparison(db, scope, items, baseline),
        # A newer baseline invalidates the selection. Testers run only current scopes.
        "viewer": {"canRun": current and "tester" in roles},
    }


def _receipt(scope):
    # Scopes never change, so every representation is version 1.
    return SimpleNamespace(id=scope.id, version=1)


def _tag(scope):
    return tag("regression-scope", _receipt(scope), {"scope": str(scope.id)})


@router.get("/regression-scopes", operation_id="listRegressionScopes")
def list_scopes(projectId: UUID, db: Db, actor: Actor, page: Annotated[Page, Query()]):
    _member(db, actor, projectId)
    current = _current_baseline(db, projectId)
    statement = select(RegressionScope).where(RegressionScope.project_id == projectId)
    rows, cursor = page.rows(db, statement, RegressionScope, RegressionScope.code, ("regression-scopes", projectId))
    counts = dict(db.execute(select(RegressionItem.scope_id, func.count()).where(
        RegressionItem.scope_id.in_([scope.id for scope, in rows]), RegressionItem.decision == "included")
        .group_by(RegressionItem.scope_id)).all()) if rows else {}
    return {"items": [{"id": str(scope.id), "code": scope.code, "rationale": scope.rationale,
                       "included": counts.get(scope.id, 0), "current": scope.baseline_id == current,
                       "createdAt": scope.created_at.isoformat()} for scope, in rows], "nextCursor": cursor}


def load_scope(db, project_id, scope_id):
    scope = db.scalar(select(RegressionScope).where(RegressionScope.project_id == project_id,
                                                    RegressionScope.id == scope_id))
    if scope is None:
        raise Problem(404, "scope_not_found")
    return scope


def included_versions(db, scope):
    return set(db.scalars(select(RegressionItem.case_version_id).where(
        RegressionItem.scope_id == scope.id, RegressionItem.decision == "included")))


@router.get("/regression-scopes/{scopeId}", operation_id="getRegressionScope")
def get_scope(projectId: UUID, scopeId: UUID, response: Response, db: Db, actor: Actor):
    """FR-M12.02 and FR-M12.04. The frozen selection and its comparison with the previous baseline."""
    _, _, roles = _member(db, actor, projectId)
    scope = load_scope(db, projectId, scopeId)
    response.headers["ETag"] = _tag(scope)
    return _body(db, scope, roles)


@router.post("/regression-scopes", status_code=201, operation_id="createRegressionScope")
def create_scope(projectId: UUID, payload: ScopeInput, request: Request, response: Response, db: Db, actor: Actor):
    """FR-M12.02. Freezes exact revisions, baseline and rationale. Every affected case is accounted for."""
    write = Write(db, request, actor, payload)
    if (replayed := _replay(write, response, db, actor, projectId)) is not None:
        return replayed
    _, membership, roles = _member(db, actor, projectId, write=True)
    if "independent_reviewer" not in roles or "author" in roles:
        raise Problem(403, "reviewer_required")
    lock_baseline(db, projectId)
    baseline = _baseline(db, projectId)
    changes, affected, unaffected, _ = _candidates(db, projectId, baseline)
    if not _independent(db, membership, changes):
        raise Problem(403, "self_review")
    ranked = {UUID(item["caseVersionId"]): item for item in affected}
    others = {UUID(item["caseVersionId"]): item for item in unaffected}
    chosen = [choice.caseVersionId for choice in payload.included + payload.excluded]
    if len(set(chosen)) != len(chosen):
        raise Problem(422, "duplicate_case", errors=[{"pointer": "/included", "code": "duplicate"}])
    errors = []
    for index, choice in enumerate(payload.included):
        if choice.caseVersionId in others and not choice.reason:
            errors.append({"pointer": f"/included/{index}/reason", "code": "reason_required"})
        elif choice.caseVersionId not in ranked and choice.caseVersionId not in others:
            errors.append({"pointer": f"/included/{index}/caseVersionId", "code": "not_approved"})
    for index, choice in enumerate(payload.excluded):
        if choice.caseVersionId not in ranked:
            errors.append({"pointer": f"/excluded/{index}/caseVersionId", "code": "not_affected"})
        elif not choice.reason:
            errors.append({"pointer": f"/excluded/{index}/reason", "code": "reason_required"})
    if errors:
        raise Problem(422, "invalid_selection", errors=errors)
    if missing := set(ranked) - set(chosen):
        raise Problem(422, "selection_incomplete",
                      errors=[{"pointer": "/excluded", "code": "unaccounted"} for _ in sorted(missing)])
    rows = [(choice, "included") for choice in payload.included] + [(choice, "excluded") for choice in payload.excluded]
    frozen = sorted([str(choice.caseVersionId), decision, choice.reason or ""] for choice, decision in rows)
    db.execute(select(func.pg_advisory_xact_lock(
        int.from_bytes(bytes.fromhex(digest("scope-code", projectId))[:8], signed=True))))
    count = db.scalar(select(func.count()).select_from(RegressionScope).where(RegressionScope.project_id == projectId))
    scope = RegressionScope(id=uuid4(), project_id=projectId, code=f"REG-{count + 1}", baseline_id=baseline.id,
                            reviewer_id=membership.id, rationale=payload.rationale,
                            scope_hash=digest("regression-scope-v1", baseline.id, payload.rationale, frozen))
    db.add(scope)
    db.flush()
    for choice, decision in rows:
        source = ranked.get(choice.caseVersionId) or others[choice.caseVersionId]
        impact = choice.caseVersionId in ranked
        db.add(RegressionItem(project_id=projectId, scope_id=scope.id, case_id=UUID(source["caseId"]),
                              case_version_id=choice.caseVersionId, decision=decision,
                              basis="impact" if impact else "discretionary",
                              rank=source["rank"] if impact else None,
                              reason=choice.reason if (decision == "excluded" or not impact) else None))
    db.flush()
    body = _body(db, scope, roles)
    return write.finish(response, "regression.scope_frozen", _receipt(scope), body, kind="regression-scope",
                        project_id=projectId, created=True, etag=_tag(scope),
                        location=f"/api/v1/projects/{projectId}/regression-scopes/{scope.id}")


def automated_scopes(db, project_id, compatible):
    scopes = db.scalars(select(RegressionScope).where(RegressionScope.project_id == project_id,
        RegressionScope.baseline_id == _current_baseline(db, project_id)))
    for scope in scopes:
        versions = sorted(str(v) for v in included_versions(db, scope))
        if versions and set(versions) <= compatible:
            yield dict(id=str(scope.id), title="Regression · " + scope.code, state="selected", tag=_tag(scope),
                       pictures=[], actions=["regression_web", "regression_api"], lines=versions)


def dispatch_scope(db, actor, member, payload, write, response):
    from app import automation, execution
    lock_baseline(db, member.project_id)
    scope = load_scope(db, member.project_id, payload.jobId)
    check_version(write.match, _tag(scope))
    if scope.baseline_id != _current_baseline(db, member.project_id):
        raise Problem(409, "scope_invalidated")
    versions = sorted(included_versions(db, scope))
    profile = payload.action.removeprefix("regression_")
    if not versions or profile not in automation.PROFILES:
        raise Problem(409, "scope_invalidated")
    execution.admit(db, len(versions))
    group = uuid4()
    for version in versions:
        case, check = automation.approved(db, member.project_id, version, actor)
        job = Execution(id=uuid4(), project_id=member.project_id, requested_by=member.id, profile=profile,
                        baseline_id=scope.baseline_id, case_id=case.id, case_version_id=version,
                        binding=dict(scope=str(scope.id), group=str(group), policy=execution.POLICY,
                                     title=f"{scope.code} · {case.code} · {profile}", check=check))
        db.add(job)
        execution.event(db, job, "regression.queued")
    db.flush()
    return write.finish(response, "regression.dispatched", job, {"id": str(group)}, kind="execution",
                        project_id=member.project_id, etag=automation.etag(job))
