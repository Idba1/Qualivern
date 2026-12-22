"""Verified local build inbox. There is no remote CI or deployment transport."""
import hashlib
import hmac
import json
from pathlib import Path

from sqlalchemy import select, func

from app.core import Problem, settings
from app.models import BuildReceipt, Execution
from app.protocol import digest

ROOT = Path(__file__).resolve().parents[3]
REPO = "Idba1/Qualivern"


def path(project):
    return ROOT / ".local/tls" / f"build-{project}.json"


def sign(key, body):
    return hmac.digest(key, b"build-v1/" + digest(body).encode(), "sha256").hex()


def read(project):
    import re
    try:
        data = json.loads(path(project).read_bytes())
        signature = data.pop("signature")
        if (settings().secret and hmac.compare_digest(sign(settings().secret, data), signature)
                and data == dict(project=str(project), repository=REPO, branch="main", commit=data["commit"],
                                 build=data["build"], pipeline="checkout-v1")
                and re.fullmatch("[a-f0-9]{40}", data["commit"]) and re.fullmatch("[a-f0-9]{64}", data["build"])):
            return data
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def bind(db, project):
    event = read(project)
    if not event:
        raise Problem(403, "connector_disabled")
    db.execute(select(func.pg_advisory_xact_lock(712632)))
    previous = db.scalar(select(Execution).join(BuildReceipt).where(
        BuildReceipt.project_id == project, BuildReceipt.event_key == digest(event)))
    return event, previous


def record(db, job, event):
    db.add(BuildReceipt(project_id=job.project_id, job_id=job.id, event_key=digest(event)))


def issue(project):
    """Build before signing. Only the local developer can run this command."""
    import subprocess
    import os

    def git(*args):
        return subprocess.check_output(["git", *args], text=True, cwd=ROOT).strip()

    def revision():
        if git("branch", "--show-current") != "main" or git("status", "--porcelain", "--", "apps/web"):
            raise SystemExit("Requires a clean web tree on main.")
        return git("rev-parse", "HEAD")

    commit = revision()
    web = ROOT / "apps/web"
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "COMSPEC"}}
    env["npm_config_offline"] = "true"
    subprocess.run(["npm.cmd", "run", "build"], cwd=web, env=env, check=True)
    if revision() != commit:
        raise SystemExit("Build source changed.")
    dist = web / "dist"
    files = [(str(p.relative_to(dist)), hashlib.sha256(p.read_bytes()).hexdigest())
             for p in sorted(dist.rglob("*")) if p.is_file()]
    if not files or not (dist / "index.html").exists():
        raise SystemExit("Missing web build.")
    data = dict(project=str(project), repository=REPO, branch="main", commit=commit, build=digest(files),
                pipeline="checkout-v1")
    key = (ROOT / ".local/tls/m01-signing.key").read_bytes()
    data["signature"] = sign(key, data)
    target = path(project)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(data), encoding="utf8")
    temp.replace(target)


if __name__ == "__main__":
    import sys
    from uuid import UUID
    issue(UUID(sys.argv[1]))
