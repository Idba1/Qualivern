"""M06 impact comparison and reconciliation with the SRS refund fixture (QR-06.02).

V1 caps refunds at 5000 BDT, V2 at 10000 BDT. Approval of 4000 stays supported, the 6000 rejection
becomes wrong, and the unrelated receipt criterion is unchanged. Synthetic data, rollback only.
"""

from sqlalchemy import func, select

from app.models import ImpactCheck, ImpactLink, ImpactReconciliation
from tests.test_cases import generate
from tests.test_m01_contract import call
from tests.test_requirements import url
from tests.test_review import confirm, decide, reviewed, submitted
from tests.test_validations import validate
from tests.test_workspaces import write

V1 = {"title": "Refund approval", "kind": "requirement", "priority": "high", "sourceRef": "Refund policy",
      "body": "The system shall approve refunds of at most 5000 BDT.", "criteria": ["The receipt shows the refund number"]}
V2 = {**V1, "body": "The system shall approve refunds of at most 10000 BDT."}
RULE = {"condition": "Refund amount", "comparator": "<=", "unit": "BDT", "consequence": "Approve the refund",
        "otherwise": "Reject the refund"}


def approve(client, project, author, reviewer, result, threshold):
    clauses = result.json()["head"]["frozenClauses"]
    rule = next(item["id"] for item in clauses if item["source"] == "body")
    assert confirm(client, project, reviewer, rule, threshold=threshold, **RULE).status_code == 201, rule
    latest = client.get(url(project, "requirements", result.json()["id"]), headers=author)
    done = decide(client, project, reviewer, latest)
    assert done.status_code == 200, done.text
    return done.json(), rule


def revise(client, project, author, body):
    requirement = client.get(url(project, "requirements"), headers=author).json()["items"][0]["id"]
    tag = client.get(url(project, "requirements", requirement), headers=author).headers["etag"]
    draft = client.post(url(project, "requirements", requirement, "versions"), headers=write(author, tag), json=body)
    assert draft.status_code == 200, draft.text
    head = draft.json()["head"]["id"]
    client.post(url(project, "requirement-versions", head, "analyses"), headers=write(author), json={})
    tag = client.get(url(project, "requirements", requirement), headers=author).headers["etag"]
    sent = client.post(url(project, "requirement-versions", head, "submissions"), headers=write(author, tag), json={})
    assert sent.status_code == 200, sent.text
    return sent


def refund_cases(client, project, author, requirement, rule):
    """TC-1: author-written 4000 approval and 6000 rejection. TC-2: the receipt criterion."""
    made = generate(client, project, author, requirement, ["functional"], {rule: "1"}).json()["cases"]
    codes = {item["code"]: item["id"] for item in made}
    opened = client.get(url(project, "cases", codes["TC-1"]), headers=author)
    edit = {"title": "Refund decision", "steps": [
        {"action": "Request a refund of 4000 BDT", "testData": [{"name": "Refund amount", "value": "4000 BDT"}],
         "expected": "Approve the refund", "sourceClauseIds": [rule],
         "claim": {"value": "4000", "unit": "BDT", "expects": "consequence"}},
        {"action": "Request a refund of 6000 BDT", "testData": [{"name": "Refund amount", "value": "6000 BDT"}],
         "expected": "Reject the refund", "sourceClauseIds": [rule],
         "claim": {"value": "6000", "unit": "BDT", "expects": "otherwise"}}]}
    revised = client.post(url(project, "cases", codes["TC-1"], "versions"),
                          headers=write(author, opened.headers["etag"]), json=edit)
    assert revised.status_code == 200, revised.text
    clear = validate(client, project, author, codes["TC-1"], revised.json()["head"]["id"]).json()
    assert clear["outcome"] == "clear", clear["findings"]
    return codes


def setup_v2(client, db, make_user):
    project, owner, author, reader, reviewer = reviewed(client, db, make_user)
    requirement, rule = approve(client, project, author, reviewer, submitted(client, project, author, V1), "5000")
    first_baseline = client.get(url(project, "trace"), headers=reader).json()["baseline"]["id"]
    codes = refund_cases(client, project, author, requirement, rule)
    # V2 rewrites the cap, so its clause has new wording and no automatic lineage.
    v2, new_rule = approve(client, project, author, reviewer, revise(client, project, author, V2), "10000")
    baseline = client.get(url(project, "trace"), headers=reader).json()["baseline"]["id"]
    assert baseline != first_baseline
    return project, author, reader, reviewer, codes, rule, new_rule, baseline, first_baseline


