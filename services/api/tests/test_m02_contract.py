"""Exercise the M02 HTTP contract on both channels against real PostgreSQL."""

from fastapi.testclient import TestClient

from app.core import POLICY
from app.models import MembershipRole
from tests.test_m01_contract import (
    ALL_OPERATIONS, LOGIN, ORIGIN, browser_headers, call, native_headers, write,
)
from tests.test_workspaces import join


M02 = {name for name, (_, path, _) in ALL_OPERATIONS.items() if path.startswith("/projects/{projectId}/requirement")}
M05 = {name for name, (_, path, _) in ALL_OPERATIONS.items()
       if path.startswith("/projects/{projectId}/reviews") or path.endswith("/{validationId}/submissions")}
M04 = {name for name, (_, path, _) in ALL_OPERATIONS.items()
       if path.startswith("/projects/{projectId}/validations") or path.endswith("/validations")} - M05
M03 = {name for name, (_, path, _) in ALL_OPERATIONS.items()
       if path.startswith(("/projects/{projectId}/generations", "/projects/{projectId}/cases"))} - M04 - {"rebaseCase"}
STORY = {"title": "Reset a password", "kind": "requirement", "priority": "medium",
         "body": "The user shall receive a reset link within 5 minutes. The link should be easy to use.",
         "criteria": ["The link expires after use"]}


