"""M04 deterministic validation (QR-06). Synthetic data in rollback-only transactions."""

from hashlib import sha256
from uuid import uuid4

from sqlalchemy import select

from app import verifier
from app.models import Validation, ValidationFinding
from tests.test_cases import approved, generate
from tests.test_requirements import STORY, url
from tests.test_review import confirm, decide, reviewed, submitted
from tests.test_workspaces import write

CAP = "Refunds of at most 5000 BDT are approved."
V1 = {"id": "r1", "clauseId": "c1", "condition": "Refund amount entered", "comparator": "<=",
      "threshold": "5000", "unit": "BDT", "consequence": "Approve the refund", "otherwise": "Reject the refund"}


def step(expected, value=None, expects=None, text=CAP, clause="c1", kind="rule", ordinal=1):
    return {"ordinal": ordinal, "assertion_id": str(uuid4()), "expected": expected,
            "input": {"value": value, "unit": "BDT"} if value else None,
            "predicate": {"expects": expects} if expects else None,
            "sources": [{"clause_id": clause, "kind": kind, "text": text,
                         "fragment_hash": sha256(text.encode()).hexdigest()}] if text else []}


def classes(steps, rules, stale=False):
    outcome, findings = verifier.evaluate(steps, rules, stale)
    return outcome, [(item["class"], item["reason"]) for item in findings]


def test_the_srs_refund_fixture_keeps_one_finding_per_assertion():
    rules = {"c1": V1}
    # V1 contradicts approving 6000, equality passes, and the two-way rule supports rejection.
    steps = [step("Approve the refund of 6000 BDT", "6000", "consequence", ordinal=1),
             step("Approve the refund of 5000 BDT", "5000", "consequence", ordinal=2),
             step("Reject the refund of 6000 BDT", "6000", "otherwise", ordinal=3),
             step("The refund settles within 7 days", ordinal=4)]
    outcome, findings = verifier.evaluate(steps, rules, False)
    assert outcome == "blocked"
    assert [(f["class"], f["reason"]) for f in findings] == [
        ("contradicted", "rule_contradicts"), ("supported", "rule_agrees"), ("supported", "rule_agrees"),
        ("unsupported", "value_not_in_source")]
    contradicted = findings[0]
    assert contradicted["clause_id"] == "c1"
    assert contradicted["evidence"]["claim"] == {"value": "6000", "unit": "BDT", "expects": "consequence"}
    assert contradicted["evidence"]["rules"][0]["holds"] is False
    assert contradicted["evidence"]["sources"][0]["text"] == CAP
    assert findings[3]["evidence"]["values"] == ["7"]

    # V2 raises the cap, so the old rejection of 6000 is now contradicted and 4000 stays supported.
    v2 = {"c1": {**V1, "threshold": "10000"}}
    text = "Refunds of at most 10000 BDT are approved."
    assert classes([step("Reject the refund of 6000 BDT", "6000", "otherwise", text=text),
                    step("Approve the refund of 4000 BDT", "4000", "consequence", text=text, ordinal=2)],
                   v2) == ("blocked", [("contradicted", "rule_contradicts"), ("supported", "rule_agrees")])


def test_one_way_rules_ambiguity_and_free_text_are_held_for_a_person():
    one_way = {"c1": {**V1, "otherwise": None}}
    # Permission below a cap never implies rejection above it.
    assert classes([step("Do not accept approval as met for 6000 BDT", "6000", "not_consequence")],
                   one_way) == ("held", [("held", "one_way_rule")])
    assert classes([step("Reject the refund of 6000 BDT", "6000", "otherwise")],
                   one_way) == ("blocked", [("unsupported", "no_alternative_outcome")])
    # Only "refunds normally allowed": no confirmed rule, so defer.
    assert classes([step("Approve the refund of 6000 BDT", "6000", "consequence",
                         text="Refunds are normally allowed.")], {}) == ("held", [("held", "rule_not_confirmed")])
    assert classes([step("Refund looks right")], {"c1": V1}) == ("held", [("held", "not_representable")])
    assert classes([step("Approve the refund of 5000 BDT", "5000", "consequence")], {"c1": V1}, stale=True) == (
        "held", [("held", "stale_source")])
    # Two cited rules that disagree on the same input need a person.
    other = {**V1, "id": "r2", "clauseId": "c2", "threshold": "3000"}
    both = step("Approve the refund of 4000 BDT", "4000", "consequence")
    both["sources"].append({"clause_id": "c2", "kind": "rule", "text": "Cap is 3000 BDT.",
                            "fragment_hash": sha256(b"Cap is 3000 BDT.").hexdigest()})
    assert classes([both], {"c1": V1, "c2": other}) == ("held", [("held", "conflicting_sources")])


