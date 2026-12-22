"""An empty inventory is normal. Only a pinned, dedicated local AVD may run the checkout test."""
from datetime import timedelta
import os
import re
from uuid import UUID, uuid4

from sqlalchemy import select, func

from app.core import Problem
from app.execution import now, event
from app.models import LabLease
from app.protocol import tag, check_version


def inventory():
    # The lab owner pins both preinstalled packages and one emulator, never the client device.
    value = os.getenv("QV_CHECKOUT_LAB", "")
    if not re.fullmatch(r"emulator-55[5-8][02468]:[a-f0-9]{64}:[a-f0-9]{64}", value):
        return None
    return value.split(":", 1)


def update(db, lease, state):
    lease.version += 1
    lease.state = state
    event(db, lease, "lab." + state)


def expire(db):
    for row in db.scalars(select(LabLease).where(LabLease.expires <= now(), LabLease.state.in_(
            ("reserved", "queued", "running"))).with_for_update(skip_locked=True)):
        update(db, row, "quarantined" if row.state == "running" else "released")


def active(db, target):
    return db.scalar(select(LabLease).where(LabLease.target == target, LabLease.state != "released"))


def controls(db, member, options):
    config = inventory()
    if not config:
        return []
    target, build = config
    lease = active(db, target)
    mine = lease and lease.owner_id == member.id and lease.project_id == member.project_id
    available = mine and lease.state == "reserved" and lease.expires > now() and lease.build == build
    if available:
        options.append(dict(id="mobile", label="Mobile testing · " + target))
    return [dict(id=str(lease.id if mine else member.id), title="Android lab · " + target,
                 lines=["App and test SHA-256 " + build] + (["Expires " + lease.expires.isoformat()] if mine else []),
                 state=lease.state if mine else "busy" if lease else "available",
                 tag=tag("lab", lease, lease.state) if mine else "", pictures=[],
                 actions=["reserve"] if not lease else ["release"] if available else [])]


def handle(db, member, write, payload, response):
    config = inventory()
    if not config or payload.caseVersionId or payload.profile:
        raise Problem(403, "lab_disabled")
    target, build = config
    db.execute(select(func.pg_advisory_xact_lock(712631)))
    expire(db)
    lease = active(db, target)
    if payload.action == "reserve":
        if lease or payload.jobId != member.id:
            raise Problem(409, "device_busy")
        lease = LabLease(id=uuid4(), target=target, build=build, owner_id=member.id, project_id=member.project_id,
                         expires=now() + timedelta(minutes=5))
        db.add(lease)
    else:
        if not lease or lease.id != payload.jobId or lease.owner_id != member.id:
            raise Problem(403, "lease_denied")
        lease = db.get(LabLease, lease.id, with_for_update=True, populate_existing=True)
        check_version(write.match, tag("lab", lease, lease.state))
        if lease.state != "reserved":
            raise Problem(409, "device_busy")
        update(db, lease, "released")
    db.flush()
    return write.finish(response, "lab." + payload.action, lease, {"id": str(lease.id)},
                        kind="lab", project_id=member.project_id)


def bind(db, member):
    config = inventory()
    if not config:
        raise Problem(403, "lab_disabled")
    target, build = config
    lease = db.scalar(select(LabLease).where(LabLease.target == target, LabLease.build == build,
        LabLease.project_id == member.project_id, LabLease.owner_id == member.id,
        LabLease.state == "reserved").with_for_update())
    if not lease or lease.expires <= now() + timedelta(seconds=45):
        raise Problem(409, "lease_unavailable")
    update(db, lease, "queued")
    return {"lease": str(lease.id), "target": target, "build": build}


def dispatch(db, job):
    lease = db.get(LabLease, UUID(job.binding["lease"]), with_for_update=True)
    if (not lease or lease.owner_id != job.requested_by or lease.project_id != job.project_id
            or lease.state != "queued" or lease.expires <= now() + timedelta(seconds=45)
            or inventory() != [lease.target, lease.build] or lease.build != job.binding["build"]):
        raise Problem(409, "lease_unavailable")
    update(db, lease, "running")
    return dict(profile="mobile", target=lease.target, build=lease.build)


def close(db, job, clean=False):
    if job.profile == "mobile":
        lease = db.get(LabLease, UUID(job.binding["lease"]), with_for_update=True)
        if lease.state in ("running", "queued"):
            update(db, lease, "released" if lease.state == "queued" or clean else "quarantined")
