"""Project-scoped execution catalog and actions shared by both clients."""
import base64
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app import execution as queue, reviews, lab, pipeline
from app.auth import Db
from app.core import Problem, audit
from app.models import (Artifact, Assertion, AssertionSource, Attempt, CaseVersion, Execution,
                        Membership, Repair, Referral, RequestDraft, TestCase, TestStep, User)
from app.protocol import Write, digest, check_version, tag
from app.runs import Actor, _current_baseline, _involved
from app.validations import lock_baseline
from app.workspaces import _member

router = APIRouter(prefix="/projects/{projectId}/execution")
PROFILES = {
    "latency": "Performance v1 · checkout GET ≤ 100 ms · one request",
    "latency-slow": "Performance v1 · delayed GET ≤ 100 ms · one request",
    "access": "Accessibility v1 · Chrome · named payment button",
    "headers": "Defensive posture v1 · GET · nosniff required",
    "api": "API testing · GET /orders/42 · loopback · ephemeral bearer [masked]",
    "api-empty": "API testing · POST /checkout {} · missing number · ephemeral bearer [masked]",
    "api-timeout": "API testing · GET /orders/42 · timeout fixture · ephemeral bearer [masked]",
    "web": "Web automation · Chrome · Checkout v1",
    "web-regression": "Web automation · Chrome · Missing order number",
    "web-moved": "Web automation · Chrome · Moved button",
}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["save_draft", "queue", "cancel", "retry", "reserve", "release", "approve", "reject", "verify", "regression_web", "regression_api", "refer", "reproduce"]
    reason: str | None = Field(default=None, max_length=500)
    profile: str | None = None
    caseVersionId: UUID | None = None
    jobId: UUID | None = None


def compatible(db, version):
    # Bind a real reviewed assertion to the only supported checkout behavior. Never run arbitrary steps.
    checks = db.execute(select(TestStep, Assertion).join(Assertion).where(
        TestStep.case_version_id == version.id)).all()
    if len(checks) != 1 or version.origin != "criterion" or version.preconditions:
        return
    step, check = checks[0]
    if check.expected != "Confirmation shows the order number" or step.test_data:
        return
    return dict(step=str(step.id), assertion=check.assertion_hash, expected=check.expected,
                clauses=[str(i) for i in db.scalars(select(AssertionSource.clause_id).where(
                    AssertionSource.assertion_id == check.id).order_by(AssertionSource.id))])


def approved(db, project, version_id, actor):
    lock_baseline(db, project)
    version = db.scalar(select(CaseVersion).where(CaseVersion.project_id == project, CaseVersion.id == version_id))
    if not version:
        raise Problem(409, "case_not_approved")
    case = db.get(TestCase, version.case_id, with_for_update=True)
    if version_id not in db.scalars(reviews.approved_versions(project)):
        raise Problem(409, "case_not_approved")
    if actor.id in _involved(db, case):
        raise Problem(403, "operator_not_independent")
    binding = compatible(db, version)
    if not binding:
        raise Problem(409, "fixture_mismatch")
    return case, binding


def role(profile):
    return "integrator" if profile and profile.startswith("ci-") else "operator"


def authorize(db, job):
    actor = db.get(User, db.get(Membership, job.requested_by).user_id)
    _, member, roles = _member(db, actor, job.project_id, write=True)
    if (actor.status != "active" or member.id != job.requested_by or role(job.profile) not in roles
            or (role(job.profile) != "integrator" and job.profile not in PROFILES and job.profile not in ("mobile", "web-verify"))):
        raise Problem(403, "dispatch_denied")
    case, binding = approved(db, job.project_id, job.case_version_id, actor)
    if (case.id != job.case_id or _current_baseline(db, job.project_id) != job.baseline_id
            or binding != job.binding["check"] or job.binding["policy"] != queue.POLICY):
        raise Problem(409, "source_changed")
    if "scope" in job.binding:
        from app.regression import included_versions, load_scope
        scope = load_scope(db, job.project_id, UUID(job.binding["scope"]))
        versions = included_versions(db, scope)
        if (scope.baseline_id != job.baseline_id or job.case_version_id not in versions
                or not versions.issubset(set(db.scalars(reviews.approved_versions(job.project_id))))):
            raise Problem(409, "scope_invalidated")
    if role(job.profile) == "integrator":
        if pipeline.read(job.project_id) != job.binding["event"]:
            raise Problem(403, "connector_disabled")
        return {"profile": "web"}
    if job.profile == "web-verify":
        repair = db.get(Repair, UUID(job.binding["repair"]))
        if not repair or repair.decision != "approve" or repair.assertion != binding["assertion"] or repair.project_id != job.project_id:
            raise Problem(409, "repair_invalid")
    if job.profile == "mobile":
        return lab.dispatch(db, job)
    return {"profile": job.profile}