def test_structure_and_citations_are_checked_first():
    assert classes([], {}) == ("blocked", [("structural", "no_steps")])
    assert classes([step("Approve")], {})[0] == "held"
    assert classes([step("Approve the refund", text=None)], {}) == ("blocked", [("structural", "missing_source")])
    assert classes([step(" ")], {}) == ("blocked", [("structural", "missing_expected")])
    tampered = step("Approve the refund of 5000 BDT", "5000", "consequence")
    tampered["sources"][0]["fragment_hash"] = "0" * 64
    assert classes([tampered], {"c1": V1}) == ("blocked", [("unsupported", "citation_mismatch")])
    shifted = step("Approve the refund of 5000 BDT", "5000", "consequence")
    shifted["sources"][0]["span_matches"] = False
    assert classes([shifted], {"c1": V1}) == ("blocked", [("unsupported", "citation_mismatch")])
    assert classes([step(" ", text=None)], {}, stale=True) == ("blocked", [("structural", "missing_expected")])
    gap = [step("Approve the refund of 5000 BDT", "5000", "consequence", ordinal=2)]
    assert classes(gap, {"c1": V1})[1][0] == ("structural", "step_order")


def test_a_claim_cannot_replace_the_actual_input_or_select_one_of_several_values():
    claim = step("Approve the refund", "5000", "consequence")
    claim["test_data"] = [{"name": "Refund", "value": "5000.00 BDT"}]
    assert classes([claim], {"c1": V1}) == ("clear", [("supported", "rule_agrees")])
    for values in (["6000 BDT"], ["5000 USD"], ["5000 BDT", "6000 BDT"]):
        claim["test_data"] = [{"name": "Refund", "value": value} for value in values]
        assert classes([claim], {"c1": V1}) == ("held", [("held", "input_mismatch")])


def validate(client, project, headers, case_id, version_id):
    return client.post(url(project, "cases", case_id, "validations"), headers=write(headers),
                       json={"caseVersionId": version_id})


def test_claim_only_change_invalidates_attempt_even_on_retry(client, db, make_user):
    project, _, author, _, _, requirement, rule = approved(client, db, make_user)
    cases = generate(client, project, author, requirement, ["functional"], {rule: "1"}).json()["cases"]
    case_id = next(item["id"] for item in cases if item["origin"] == "rule_example")
    path = url(project, "cases", case_id)
    opened = client.get(path, headers=author)
    head = opened.json()["head"]
    payload, headers = {"caseVersionId": head["id"]}, write(author)
    attempt = client.post(path + "/validations", headers=headers, json=payload).json()
    assert attempt["outcome"] == "clear"
    step, = head["steps"]
    evidence = attempt["findings"][0]["evidence"]
    assert evidence["sources"] == step["assertion"]["sources"]
    edit = {"title": head["title"], "steps": [{"action": step["action"], "testData": step["testData"],
            "expected": step["assertion"]["expected"], "sourceClauseIds": [rule],
            "claim": {"value": "1", "unit": "seconds", "expects": "not_consequence"}}]}
    saved = client.post(path + "/versions", headers=write(author, opened.headers["etag"]), json=edit)
    assert saved.status_code == 200, saved.text
    revised = saved.json()["head"]
    assert revised["contentHash"] != head["contentHash"]
    assert client.post(path + "/versions", headers=write(author, saved.headers["etag"]),
                       json=edit).json()["code"] == "no_change"
    retry = client.post(path + "/validations", headers=headers, json=payload).json()
    assert retry == {**attempt, "current": False}
    checked = validate(client, project, author, case_id, revised["id"]).json()
    assert checked["attempt"] == 2 and checked["findings"][0]["class"] == "contradicted"


def test_verifier_upgrade_requires_a_fresh_attempt_without_rewriting_history(client, db, make_user, monkeypatch):
    project, _, author, reader, _, requirement, rule = approved(client, db, make_user)
    case_id = generate(client, project, author, requirement, ["boundary"], {rule: "1"}).json()["cases"][0]["id"]
    path = url(project, "cases", case_id)
    version_id = client.get(path, headers=reader).json()["head"]["id"]
    with monkeypatch.context() as old:
        old.setattr(verifier, "METHOD", "rules-v1")
        first = validate(client, project, author, case_id, version_id).json()
    assert first["current"] and first["method"] == "rules-v1"
    assert not client.get(path, headers=reader).json()["latestValidation"]["current"]
    second = validate(client, project, author, case_id, version_id).json()
    assert second["current"] and second["method"] == "rules-v2"
    assert second["inputHash"] != first["inputHash"]
    assert client.get(url(project, "validations", first["id"]), headers=reader).json() == {**first, "current": False}