def impact(client, project, headers, baseline):
    return call(client, "getBaselineImpact", projectId=project, baselineId=baseline, headers=headers).json()


def test_activation_compares_each_assertion_and_holds_unmapped_clauses(client, db, make_user):
    project, author, reader, reviewer, codes, rule, new_rule, baseline, first = setup_v2(client, db, make_user)
    body = impact(client, project, reader, baseline)
    assert body["baseline"]["previousBaselineId"] == first and body["baseline"]["current"]
    by_step = {(item["caseCode"], item["step"]): item for item in body["items"]}
    assert sorted(by_step) == [("TC-1", 1), ("TC-1", 2), ("TC-2", 1)]
    # The receipt criterion keeps its wording, so it is compared at once and is unchanged.
    receipt = by_step["TC-2", 1]
    assert (receipt["state"], receipt["outcome"], receipt["prior"], receipt["current"]) == (
        "compared", "equivalent", {"class": "supported", "reason": "verbatim_criterion"},
        {"class": "supported", "reason": "verbatim_criterion"})
    # The rewritten cap has no lineage. Both refund assertions are held for an independent reviewer.
    for step in (1, 2):
        held = by_step["TC-1", step]
        assert (held["state"], held["outcome"], held["current"]) == ("needs_reconciliation", "unmapped", None)
        assert held["prior"] == {"class": "supported", "reason": "rule_agrees"}
    assert body["totals"] == {"equivalent": 1, "changed": 0, "indeterminate": 0, "removed": 0, "unmapped": 2,
                              "clarificationRequested": 0}
    assert {item["canReconcile"] for item in impact(client, project, reviewer, baseline)["items"]
            if item["outcome"] == "unmapped"} == {True}
    assert not any(item["canReconcile"] for item in body["items"])
    detail = call(client, "getImpact", projectId=project, impactId=by_step["TC-1", 2]["id"], headers=reader).json()
    assert detail["links"] == [{"oldClauseId": rule, "oldText": V1["body"], "newClauseId": None, "newText": None,
                                "relation": "unmapped", "reconciliationId": None}]
    assert detail["evidence"]["input"] == {"value": "6000", "unit": "BDT"}
    # The cases themselves are stale in the trace until they are moved and approved again.
    trace = call(client, "getTrace", projectId=project, headers=reader).json()
    assert {case["state"] for case in trace["requirements"][0]["cases"]} == {"stale"}