def validate(command, result):
    if result == {"status": "timeout"}:
        return "incomplete", {"finding": "timeout"}, None
    # Store only known synthetic values. Raw HTML, headers, arbitrary logs and personal data never pass.
    profile = command["profile"]
    if profile == "mobile":
        if result["status"] not in ("passed", "failed") or result["clean"] is not True:
            raise ValueError
        image = base64.b64decode(result["png"], validate=True)
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError
        return result["status"], {"instrumentation": "finished", "cleanup": "verified"}, image
    if profile in ("latency", "latency-slow", "headers", "access"):
        if profile.startswith("latency"):
            value = result["milliseconds"]
            if type(value) is not int or not 0 <= value <= 30000:
                raise ValueError
            ok, measured = value <= 100, f"{value} ms"
        else:
            ok = result["compliant"]
            if type(ok) is not bool:
                raise ValueError
            measured = "present" if ok else "absent"
        return ("passed" if ok else "failed"), {
            "measurement": measured, "finding": "within profile" if ok else "profile breached"}, None
    if command["profile"].startswith("api"):
        status, elapsed = result["code"], result["milliseconds"]
        if type(status) is not int or not 100 <= status <= 599 or type(elapsed) is not int or not 0 <= elapsed <= 30000:
            raise ValueError
        value = result["order"]
        if type(value) is not int or value not in (0, 42):
            raise ValueError
        return ("passed" if value == 42 else "failed"), {
            "HTTP (unasserted)": status, "milliseconds": elapsed, "order": value or "missing",
            "authorization": "[masked]"}, None
    if not command["profile"].startswith("web"):
        raise ValueError
    value = result["status"]
    if value not in ("order_42", "missing_number", "locator_missing"):
        raise ValueError
    image = None
    if value != "order_42":
        image = base64.b64decode(result["png"], validate=True)
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError
    return ("passed" if value == "order_42" else "failed"), {"observed": value}, image


def candidate(job, history):
    return (job.profile == "web-moved" and job.state == "completed" and history
            and history[-1].outcome == "failed" and history[-1].observation == {"observed": "locator_missing"})


def repair_action(db, actor, member, roles, payload, write, response):
    source = db.scalar(select(Execution).where(Execution.project_id == member.project_id,
        Execution.id == payload.jobId).with_for_update())
    if not source or payload.profile or payload.caseVersionId:
        raise Problem(404, "job_not_found")
    deciding = payload.action != "verify"
    if ("independent_reviewer" if deciding else "operator") not in roles:
        raise Problem(403, "action_denied")
    if saved := write.replay(response):
        return saved
    check_version(write.match, etag(source))
    history = queue.attempts(db, source)
    lock_baseline(db, member.project_id)
    case = db.get(TestCase, source.case_id, with_for_update=True)
    if (not candidate(source, history) or source.baseline_id != _current_baseline(db, member.project_id)
            or source.case_version_id not in db.scalars(reviews.approved_versions(member.project_id))
            or compatible(db, db.get(CaseVersion, source.case_version_id)) != source.binding["check"]):
        raise Problem(409, "repair_invalid")
    repair = db.scalar(select(Repair).where(Repair.source_id == source.id))
    assertion = source.binding["check"]["assertion"]
    if deciding:
        if member.id == source.requested_by or case.created_by == actor.id or db.scalar(select(CaseVersion.id).where(
                CaseVersion.case_id == case.id, CaseVersion.editor_id == member.id)):
            raise Problem(403, "self_review")
        if repair or not (payload.reason or "").strip() or "\0" in payload.reason:
            raise Problem(409, "decision_invalid")
        db.add(Repair(project_id=member.project_id, source_id=source.id, attempt_id=history[-1].id,
                      reviewer_id=member.id, decision=payload.action, assertion=assertion, reason=payload.reason.strip()))
        source.version += 1
        record = source
    else:
        if not repair or repair.decision != "approve" or repair.assertion != assertion or repair.reviewer_id == member.id:
            raise Problem(409, "repair_invalid")
        approved(db, member.project_id, source.case_version_id, actor)
        queue.admit(db)
        record = Execution(id=uuid4(), project_id=member.project_id, requested_by=member.id, case_id=source.case_id,
                           case_version_id=source.case_version_id, baseline_id=source.baseline_id, profile="web-verify",
                           binding={**source.binding, "original": str(source.id), "repair": str(repair.id),
                                    "title": case.code + " · Verify #pay-now"})
        db.add(record)
    db.flush()
    return write.finish(response, "repair." + payload.action, record, {"id": str(record.id)},
                        kind="execution", project_id=member.project_id, etag=etag(record))


