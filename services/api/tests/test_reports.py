"""M16 protected report previews. Snapshots freeze what was seen; export and publication wait for D7."""

from sqlalchemy import func, select

from app.models import ReportSnapshot
from tests.test_case_reviews import review_data  # noqa: F401
from tests.test_m01_contract import call
from tests.test_regression import finish, setup
from tests.test_runs import create as run
from tests.test_workspaces import bearer, create, write


def preview(client, project, headers, template, expected=201, **extra):
    return call(client, "createReportPreview", expected=expected, projectId=project, headers=write(headers),
                body={"template": template} | extra)


def sections(body):
    return {section["key"]: section for section in body["sections"]}


def test_previews_bind_exact_baselines_and_keep_planned_apart_from_executed(client, db, make_user):
    s = setup(client, db, make_user)
    project = s["project"]
    summary = preview(client, project, s["reader"], "test_summary")
    body = summary.json()
    assert summary.headers["location"].endswith(body["id"]) and body["code"] == "RPT-1"
    assert body["baseline"]["current"] and body["freshness"] == "current" and body["score"] is None
    assert body["distribution"] == {"status": "disabled", "reason": "distribution_policy_required", "decision": "D7"}
    parts = sections(body)
    assert list(parts) == ["planned", "executed", "defects"]
    assert parts["planned"]["figures"]["approved"] >= 2 and parts["planned"]["state"] == "available"
    # The only finished run is on the replaced baseline, so nothing counts as executed here.
    assert (parts["executed"]["state"], parts["executed"]["reason"]) == ("unavailable", "no_completed_run")
    assert parts["executed"]["figures"]["passed"] == 0

    # Binding the replaced baseline shows its passed run, labelled stale, never current.
    old = next(item for item in call(client, "getTrace", projectId=project, headers=s["reader"]).json()["baselines"]
               if not item["current"])
    history = preview(client, project, s["reader"], "test_summary", baselineId=old["id"]).json()
    executed = sections(history)["executed"]
    assert (executed["state"], executed["reason"], executed["figures"]["passed"]) == ("stale", "baseline_superseded", 1)
    assert history["freshness"] == "baseline_superseded" and executed["rows"][0]["cells"][2] == "passed"

    coverage = sections(preview(client, project, s["reader"], "coverage").json())["coverage"]
    assert coverage["figures"]["requirements"] == 2 and len(coverage["rows"]) == 2
    readiness = sections(preview(client, project, s["author"], "readiness").json())
    assert readiness["decision"]["rows"][0]["cells"] == ["withheld", "release_policy_required"]
    assert {row["cells"][1] for row in readiness["gates"]["rows"]} <= {"available", "stale", "unavailable"}
    assert sections(preview(client, project, s["reader"], "defects").json())["defects"]["rows"] == []

    listed = call(client, "listReportPreviews", projectId=project, headers=s["reviewer"]).json()["items"]
    # The suite shares one transaction, so creation times tie; compare by code.
    assert {item["code"]: item["baseline"]["current"] for item in listed} == {
        "RPT-1": True, "RPT-2": False, "RPT-3": True, "RPT-4": True, "RPT-5": True}


def test_snapshots_never_change_and_distribution_is_refused(client, db, make_user):
    s = setup(client, db, make_user)
    project = s["project"]
    made = preview(client, project, s["reader"], "test_summary").json()
    # Later work changes the records, but the reopened snapshot keeps what was seen and when.
    finish(client, project, s["casey_headers"],
           run(client, project, s["taylor_headers"], s["casey"], [s["tc2"]]).json())
    reopened = call(client, "getReportPreview", projectId=project, reportId=made["id"], headers=s["author"])
    assert reopened.json() == made
    fresh = sections(preview(client, project, s["reader"], "test_summary").json())["executed"]
    assert fresh["state"] == "available" and fresh["figures"]["passed"] == 1
    assert fresh["figures"]["casesExecuted"] == 1

    for operation, code in (("exportReport", "export_disabled"), ("publishReport", "publication_disabled")):
        refused = call(client, operation, expected=403, projectId=project, reportId=made["id"],
                       headers=write(s["reviewer"]), body={})
        assert refused.json()["code"] == code
    assert db.scalar(select(func.count()).select_from(ReportSnapshot).where(ReportSnapshot.project_id == project)) == 2

    # Replays return the first receipt instead of a second snapshot.
    headers = write(s["reader"])
    first = call(client, "createReportPreview", expected=201, projectId=project, headers=headers,
                 body={"template": "coverage"}).json()
    again = call(client, "createReportPreview", expected=201, projectId=project, headers=headers,
                 body={"template": "coverage"}).json()
    assert first == again and db.scalar(select(func.count()).select_from(ReportSnapshot).where(ReportSnapshot.project_id == project)) == 3


def test_previews_need_a_baseline_and_membership(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    project = create(client, owner).json()["id"]
    assert preview(client, project, owner, "coverage", expected=409).json()["code"] == "baseline_required"
    preview(client, project, owner, "weekly", expected=422)
    make_user("Sam")
    stranger = bearer(client, "Sam")
    call(client, "listReportPreviews", expected=404, projectId=project, headers=stranger)
    preview(client, project, stranger, "coverage", expected=404)


def test_admin_local_summary_excludes_source_text(client, db, review_data, monkeypatch):
    project, owner, author, _, reviewer, records = review_data
    from tests.test_requirements import url
    report = preview(client, project, owner, "coverage").json()
    assert report["canSaveLocal"] is True
    path = url(project, "report-previews", report["id"], "exports")
    for headers in (author, reviewer):
        assert client.post(path, headers=write(headers), json={}).status_code == 403
    response = client.post(path, headers=write(owner), json={})
    assert response.status_code == 200, response.text
    assert response.json()["digest"] == report["contentHash"] and response.headers["cache-control"] == "no-store"
    assert set(response.json()["sections"][0]) == {"key", "state", "figures"}
    assert "Pay for an order" not in response.text and "Morgan" not in response.text
    other = preview(client, project, author, "coverage").json()
    assert other["canSaveLocal"] is False
    assert call(client, "getReportPreview", projectId=project, reportId=other["id"], headers=owner).json()["canSaveLocal"] is False
    assert client.post(url(project, "report-previews", other["id"], "exports"),
                       headers=write(owner), json={}).status_code == 403

    from app import reports
    from datetime import datetime, timedelta

    class NextDay(datetime):
        @classmethod
        def now(cls, tz=None):
            return super().now(tz) + timedelta(hours=25)

    ids = dict(projectId=project, reportId=report["id"])
    with monkeypatch.context() as patch:
        patch.setattr(reports, "datetime", NextDay)
        expired = call(client, "getReportPreview", headers=owner, **ids)
        assert expired.json()["canSaveLocal"] is False
        assert client.post(path, headers=write(owner), json={}).status_code == 403

    monkeypatch.setattr(reports, "digest", lambda *args: "0" * 64)
    corrupt = call(client, "getReportPreview", expected=409, headers=owner, **ids)
    assert corrupt.json()["code"] == "snapshot_corrupt"
    assert client.post(path, headers=write(owner), json={}).status_code == 409