def test_reconciliation_recomputes_truth_and_only_a_rebase_moves_the_case(client, db, make_user):
    project, author, reader, reviewer, codes, rule, new_rule, baseline, _ = setup_v2(client, db, make_user)
    items = {(item["caseCode"], item["step"]): item for item in impact(client, project, reviewer, baseline)["items"]}
    approval, rejection, receipt = items["TC-1", 1]["id"], items["TC-1", 2]["id"], items["TC-2", 1]["id"]
    mapping = {"decision": "map", "reason": "V2 raises the same cap.", "mappings": [{"oldClauseId": rule, "newClauseId": new_rule}]}

    # Rebasing before reconciliation is refused. The receipt-only case moves at once.
    tc1 = client.get(url(project, "cases", codes["TC-1"]), headers=author)
    early = call(client, "rebaseCase", expected=409, projectId=project, caseId=codes["TC-1"],
                 headers=write(author, tc1.headers["etag"]), body={"caseVersionId": tc1.json()["head"]["id"]})
    assert early.json()["code"] == "reconciliation_required"
    tc2 = client.get(url(project, "cases", codes["TC-2"]), headers=author)
    moved = call(client, "rebaseCase", projectId=project, caseId=codes["TC-2"],
                 headers=write(author, tc2.headers["etag"]), body={"caseVersionId": tc2.json()["head"]["id"]}).json()
    assert (moved["head"]["origin"], moved["head"]["sourceRevision"], moved["head"]["revision"]) == ("rebased", 2, 2)

    # Only an independent reviewer reconciles, and only unmapped comparisons.
    for headers, code in ((author, 403), (reader, 403)):
        call(client, "reconcileImpact", expected=code, projectId=project, impactId=rejection,
             headers=write(headers), body=mapping)
    assert call(client, "reconcileImpact", expected=409, projectId=project, impactId=receipt,
                headers=write(reviewer), body=mapping).json()["code"] == "mapping_not_required"
    incomplete = {**mapping, "mappings": []}
    assert call(client, "reconcileImpact", expected=422, projectId=project, impactId=rejection,
                headers=write(reviewer), body=incomplete).json()["code"] == "mapping_incomplete"

    # The trace matrix says which stale cases wait for a reviewer.
    reasons = {c["code"]: c["reason"] for c in call(client, "getTrace", projectId=project, headers=reader)
               .json()["requirements"][0]["cases"]}
    assert reasons["TC-1"] == "reconciliation_required"

    # Asking for clarification keeps the item held.
    clarify = call(client, "reconcileImpact", expected=201, projectId=project, impactId=rejection,
                   headers=write(reviewer), body={"decision": "clarify", "reason": "Confirm the new cap applies."}).json()
    assert (clarify["state"], clarify["outcome"]) == ("clarification_requested", "unmapped")

    # Mapping recomputes the same inputs under V2: 6000 is now approved, 4000 still is.
    changed = call(client, "reconcileImpact", expected=201, projectId=project, impactId=rejection,
                   headers=write(reviewer), body=mapping).json()
    assert (changed["state"], changed["outcome"], changed["current"]) == (
        "reconciled", "changed", {"class": "contradicted", "reason": "rule_contradicts"})
    assert [item["decision"] for item in changed["reconciliations"]] == ["clarify", "map"]
    assert changed["links"][-1]["relation"] == "replaced" and changed["links"][-1]["newText"] == V2["body"]
    again = call(client, "reconcileImpact", expected=409, projectId=project, impactId=rejection,
                 headers=write(reviewer), body=mapping)
    assert again.json()["code"] == "already_reconciled"
    same = call(client, "reconcileImpact", expected=201, projectId=project, impactId=approval,
                headers=write(reviewer), body=mapping).json()
    assert (same["outcome"], same["current"]) == ("equivalent", {"class": "supported", "reason": "rule_agrees"})
    # The original comparisons never change. History is appended.
    check = db.get(ImpactCheck, rejection)
    assert (check.disposition, check.current_class) == ("unmapped", None)
    assert db.scalar(select(func.count()).select_from(ImpactReconciliation).where(ImpactReconciliation.project_id == project)) == 3
    assert db.scalar(select(func.count()).select_from(ImpactLink).join(ImpactCheck).where(
        ImpactCheck.project_id == project, ImpactLink.relation == "replaced")) == 2

    # Rebasing creates a new revision with no eligibility. Fresh validation finds the stale rejection.
    tc1 = client.get(url(project, "cases", codes["TC-1"]), headers=author)
    rebased = call(client, "rebaseCase", projectId=project, caseId=codes["TC-1"],
                   headers=write(author, tc1.headers["etag"]), body={"caseVersionId": tc1.json()["head"]["id"]})
    head = rebased.json()["head"]
    assert (head["origin"], head["sourceRevision"]) == ("rebased", 2)
    assert {source["clauseId"] for step in head["steps"] for source in step["assertion"]["sources"]} == {new_rule}
    result = validate(client, project, author, codes["TC-1"], head["id"]).json()
    assert result["outcome"] == "blocked"
    assert [(f["step"], f["class"]) for f in result["findings"]] == [(1, "supported"), (2, "contradicted")]
    trace = call(client, "getTrace", projectId=project, headers=author).json()
    states = {case["code"]: (case["state"], case["reason"]) for case in trace["requirements"][0]["cases"]}
    assert states == {"TC-1": ("blocked", "validation_blocked"), "TC-2": ("pending", "not_validated")}
    assert call(client, "rebaseCase", expected=409, projectId=project, caseId=codes["TC-1"],
                headers=write(author, rebased.headers["etag"]),
                body={"caseVersionId": head["id"]}).json()["code"] == "source_current"


