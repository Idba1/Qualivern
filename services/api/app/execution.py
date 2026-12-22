"""Private service-side dispatcher. The child receives a fixed fixture name over a private pipe."""
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import Problem, settings
from app.database import runtime_engine
from app.models import Artifact, Attempt, AuditEvent, Execution

LIVE = ("queued", "running", "cancelling")
LIMIT = 16
POLICY = "local-fixtures-v1"
CHILD = Path(__file__).with_name("fixture_worker.py")


def now():
    return datetime.now(UTC)


def event(db, row, action, reason="ok"):
    db.add(AuditEvent(project_id=row.project_id, service_ref="local-dispatch",
                      action=action, subject_kind=row.__tablename__, subject_id=row.id,
                      outcome="accepted", reason_code=reason, correlation_id=row.id, policy_ref=POLICY))


def cipher():
    key = settings().secret
    if not key:
        raise Problem(503, "storage_disabled")
    return AESGCM(hmac.digest(key, b"qualivern/evidence/v1", "sha256"))


def aad(item):
    return f"{item.project_id}/{item.attempt_id}/{item.result_id}/{item.id}/{item.media}".encode()


def retain(db, project, media, data, *, attempt=None, result=None):
    if not data or len(data) > 524288 or media not in ("image/png", "application/json"):
        raise Problem(422, "unsafe_evidence")
    item = Artifact(id=uuid4(), project_id=project, media=media, attempt_id=attempt, result_id=result,
                    expires=now() + timedelta(hours=24), digest=sha256(data).hexdigest(), state="redacted")
    nonce = os.urandom(12)
    item.encrypted = nonce + cipher().encrypt(nonce, data, aad(item))
    db.add(item)
    event(db, item, "artifact.stored")
    return item


def reveal(item):
    if item.state != "redacted" or item.expires <= now() or not item.encrypted:
        raise Problem(404, "artifact_unavailable")
    try:
        data = cipher().decrypt(item.encrypted[:12], item.encrypted[12:], aad(item))
    except (ValueError, InvalidTag):
        raise Problem(409, "artifact_corrupt") from None
    if sha256(data).hexdigest() != item.digest:
        raise Problem(409, "artifact_corrupt")
    return data


def maintain(db):
    from app import lab
    lab.expire(db)
    for item in db.scalars(select(Artifact).where(Artifact.expires <= now(), Artifact.encrypted.is_not(None))
                           .limit(100).with_for_update(skip_locked=True)):
        item.encrypted, item.state = None, "expired"
        event(db, item, "artifact.expired")
    for job, attempt in db.execute(select(Execution, Attempt).join(Attempt).where(
            Attempt.finished.is_(None), Attempt.lease <= now()).with_for_update(skip_locked=True)):
        finish(db, job, attempt, "interrupted")


def admit(db, count=1):
    db.execute(select(func.pg_advisory_xact_lock(712630)))
    size = db.scalar(select(func.count()).select_from(Execution).where(Execution.state.in_(LIVE)))
    if size + count > LIMIT:
        raise Problem(429, "queue_full", headers={"Retry-After": "10"})


def change(job, action, history):
    if action == "cancel" and job.state in ("queued", "running"):
        job.state = "cancelled" if job.state == "queued" else "cancelling"
    elif action == "retry" and job.state == "incomplete" and len(history) == 1:
        job.state = "queued"
    else:
        raise Problem(409, "transition_denied")
    job.version += 1


def attempts(db, job):
    return db.scalars(select(Attempt).where(Attempt.job_id == job.id).order_by(Attempt.number)).all()


def claim(db, authorize, *, project_id=None):
    pending = select(Execution).where(Execution.state == "queued")
    if project_id is None:
        maintain(db)
    else:
        # A scoped test dispatcher must never claim or expire other projects' work.
        pending = pending.where(Execution.project_id == project_id)
    job = db.scalar(pending.order_by(
        Execution.created_at, Execution.id).limit(1).with_for_update(skip_locked=True))
    if not job:
        return
    try:
        command = authorize(db, job)
    except Problem as error:
        from app import lab
        lab.close(db, job)
        job.state = "blocked"
        job.version += 1
        event(db, job, "execution.blocked", error.code)
        return
    start = now()
    attempt = Attempt(id=uuid4(), project_id=job.project_id, job_id=job.id, number=len(attempts(db, job)) + 1,
                      created_at=start, lease=start + timedelta(seconds=45))
    db.add(attempt)
    job.state = "running"
    job.version += 1
    event(db, attempt, "attempt.dispatched")
    return job.id, attempt.id, command


def current(db, job_id, attempt_id):
    job = db.get(Execution, job_id, with_for_update=True)
    attempt = db.get(Attempt, attempt_id)
    if not job or not attempt or attempt.job_id != job.id or attempt.finished or attempt.lease <= now():
        raise Problem(409, "lease_lost")
    return job, attempt


def finish(db, job, attempt, outcome, observation=None):
    if job.state == "cancelling" and outcome != "interrupted":
        outcome, observation = "cancelled", None
    from app import lab
    lab.close(db, job, clean=outcome in ("passed", "failed"))
    job.state = "completed" if outcome in ("passed", "failed") else outcome
    job.version += 1
    attempt.finished, attempt.outcome, attempt.observation = now(), outcome, observation
    event(db, attempt, "attempt.finished", outcome)


def launch(command, cancelled):
    # Only trusted, source-controlled programs. Never pass DB, provider, proxy or signing settings.
    with tempfile.TemporaryDirectory(prefix="qv-") as root:
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "USERPROFILE", "APPDATA", "LOCALAPPDATA") if k in os.environ}
        env.update(TMP=root, TEMP=root, HOME=root)
        if command["profile"] == "mobile":
            env["ANDROID_HOME"] = os.environ["ANDROID_HOME"]
        executable = os.getenv("QV_FIXTURE_PYTHON", sys.executable)
        with subprocess.Popen([executable, "-I", str(CHILD)], cwd=root, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
            deadline = time.monotonic() + 30
            payload = json.dumps(command).encode()
            try:
                while True:
                    try:
                        data, _ = child.communicate(payload, timeout=.5)
                        if child.returncode or len(data) > 750000:
                            return None
                        return json.loads(data)
                    except subprocess.TimeoutExpired:
                        payload = None
                        if cancelled():
                            child.kill()
                            child.wait()
                            return {"status": "cancelled"}
                        if time.monotonic() >= deadline:
                            return None
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()


def dispatch(authorize, validate, engine=None, *, project_id=None):
    engine = engine or runtime_engine()
    with Session(engine) as db, db.begin():
        ticket = claim(db, authorize, project_id=project_id)
    if not ticket:
        return False
    jid, aid, command = ticket

    def cancelled():
        with Session(engine) as db:
            return current(db, jid, aid)[0].state == "cancelling"

    try:
        try:
            result = {"status": "cancelled"} if cancelled() else launch(command, cancelled)
        except (OSError, KeyError, ValueError, subprocess.SubprocessError):
            result = None
        with Session(engine) as db, db.begin():
            job, attempt = current(db, jid, aid)
            if result is None:
                finish(db, job, attempt, "interrupted")
            elif job.state == "cancelling":
                finish(db, job, attempt, "cancelled")
            else:
                try:
                    outcome, observation, screenshot = validate(command, result)
                    if screenshot:
                        retain(db, job.project_id, "image/png", screenshot, attempt=aid)
                    finish(db, job, attempt, outcome, observation)
                except (ValueError, KeyError, TypeError, Problem):
                    finish(db, job, attempt, "interrupted")
    except Problem as exc:
        if exc.code != "lease_lost":
            raise
    return True
