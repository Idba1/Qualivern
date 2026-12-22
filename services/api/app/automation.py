"""Project-scoped execution catalog and actions shared by both clients."""
import base64
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app import execution as queue, reviews, lab
from app.auth import Db
from app.core import Problem, audit
from app.models import (Artifact, Assertion, AssertionSource, Attempt, CaseVersion, Execution,
                        Membership, TestCase, TestStep, User)
from app.protocol import Write, check_version, tag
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
    action: Literal["queue", "cancel", "retry", "reserve", "release"]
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
    return "operator"


def authorize(db, job):
    actor = db.get(User, db.get(Membership, job.requested_by).user_id)
    _, member, roles = _member(db, actor, job.project_id, write=True)
    if (actor.status != "active" or member.id != job.requested_by or role(job.profile) not in roles
            or (job.profile not in PROFILES and job.profile != "mobile")):
        raise Problem(403, "dispatch_denied")
    case, binding = approved(db, job.project_id, job.case_version_id, actor)
    if (case.id != job.case_id or _current_baseline(db, job.project_id) != job.baseline_id
            or binding != job.binding["check"] or job.binding["policy"] != queue.POLICY):
        raise Problem(409, "source_changed")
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
    if job.profile == "mobile":
        lines.extend([job.binding["target"], job.binding["build"]])
    pictures = []
    for attempt in history:
        lines.append(f"Attempt {attempt.number} · {attempt.outcome or 'running'} · {attempt.id}")
        lines.extend(f"{key} = {value}" for key, value in (attempt.observation or {}).items())
        for item in db.scalars(select(Artifact).where(Artifact.attempt_id == attempt.id)):
            if item.state == "redacted" and item.expires > queue.now():
                pictures.append(str(item.id))
            else:
                lines.append("Evidence unavailable")
    return dict(id=str(job.id), title=job.binding["title"], state=job.state, tag=etag(job),
                lines=lines, actions=actions, pictures=pictures)


@router.get("", operation_id="executionBoard")
def board(projectId: UUID, db: Db, actor: Actor):
    _, member, roles = _member(db, actor, projectId)
    options = [dict(id=k, label=v) for k, v in PROFILES.items() if role(k) in roles]
    controls = lab.controls(db, member, options) if "operator" in roles else []
    cases = []
    if options:
        for version in db.scalars(select(CaseVersion).where(CaseVersion.id.in_(
                reviews.approved_versions(projectId))).order_by(CaseVersion.created_at)):
            case = db.get(TestCase, version.case_id)
            if compatible(db, version) and actor.id not in _involved(db, case):
                cases.append(dict(id=str(version.id), label=f"{case.code} · r{version.revision} · {version.title}"))
    jobs = db.scalars(select(Execution).where(Execution.project_id == projectId)
                      .order_by(Execution.created_at.desc(), Execution.id.desc()))
    return dict(projectId=str(projectId), profiles=options, cases=cases,
                jobs=controls + [view(db, job, member, roles) for job in jobs])


@router.post("", operation_id="executionCommand")
def command(projectId: UUID, payload: Command, request: Request, response: Response, db: Db, actor: Actor):
    _, member, roles = _member(db, actor, projectId, write=True)
    write = Write(db, request, actor, payload)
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
        if (profile not in PROFILES and profile != "mobile") or payload.jobId:
            raise Problem(403, "target_denied")
        case, check = approved(db, projectId, payload.caseVersionId, actor)
        queue.admit(db)
        extra = lab.bind(db, member) if profile == "mobile" else {}
        title = PROFILES.get(profile, "Mobile testing")
        job = Execution(id=uuid4(), project_id=projectId, requested_by=member.id,
                        baseline_id=_current_baseline(db, projectId), case_id=case.id,
                        case_version_id=payload.caseVersionId, profile=profile,
                        binding=dict(check=check, title=f"{case.code} · {title}", policy=queue.POLICY, **extra))
        db.add(job)
    db.flush()
    return write.finish(response, "execution." + payload.action, job, {"id": str(job.id)}, kind="execution",
                        project_id=projectId, etag=etag(job))


@router.get("/pictures/{pictureId}", operation_id="executionPicture")
def picture(projectId: UUID, pictureId: UUID, request: Request, db: Db, actor: Actor):
    _member(db, actor, projectId)
    item = db.scalar(select(Artifact).join(Attempt).where(Artifact.project_id == projectId,
        Artifact.id == pictureId, Artifact.media == "image/png"))
    if not item:
        raise Problem(404, "artifact_unavailable")
    data = queue.reveal(item)
    audit(db, request, "artifact.read", actor_id=actor.id, project_id=projectId, subject_id=item.id)
    return {"png": base64.b64encode(data).decode()}


def main():
    import time
    while True:
        if not queue.dispatch(authorize, validate):
            time.sleep(2)


if __name__ == "__main__":
    main()