def etag(job):
    return tag("execution", job, job.state)


def view(db, job, member, roles):
    history = queue.attempts(db, job)
    actions = []
    if member.id == job.requested_by and role(job.profile) in roles:
        if job.state in ("queued", "running"):
            actions.append("cancel")
        if job.state == "incomplete" and len(history) == 1:
            actions.append("retry")
    lines = [job.binding["check"]["expected"], "Step " + job.binding["check"]["step"],
             "Clauses " + ", ".join(job.binding["check"]["clauses"])]
    lines.append("Queued " + job.created_at.isoformat())
    if job.profile == "mobile":
        lines.extend([job.binding["target"], job.binding["build"]])
    if "event" in job.binding:
        lines.extend([f"{key} · {value}" for key, value in job.binding["event"].items()])
        lines.append("Synthetic checkout dependency only · release withheld")
    if job.profile == "web-verify":
        lines.append("Original job " + job.binding["original"])
    if history and history[-1].outcome == "failed" and job.state == "completed":
        referral = db.scalar(select(Referral).where(Referral.attempt_id == history[-1].id))
        if referral and referral.run_id:
            from app.models import TestRun
            lines.append("Manual reproduction · " + db.get(TestRun, referral.run_id).code)
        elif referral:
            lines.append("Awaiting manual reproduction")
            if "tester" in roles and member.id != job.requested_by:
                actions.append("reproduce")
        elif member.id == job.requested_by and "operator" in roles:
            actions.append("refer")
    if candidate(job, history):
        repair = db.scalar(select(Repair).where(Repair.source_id == job.id))
        lines.extend(["#pay absent · #pay-now uniquely matches Confirm payment",
                      "Unchanged assertion " + job.binding["check"]["assertion"]])
        if repair:
            lines.append(repair.decision + " · " + repair.reason)
            if repair.decision == "approve" and "operator" in roles:
                actions.append("verify")
        elif "independent_reviewer" in roles and member.id != job.requested_by:
            actions.extend(["approve", "reject"])
    pictures = []
    for attempt in history:
        lines.append(f"Attempt {attempt.number} · {attempt.outcome or 'running'} · {attempt.id}")
        lines.append("Started " + attempt.created_at.isoformat())
        if attempt.finished:
            lines.append("Finished " + attempt.finished.isoformat())
        lines.extend(f"{key} = {value}" for key, value in (attempt.observation or {}).items())
        if not set(roles).intersection({"operator", "independent_reviewer", "tester", "integrator"}):
            continue
        for item in db.scalars(select(Artifact).where(Artifact.attempt_id == attempt.id)):
            if item.state == "redacted" and item.expires > queue.now():
                pictures.append(str(item.id))
            else:
                lines.append("Evidence unavailable")
    return dict(id=str(job.id), title=job.binding["title"], state=job.state, tag=etag(job),
                lines=lines, actions=actions, pictures=pictures)


def request_draft(db, member):
    return db.scalar(select(RequestDraft).where(RequestDraft.owner_id == member.id,
                                               RequestDraft.project_id == member.project_id))


def draft_tag(row):
    return tag("request-draft", row, row.profile)


def save_draft(db, member, payload, write, response):
    # Drafts reference the closed catalog only. No client URL, headers, body or credentials.
    if (payload.profile not in {"api", "api-empty", "api-timeout"} or payload.profile not in PROFILES
            or payload.reason is not None or payload.caseVersionId or payload.jobId):
        raise Problem(422, "invalid_draft")
    if saved := write.replay(response):
        return saved
    # Serialize first creation as well as replacement across the browser and native clients.
    lock = int.from_bytes(bytes.fromhex(digest("request-draft", member.id))[:8], signed=True)
    db.execute(select(func.pg_advisory_xact_lock(lock)))
    row = request_draft(db, member)
    if row:
        check_version(write.match, draft_tag(row))
        row.profile = payload.profile
        row.version += 1
    elif write.match:
        raise Problem(412, "stale_version")
    else:
        row = RequestDraft(owner_id=member.id, project_id=member.project_id, profile=payload.profile)
        db.add(row)
    db.flush()
    return write.finish(response, "execution.draft_saved", row, {"id": str(row.id)},
                        kind="request-draft", project_id=member.project_id, etag=draft_tag(row))