def test_generated_cases_validate_and_attempts_are_immutable(client, db, make_user):
    project, owner, author, reader, reviewer, requirement, rule = approved(client, db, make_user)
    body = generate(client, project, author, requirement, ["functional", "boundary"], {rule: "1"}).json()
    by_code = {item["code"]: item["id"] for item in body["cases"]}
    boundary = client.get(url(project, "cases", by_code["TC-2"]), headers=author).json()
    assert boundary["latestValidation"] is None
    head = boundary["head"]["id"]
    for headers in (owner, reader, reviewer):
        denied = validate(client, project, headers, by_code["TC-2"], head)
        assert (denied.status_code, denied.json()["code"]) == (403, "author_required")
    assert validate(client, str(uuid4()), author, by_code["TC-2"], head).status_code == 404
    stale = validate(client, project, author, by_code["TC-2"], str(uuid4()))
    assert (stale.status_code, stale.json()["code"]) == (409, "case_version_not_current")

    created = validate(client, project, author, by_code["TC-2"], head)
    assert created.status_code == 201, created.text
    result = created.json()
    assert created.headers["location"].endswith("/validations/" + result["id"])
    # The one-way payment rule supports the in-limit examples and holds the violated one for a person.
    assert (result["outcome"], result["current"], result["origin"]) == ("held", True, "deterministic")
    assert [(f["step"], f["class"], f["reasonCode"], f["blocking"]) for f in result["findings"]] == [
        (1, "supported", "rule_agrees", False), (2, "supported", "rule_agrees", False),
        (3, "held", "one_way_rule", False)]
    assert result["advice"] == {"status": "disabled", "reason": "model_route_required", "items": []}
    assert client.get(url(project, "validations", result["id"]), headers=reader).json() == result
    criterion = validate(client, project, author, by_code["TC-3"],
                         client.get(url(project, "cases", by_code["TC-3"]), headers=author).json()["head"]["id"])
    assert criterion.json()["outcome"] == "clear"
    assert criterion.json()["findings"][0]["reasonCode"] == "verbatim_criterion"

    # An edit makes the earlier attempt history, not a clearance for the new draft (FR-M04.05).
    opened = client.get(url(project, "cases", by_code["TC-2"]), headers=author)
    steps = opened.json()["head"]["steps"]
    edit = {"title": opened.json()["head"]["title"], "steps": [
        {"action": s["action"], "testData": s["testData"], "expected": s["assertion"]["expected"],
         "sourceClauseIds": [rule]} for s in steps]}
    edit["steps"][0]["expected"] = "Payment is confirmed within 9 seconds."
    edit["steps"][1]["claim"] = {"value": "3", "unit": "seconds", "expects": "consequence"}
    revised = client.post(url(project, "cases", by_code["TC-2"], "versions"),
                          headers=write(author, opened.headers["etag"]), json=edit)
    assert revised.status_code == 200, revised.text
    assert revised.json()["latestValidation"]["current"] is False
    second = validate(client, project, author, by_code["TC-2"], revised.json()["head"]["id"]).json()
    assert second["outcome"] == "blocked"
    assert [(f["class"], f["reasonCode"]) for f in second["findings"]] == [
        ("unsupported", "value_not_in_source"), ("held", "input_mismatch"), ("held", "one_way_rule")]
    assert second["findings"][1]["evidence"]["testData"] == steps[1]["testData"]
    listed = client.get(url(project, "cases", by_code["TC-2"], "validations"), headers=reader).json()["items"]
    assert [(item["id"], item["current"], item["caseRevision"]) for item in listed] == [
        (second["id"], True, 2), (result["id"], False, 1)]
    first = db.get(Validation, result["id"])
    assert first.outcome == "held"
    assert len(db.scalars(select(ValidationFinding).where(ValidationFinding.validation_id == first.id)).all()) == 3