def test_m02_operations_validate_against_contract_on_both_channels(client, db, user, make_user):
    assert M02 == {"listRequirements", "createRequirement", "getRequirement", "reviseRequirement",
                   "getRequirementVersion", "analyzeRequirement", "clarifyRequirement", "submitRequirement",
                   "decideRuleMapping", "decideRequirement"}
    assert M03 == {"createGeneration", "getGeneration", "listCases", "getCase", "reviseCase", "archiveCase"}
    assert M04 == {"createValidation", "listValidations", "getValidation"}
    assert M05 == {"submitCaseReview", "listCaseReviews", "getCaseReview", "assessCaseFinding", "decideCaseReview"}
    session = call(client, "signInWeb", expected=201, body=LOGIN, headers=browser_headers(client))
    policy, = session.json()["governancePolicyIds"]
    web = browser_headers(client)
    project = call(client, "createProject", expected=201, headers=write(web),
                   body={"name": "Contract", "governancePolicyId": policy}).json()["id"]
    ids = {"projectId": project}
    # The creator holds no author role, so requirement writes are denied until one is assigned.
    call(client, "createRequirement", expected=403, headers=write(web), body=STORY, **ids)
    author = make_user("Avery")
    db.add(MembershipRole(project_id=project, membership_id=join(db, project, author), role="author",
                          policy_version=POLICY))
    db.commit()

    with TestClient(client.app, base_url=ORIGIN) as mobile:
        native = native_headers(mobile, {"email": "avery@example.com", "password": LOGIN["password"]})
        created = call(mobile, "createRequirement", expected=201, headers=write(native), body=STORY, **ids)
        item = {**ids, "requirementId": created.json()["id"]}
        assert call(client, "listRequirements", **ids).json()["items"][0]["code"] == "REQ-1"
        opened = call(client, "getRequirement", **item)
        assert opened.headers["ETag"] == created.headers["ETag"]
        version = {**ids, "versionId": created.json()["head"]["id"]}
        call(mobile, "submitRequirement", expected=409, headers=write(native, created), body={}, **version)
        analyzed = call(mobile, "analyzeRequirement", expected=201, headers=write(native), body={}, **version)
        question, modal = analyzed.json()["analysis"]["questions"]
        assert (modal["kind"], modal["required"]) == ("weak_modal", False)
        assert (question["term"], question["required"]) == ("easy", True)
        clarified = call(mobile, "clarifyRequirement", expected=201, headers=write(native, analyzed),
                         body={"action": "answer", "response": "Two taps or fewer.", "sourceRef": None},
                         projectId=project, questionId=question["id"])
        revised = call(mobile, "reviseRequirement", headers=write(native, clarified),
                       body={**STORY, "priority": "high"}, **item)
        call(mobile, "reviseRequirement", expected=412, headers=write(native, clarified), body=STORY, **item)
        head = {**ids, "versionId": revised.json()["head"]["id"]}
        call(mobile, "analyzeRequirement", expected=201, headers=write(native), body={}, **head)
        submitted = call(mobile, "submitRequirement", headers=write(native, revised), body={}, **head)
        body = submitted.json()
        assert body["reviewState"] == "awaiting_review" and body["approvedRevision"] is None
        assert [c["mode"] for c in body["head"]["frozenClauses"]] == ["formal_candidate", "informal", "informal"]
        # The creator is not the author, but holds no reviewer role. A separate reviewer decides.
        call(client, "decideRequirement", expected=403, headers=write(web, submitted), body={
            "outcome": "approve", "reason": "Not eligible"}, **head)
        reviewer = make_user("Jamie")
        db.add(MembershipRole(project_id=project, membership_id=join(db, project, reviewer),
                              role="independent_reviewer", policy_version=POLICY))
        db.commit()
        rev = native_headers(mobile, {"email": "jamie@example.com", "password": LOGIN["password"]})
        formal = body["head"]["frozenClauses"][0]["id"]
        call(mobile, "decideRuleMapping", expected=201, headers=write(rev), body={
            "decision": "confirmed", "condition": "After a reset request", "comparator": "<=",
            "threshold": "5", "unit": "minutes", "consequence": "Send the reset link"},
            projectId=project, clauseId=formal)
        approved = call(mobile, "decideRequirement", headers=write(rev, submitted), body={
            "outcome": "approve", "reason": "Limit confirmed with the workshop notes."}, **head)
        assert (approved.json()["approvedRevision"], approved.json()["viewer"]["independent"]) == (3, True)

        # M03 on the native channel, validated against the same contract.
        generated = call(mobile, "createGeneration", expected=201, headers=write(native), body={
            "requirementId": item["requirementId"], "versionId": head["versionId"],
            "categories": ["boundary", "functional", "edge"], "steps": {formal: "1"}}, **ids)
        gen = generated.json()
        assert gen["coverage"] == {"boundary": 1, "functional": 2, "edge": 0}
        call(client, "getGeneration", generationId=gen["id"], **ids)
        listed = call(client, "listCases", **ids).json()["items"]
        case = {**ids, "caseId": listed[0]["id"]}
        opened = call(client, "getCase", **case)
        steps = [{"action": s["action"], "testData": s["testData"], "expected": s["assertion"]["expected"],
                  "sourceClauseIds": [x["clauseId"] for x in s["assertion"]["sources"]]}
                 for s in opened.json()["head"]["steps"]]
        steps[0]["claim"] = {"value": "4", "unit": "minutes", "expects": "consequence"}
        revised_case = call(mobile, "reviseCase", headers=write(native, opened), body={
            "title": "Edited case", "priority": "low", "preconditions": None, "steps": steps}, **case)
        # M04 on the native channel.
        validated = call(mobile, "createValidation", expected=201, headers=write(native), body={
            "caseVersionId": revised_case.json()["head"]["id"]}, **case).json()
        assert validated["findings"] and validated["advice"]["status"] == "disabled"
        call(client, "listValidations", **case)
        call(client, "getValidation", validationId=validated["id"], **ids)
        call(mobile, "createValidation", expected=403, headers=write(rev), body={
            "caseVersionId": revised_case.json()["head"]["id"]}, **case)
        assert call(client, "getCase", **case).json()["latestValidation"]["current"] is True
        call(mobile, "archiveCase", headers=write(native, revised_case), body={}, **case)
        call(mobile, "createGeneration", expected=403, headers=write(rev), body={
            "requirementId": item["requirementId"], "versionId": head["versionId"], "categories": ["boundary"]}, **ids)
        old = call(client, "getRequirementVersion", revision=1, **item).json()
        assert old["state"] == "draft" and old["body"] == STORY["body"]
        call(client, "getRequirementVersion", expected=404, revision=7, **item)