@router.get("", operation_id="executionBoard")
def board(projectId: UUID, db: Db, actor: Actor):
    _, member, roles = _member(db, actor, projectId)
    options = [dict(id=k, label=v) for k, v in PROFILES.items() if role(k) in roles]
    if "integrator" in roles and (event := pipeline.read(projectId)):
        options.append(dict(id="ci-" + digest(event),
            label=f"Bind local Qualivern main · {event['commit'][:8]} · build {event['build'][:8]} · credential [masked]"))
    controls = lab.controls(db, member, options) if "operator" in roles else []
    cases = []
    if options:
        for version in db.scalars(select(CaseVersion).where(CaseVersion.id.in_(
                reviews.approved_versions(projectId))).order_by(CaseVersion.created_at)):
            case = db.get(TestCase, version.case_id)
            if compatible(db, version) and actor.id not in _involved(db, case):
                cases.append(dict(id=str(version.id), label=f"{case.code} · r{version.revision} · {version.title}"))
    if "operator" in roles:
        from app.regression import automated_scopes
        controls.extend(automated_scopes(db, projectId, {item["id"] for item in cases}))
    jobs = db.scalars(select(Execution).where(Execution.project_id == projectId)
                      .order_by(Execution.created_at.desc(), Execution.id.desc()))
    draft = request_draft(db, member) if "operator" in roles else None
    return dict(projectId=str(projectId), profiles=options, cases=cases,
                draft=dict(profile=draft.profile, tag=draft_tag(draft)) if draft else None,
                jobs=controls + [view(db, job, member, roles) for job in jobs])


@router.post("", operation_id="executionCommand")
def command(projectId: UUID, payload: Command, request: Request, response: Response, db: Db, actor: Actor):
    _, member, roles = _member(db, actor, projectId, write=True)
    write = Write(db, request, actor, payload)
    if payload.action == "save_draft":
        if "operator" not in roles:
            raise Problem(403, "action_denied")
        return save_draft(db, member, payload, write, response)
    if payload.action in ("refer", "reproduce"):
        return refer(db, actor, member, roles, payload, write, response)
    if payload.action.startswith("regression_"):
        if "operator" not in roles or payload.caseVersionId or payload.profile or payload.reason:
            raise Problem(403, "action_denied")
        from app.regression import dispatch_scope
        return write.replay(response) or dispatch_scope(db, actor, member, payload, write, response)
    if payload.action in ("approve", "reject", "verify"):
        return repair_action(db, actor, member, roles, payload, write, response)
    if payload.reason is not None:
        raise Problem(422, "unexpected_reason")
    if payload.action in ("reserve", "release"):
        if "operator" not in roles:
            raise Problem(403, "action_denied")
        return write.replay(response) or lab.handle(db, member, write, payload, response)
    job = None
    if payload.action != "queue":
        job = db.scalar(select(Execution).where(Execution.project_id == projectId,
                        Execution.id == payload.jobId).with_for_update())
        if not job:
            raise Problem(404, "job_not_found")
        if job.requested_by != member.id or payload.profile or payload.caseVersionId:
            raise Problem(403, "action_denied")
    profile = job.profile if job else payload.profile
    if role(profile) not in roles:
        raise Problem(403, "action_denied")
    if saved := write.replay(response):
        return saved
    if job:
        check_version(write.match, etag(job))
        if payload.action == "retry":
            authorize(db, job)
            queue.admit(db)
        queue.change(job, payload.action, queue.attempts(db, job))
        if job.state == "cancelled":
            lab.close(db, job)
    else:
        if (profile not in PROFILES and profile != "mobile" and role(profile) != "integrator") or payload.jobId:
            raise Problem(403, "target_denied")
        event = None
        if role(profile) == "integrator":
            event, previous = pipeline.bind(db, projectId)
            if profile != "ci-" + digest(event):
                raise Problem(409, "build_changed")
            if previous:
                if previous.case_version_id != payload.caseVersionId:
                    raise Problem(409, "event_reused")
                return write.finish(response, "pipeline.replayed", previous, {"id": str(previous.id)},
                                    kind="execution", project_id=projectId, etag=etag(previous))
        case, check = approved(db, projectId, payload.caseVersionId, actor)
        queue.admit(db)
        extra = lab.bind(db, member) if profile == "mobile" else {}
        title = PROFILES.get(profile, "Mobile testing")
        if event:
            extra["event"] = event
            title = "Local pipeline · " + event["commit"][:8]
        job = Execution(id=uuid4(), project_id=projectId, requested_by=member.id,
                        baseline_id=_current_baseline(db, projectId), case_id=case.id,
                        case_version_id=payload.caseVersionId, profile=profile,
                        binding=dict(check=check, title=f"{case.code} · {title}", policy=queue.POLICY, **extra))
        db.add(job)
        if event:
            db.flush()
            pipeline.record(db, job, event)
    db.flush()
    return write.finish(response, "execution." + payload.action, job, {"id": str(job.id)}, kind="execution",
                        project_id=projectId, etag=etag(job))


