"""M10 read-only release readiness. No policy (D5), so no score, decision or passed gate exists."""

from tests.test_m01_contract import call
from tests.test_regression import setup
from tests.test_workspaces import bearer, create, write


def readiness(client, project, headers, **query):
    return call(client, "getReadiness", projectId=project, headers=headers, query=query or None).json()


def test_readiness_shows_facts_and_withholds_every_decision(client, db, make_user):
    s = setup(client, db, make_user)
    project = s["project"]
    body = readiness(client, project, s["reader"])
    assert body["baseline"]["current"] and body["score"] is None
    assert body["decision"] == {"state": "withheld", "reason": "release_policy_required"}
    assert body["policy"]["state"] == "not_approved" and body["viewer"] == {"canDecide": False, "canOverride": False}
    gates = {gate["key"]: gate for gate in body["gates"]}
    # No unknown gate is ever passed. Only available, stale or unavailable exist.
    assert {gate["state"] for gate in body["gates"]} <= {"available", "stale", "unavailable"}
    assert gates["traceability"]["state"] == "available" and gates["traceability"]["figures"]["requirements"] == 2
    # The only finished run is on the replaced baseline, so manual testing has no current evidence.
    assert (gates["manual_testing"]["state"], gates["manual_testing"]["reason"]) == ("unavailable", "no_completed_run")
    assert gates["regression"]["reason"] == "no_scope"
    assert gates["traceability"]["sourceTime"] == body["baseline"]["createdAt"]
    for key in ("web_automation", "api_testing", "non_functional"):
        assert (gates[key]["state"], gates[key]["reason"]) == ("unavailable", "no_completed_run")
        assert not gates[key]["decisions"] and gates[key]["link"] == "execution"
    assert gates["mobile_testing"]["state"] == "unavailable"
    assert gates["mobile_testing"]["reason"] == "lab_unavailable"
    kinds = {item["kind"]: item["count"] for item in body["blockers"]}
    assert kinds["unreconciled_impact"] >= 1

    # A historical baseline shows its evidence as stale, never current.
    old = next(item for item in body["baselines"] if not item["current"])
    history = readiness(client, project, s["reader"], baselineId=old["id"])
    manual = next(gate for gate in history["gates"] if gate["key"] == "manual_testing")
    assert (manual["state"], manual["reason"], manual["figures"]["passed"]) == ("stale", "baseline_superseded", 1)

    # Direct writes are refused for everyone, administrators included.
    for headers in (s["reviewer"], s["author"]):
        assert call(client, "recordReleaseDecision", expected=403, projectId=project, headers=write(headers),
                    body={}).json()["code"] == "release_policy_required"


def test_readiness_without_a_baseline_and_for_strangers(client, db, user, make_user):
    owner = bearer(client, "Morgan")
    project = create(client, owner).json()["id"]
    body = readiness(client, project, owner)
    assert body["baseline"] is None and body["gates"][0]["reason"] == "baseline_required"
    make_user("Sam")
    call(client, "getReadiness", expected=404, projectId=project, headers=bearer(client, "Sam"))


def test_configurable_inspection_policy_cannot_authorize_release():
    import pytest
    from datetime import UTC, datetime, timedelta
    from app.release_policy import EvidencePolicy, inspect
    at = datetime.now(UTC)
    policy = EvidencePolicy(version="sample-1", required=("manual_testing", "defects"), max_age_seconds=60)
    gates = [{"key": "manual_testing", "state": "available", "sourceTime": (at - timedelta(seconds=61)).isoformat()}]
    assert policy.classify(gates, at) == {"manual_testing": "stale", "defects": "unavailable"}
    response = inspect({"gates": gates, "score": 100}, at, policy)
    assert response["score"] is None and response["viewer"]["canOverride"] is False
    with pytest.raises(ValueError):
        EvidencePolicy(version="unsafe", required=("defects",), score=100)
