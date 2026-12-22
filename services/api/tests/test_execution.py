"""Only synthetic attempts, in the existing rollback transaction."""
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app import execution as jobs
from app.core import Problem
from app.models import Baseline, CaseVersion, Execution, Membership
from tests.test_case_reviews import review_data  # noqa: F401


@pytest.fixture
def queued(db, review_data):
    pid = UUID(str(review_data[0]))
    version = db.scalar(select(CaseVersion).where(CaseVersion.project_id == pid))
    job = Execution(project_id=pid, case_id=version.case_id, case_version_id=version.id, binding={},
                    requested_by=db.scalar(select(Membership.id).where(Membership.project_id == pid)),
                    profile="fixture", baseline_id=db.scalar(select(Baseline.id).where(Baseline.project_id == pid)))
    db.add(job)
    db.flush()
    return job


def test_queue_and_worker_fencing(db, queued, monkeypatch):
    monkeypatch.setattr(jobs, "LIMIT", 1)
    with pytest.raises(Problem, match="queue_full"):
        jobs.admit(db)
    jid, aid, _ = jobs.claim(db, lambda *_: {})
    assert jobs.claim(db, lambda *_: {}) is None
    with pytest.raises(Problem, match="lease_lost"):
        jobs.current(db, jid, uuid4())
    job, attempt = jobs.current(db, jid, aid)
    jobs.change(job, "cancel", [attempt])
    jobs.finish(db, job, attempt, "passed")
    assert job.state == attempt.outcome == "cancelled"
    with pytest.raises(Problem, match="lease_lost"):
        jobs.current(db, jid, aid)


def test_cancel_before_claim(db, queued):
    jobs.change(queued, "cancel", [])
    assert jobs.claim(db, lambda *_: pytest.fail("dispatched")) is None


def test_retry_bound_loss_and_evidence(db, queued, monkeypatch):
    jid, aid, _ = jobs.claim(db, lambda *_: {})
    job, attempt = jobs.current(db, jid, aid)
    item = jobs.retain(db, job.project_id, "application/json", b'{"step":1}', attempt=aid)
    assert jobs.reveal(item) == b'{"step":1}' and b'"step"' not in item.encrypted
    item.encrypted = b"X" + item.encrypted[1:] if item.encrypted[0] != 88 else b"Y" + item.encrypted[1:]
    with pytest.raises(Problem, match="artifact_corrupt"):
        jobs.reveal(item)
    jobs.finish(db, job, attempt, "incomplete")
    jobs.change(job, "retry", jobs.attempts(db, job))
    _, second, _ = jobs.claim(db, lambda *_: {})
    assert aid != second
    future = jobs.now() + timedelta(days=2)
    monkeypatch.setattr(jobs, "now", lambda: future)
    with pytest.raises(Problem, match="lease_lost"):
        jobs.current(db, jid, second)
    jobs.maintain(db)
    assert item.encrypted is None and item.state == "expired"
    assert job.state == "interrupted"
    with pytest.raises(Problem, match="transition_denied"):
        jobs.change(job, "retry", jobs.attempts(db, job))
    assert len(jobs.attempts(db, job)) == 2