@router.get("/pictures/{pictureId}", operation_id="executionPicture")
def picture(projectId: UUID, pictureId: UUID, request: Request, db: Db, actor: Actor):
    _, _, roles = _member(db, actor, projectId, write=True)
    if not set(roles).intersection({"operator", "independent_reviewer", "tester", "integrator"}):
        raise Problem(403, "artifact_denied")
    item = db.scalar(select(Artifact).join(Attempt).where(Artifact.project_id == projectId,
        Artifact.id == pictureId, Artifact.media == "image/png"))
    if not item:
        raise Problem(404, "artifact_unavailable")
    data = queue.reveal(item)
    audit(db, request, "artifact.read", actor_id=actor.id, project_id=projectId, subject_id=item.id)
    return {"png": base64.b64encode(data).decode()}


def refer(db, actor, member, roles, payload, write, response):
    from app import runs
    job = db.scalar(select(Execution).where(Execution.id == payload.jobId,
                    Execution.project_id == member.project_id).with_for_update())
    if not job or payload.caseVersionId or payload.profile or payload.reason:
        raise Problem(404, "job_not_found")
    opening = payload.action == "refer"
    if opening:
        allowed = "operator" in roles and job.requested_by == member.id
    else:
        allowed = "tester" in roles and job.requested_by != member.id
    if not allowed:
        raise Problem(403, "action_denied")
    if saved := write.replay(response):
        return saved
    check_version(write.match, etag(job))
    history = queue.attempts(db, job)
    case, _ = approved(db, job.project_id, job.case_version_id, actor)
    if (job.baseline_id != _current_baseline(db, job.project_id) or job.state != "completed"
            or not history or history[-1].outcome != "failed"):
        raise Problem(409, "source_changed")
    attempt = history[-1]
    referral = db.scalar(select(Referral).where(Referral.attempt_id == attempt.id))
    if opening and not referral:
        db.add(Referral(project_id=job.project_id, attempt_id=attempt.id))
    elif not opening and referral and not referral.run_id:
        assignee = runs._assignee(db, job.project_id, member.id, [case], lambda _: "/jobId")
        run = runs.assign(db, job.project_id, member, assignee, [db.get(CaseVersion, job.case_version_id)], [case])
        referral.run_id = run.id
        audit(db, write.request, "run.created", actor_id=actor.id, project_id=job.project_id, subject_id=run.id)
    else:
        raise Problem(409, "transition_denied")
    job.version += 1
    db.flush()
    return write.finish(response, "execution." + payload.action, job, {"id": str(job.id)},
                        kind="execution", project_id=member.project_id, etag=etag(job))


def main():
    import sys
    import time
    if sys.argv[1:] == ["--check"]:
        # Keep migration metadata private. Probe only the service's own tables and columns.
        with queue.runtime_engine().connect() as connection:
            for model in (Execution, Attempt, Artifact, Referral, RequestDraft):
                connection.execute(select(model).limit(0))
        return
    project = None
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture-project":
        if queue.runtime_engine().url.database != "qualivern_test":
            raise SystemExit("The fixture dispatcher requires the local test database.")
        project = UUID(sys.argv[2])
    elif sys.argv[1:]:
        raise SystemExit("Unknown worker option.")
    while True:
        if not queue.dispatch(authorize, validate, project_id=project):
            time.sleep(.25 if project else 2)


if __name__ == "__main__":
    main()