def test_removed_clause_and_superseded_baseline(client, db, make_user):
    project, author, reader, reviewer, codes, rule, new_rule, baseline, _ = setup_v2(client, db, make_user)
    items = {(item["caseCode"], item["step"]): item["id"] for item in impact(client, project, reviewer, baseline)["items"]}
    removed = call(client, "reconcileImpact", expected=201, projectId=project, impactId=items["TC-1", 1],
                   headers=write(reviewer), body={"decision": "map", "reason": "The cap was withdrawn.",
                                                  "mappings": [{"oldClauseId": rule, "newClauseId": None}]}).json()
    assert (removed["outcome"], removed["current"], removed["links"][-1]["relation"]) == ("removed", None, "removed")
    # A reviewer mapping step 2 to the new cap gives conflicting targets for the same old clause.
    call(client, "reconcileImpact", expected=201, projectId=project, impactId=items["TC-1", 2],
         headers=write(reviewer), body={"decision": "map", "reason": "Same cap.",
                                        "mappings": [{"oldClauseId": rule, "newClauseId": new_rule}]})
    tc1 = client.get(url(project, "cases", codes["TC-1"]), headers=author)
    conflict = call(client, "rebaseCase", expected=409, projectId=project, caseId=codes["TC-1"],
                    headers=write(author, tc1.headers["etag"]), body={"caseVersionId": tc1.json()["head"]["id"]})
    assert conflict.json()["code"] == "reconciliation_required"

    # A third approval supersedes the second baseline. Its open items can no longer be reconciled.
    v3, _ = approve(client, project, author, reviewer,
                    revise(client, project, author, {**V2, "sourceRef": "Refund policy v3"}), "10000")
    later = call(client, "getTrace", projectId=project, headers=reader).json()["baseline"]["id"]
    assert later != baseline and impact(client, project, reader, baseline)["baseline"]["current"] is False
    stale = call(client, "reconcileImpact", expected=409, projectId=project, impactId=items["TC-2", 1],
                 headers=write(reviewer), body={"decision": "clarify", "reason": "Late."})
    assert stale.json()["code"] == "baseline_superseded"
    # TC-2 is still on V1, so the third baseline compares it again, separately.
    assert {item["caseCode"] for item in impact(client, project, reader, later)["items"]} == {"TC-1", "TC-2"}
    call(client, "getImpact", expected=404, projectId=project, impactId=project, headers=reader)


def test_mapping_a_changed_criterion_rule_recomputes_an_equivalent_outcome(client, db, make_user):
    """Browser regression: the confirmed rule sits on an acceptance criterion whose limit changes."""
    project, _, author, reader, reviewer = reviewed(client, db, make_user)
    timing = {**V1, "criteria": ["Confirmation appears within 3 seconds, otherwise show a timeout"]}
    result = submitted(client, project, author, timing)
    clauses = result.json()["head"]["frozenClauses"]
    criterion = next(item["id"] for item in clauses if item["source"].startswith("criterion"))
    body = next(item["id"] for item in clauses if item["source"] == "body")
    timer = {"condition": "Payment submitted", "comparator": "<=", "unit": "seconds",
             "consequence": "Show the confirmation", "otherwise": "Show a timeout"}
    assert confirm(client, project, reviewer, criterion, threshold="3", **timer).status_code == 201
    assert confirm(client, project, reviewer, body, decision="informal", condition=None, comparator=None,
                   threshold=None, unit=None, consequence=None).status_code == 201
    latest = client.get(url(project, "requirements", result.json()["id"]), headers=author)
    requirement = decide(client, project, reviewer, latest).json()
    made = generate(client, project, author, requirement, ["functional"], {criterion: "1"}).json()["cases"]
    valid = next(item for item in made if item["origin"] == "rule_example")

    sent = revise(client, project, author, {**timing, "criteria": ["Confirmation appears within 5 seconds, otherwise show a timeout"]})
    new_criterion = next(item["id"] for item in sent.json()["head"]["frozenClauses"] if item["source"].startswith("criterion"))
    new_body = next(item["id"] for item in sent.json()["head"]["frozenClauses"] if item["source"] == "body")
    assert confirm(client, project, reviewer, new_criterion, threshold="5", **timer).status_code == 201
    assert confirm(client, project, reviewer, new_body, decision="informal", condition=None, comparator=None,
                   threshold=None, unit=None, consequence=None).status_code == 201
    latest = client.get(url(project, "requirements", requirement["id"]), headers=author)
    assert decide(client, project, reviewer, latest).status_code == 200
    baseline = client.get(url(project, "trace"), headers=reader).json()["baseline"]["id"]
    items = call(client, "getBaselineImpact", projectId=project, baselineId=baseline, headers=reader).json()["items"]
    check = next(item for item in items if item["caseId"] == valid["id"])
    assert check["outcome"] == "unmapped"
    mapped = call(client, "reconcileImpact", expected=201, projectId=project, impactId=check["id"],
                  headers=write(reviewer), body={"decision": "map", "reason": "Raised limit.",
                                                 "mappings": [{"oldClauseId": criterion, "newClauseId": new_criterion}]})
    # Generated text quotes the old limit ("at most 3 seconds"), which the new source does not contain.
    current = mapped.json()["current"]
    assert (mapped.json()["outcome"], current["class"], current["reason"]) == ("changed", "unsupported", "value_not_in_source")
    opened = client.get(url(project, "cases", valid["id"]), headers=author)
    rebased = call(client, "rebaseCase", projectId=project, caseId=valid["id"], headers=write(author, opened.headers["etag"]),
                   body={"caseVersionId": opened.json()["head"]["id"]})
    assert rebased.json()["head"]["origin"] == "rebased"