def test_a_two_way_rule_contradicts_and_a_new_baseline_puts_old_cases_on_hold(client, db, make_user):
    project, owner, author, reader, reviewer = reviewed(client, db, make_user)
    result = submitted(client, project, author)
    rule = result.json()["head"]["frozenClauses"][1]["id"]
    assert confirm(client, project, reviewer, rule, otherwise="Show a timeout message").status_code == 201
    requirement = decide(client, project, reviewer, result).json()
    case_id = generate(client, project, author, requirement, ["boundary"], {rule: "1"}).json()["cases"][0]["id"]
    opened = client.get(url(project, "cases", case_id), headers=author)
    steps = opened.json()["head"]["steps"]
    assert [s["assertion"]["predicate"]["expects"] for s in steps] == ["consequence", "consequence", "otherwise"]
    clear = validate(client, project, author, case_id, opened.json()["head"]["id"]).json()
    assert clear["outcome"] == "clear"

    # Claiming the confirmation at 3 seconds contradicts the confirmed two-way rule.
    edit = {"title": opened.json()["head"]["title"], "steps": [
        {"action": s["action"], "testData": s["testData"], "expected": s["assertion"]["expected"],
         "sourceClauseIds": [rule]} for s in steps]}
    edit["steps"][2] |= {"expected": "Show the confirmation for 3 seconds",
                         "claim": {"value": "3", "unit": "seconds", "expects": "consequence"}}
    revised = client.post(url(project, "cases", case_id, "versions"), headers=write(author, opened.headers["etag"]),
                          json=edit)
    blocked = validate(client, project, author, case_id, revised.json()["head"]["id"]).json()
    assert blocked["outcome"] == "blocked"
    finding = blocked["findings"][2]
    assert (finding["class"], finding["clauseId"], finding["blocking"]) == ("contradicted", rule, True)
    assert finding["evidence"]["rules"][0]["otherwise"] == "Show a timeout message"

    # A newer approved revision makes cases on the old revision stale. Nothing is re-evaluated.
    tag = client.get(url(project, "requirements", requirement["id"]), headers=author).headers["etag"]
    draft = client.post(url(project, "requirements", requirement["id"], "versions"), headers=write(author, tag),
                        json={**STORY, "body": STORY["body"] + " Receipts are emailed."})
    head = draft.json()["head"]["id"]
    client.post(url(project, "requirement-versions", head, "analyses"), headers=write(author), json={})
    tag = client.get(url(project, "requirements", requirement["id"]), headers=author).headers["etag"]
    again = client.post(url(project, "requirement-versions", head, "submissions"), headers=write(author, tag), json={})
    assert again.status_code == 200, again.text
    assert confirm(client, project, reviewer, again.json()["head"]["frozenClauses"][1]["id"]).status_code == 201
    again = client.get(url(project, "requirements", requirement["id"]), headers=author)
    assert decide(client, project, reviewer, again).status_code == 200
    held = validate(client, project, author, case_id, revised.json()["head"]["id"]).json()
    assert held["outcome"] == "held"
    assert {f["reasonCode"] for f in held["findings"]} == {"stale_source"}
    assert held["findings"][0]["evidence"]["sources"] == steps[0]["assertion"]["sources"]
    assert client.get(url(project, "validations", blocked["id"]), headers=reader).json()["current"] is False


def test_archived_cases_cannot_be_validated(client, db, make_user):
    project, _, author, _, _, requirement, rule = approved(client, db, make_user)
    case_id = generate(client, project, author, requirement, ["boundary"], {rule: "1"}).json()["cases"][0]["id"]
    opened = client.get(url(project, "cases", case_id), headers=author)
    archived = client.post(url(project, "cases", case_id, "archives"), headers=write(author, opened.headers["etag"]),
                           json={})
    assert archived.status_code == 200, archived.text
    denied = validate(client, project, author, case_id, opened.json()["head"]["id"])
    assert (denied.status_code, denied.json()["code"]) == (409, "case_archived")


def test_validator_outage_blocks_submission_until_new_attempt(client, db, make_user, monkeypatch):
    project, _, author, _, _, requirement, rule = approved(client, db, make_user)
    case = generate(client, project, author, requirement, ["functional"], {rule: "1"}).json()["cases"][0]["id"]
    version = client.get(url(project, "cases", case), headers=author).json()["head"]["id"]

    def unavailable(*args):
        raise TimeoutError("private-canary")
    with monkeypatch.context() as patch:
        patch.setattr(verifier, "evaluate", unavailable)
        pending = validate(client, project, author, case, version)
    assert pending.status_code == 201 and "private-canary" not in pending.text
    record = pending.json()
    assert record["outcome"] == "blocked" and record["findings"][0]["reasonCode"] == "validation_pending"
    denied = client.post(url(project, "validations", record["id"], "submissions"), headers=write(author),
                         json={"caseVersionId": version})
    assert denied.status_code == 409
    retry = validate(client, project, author, case, version).json()
    assert retry["outcome"] == "clear" and retry["attempt"] == 2
    assert client.get(url(project, "validations", record["id"]), headers=author).json() == record
