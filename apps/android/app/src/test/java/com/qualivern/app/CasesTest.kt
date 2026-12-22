package com.qualivern.app

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import java.time.Instant
import java.util.concurrent.TimeUnit

/** M03–M05 case generation, validation and review against loopback fixtures. */
@OptIn(ExperimentalCoroutinesApi::class)
class CasesTest {
    private lateinit var server: MockWebServer
    private lateinit var model: WorkspaceModel
    private val cache = object : AppearanceCache {
        override suspend fun read(userId: String): Appearance? = null
        override suspend fun store(userId: String, confirmed: Appearance) = Unit
    }

    private val login = """{"accessToken":"token","tokenType":"Bearer","session":{"userId":"user",
        "displayName":"Morgan","expiresAt":"${Instant.now().plusSeconds(3600)}",
        "canCreateProject":false,"governancePolicyIds":[]}}"""
    private val appearance = """{"mode":"system","accent":"indigo","background":"default","deviceColor":false}"""
    private val empty = """{"items":[],"nextCursor":null}"""
    private val project = """{"id":"one","name":"First","description":null,"governancePolicyId":"policy",
        "roles":["member","author"]}"""
    private val dashboard = """{"projectId":"one","evaluationState":"unevaluated","requirementCount":1,
        "caseCount":0,"qrs":null,"overrideAllowed":false}"""
    private val clauses = """[{"id":"c1","lineageId":"l1","ordinal":1,"source":"body","start":0,"end":36,
        "textHash":"h","mode":"formal_candidate","proposal":null,"ruleDecision":{"id":"d1","decision":"confirmed",
        "condition":"Page requested","comparator":"<=","threshold":"2","unit":"seconds","consequence":"Page usable",
        "reason":null,"reviewerName":"Jamie","decidedAt":"2026-12-20T10:06:00Z"}}]"""
    private fun revision(number: Int, state: String, frozen: String) = """{"id":"v$number","revision":$number,
        "previousId":${if (number > 1) "\"v${number - 1}\"" else "null"},"title":"Fast page","kind":"requirement",
        "priority":"medium","state":"$state","contentHash":"abc","createdAt":"2026-12-20T10:00:00Z",
        "submittedAt":${if (state != "draft") "\"2026-12-20T10:05:00Z\"" else "null"},
        "body":"The page must load within 2 seconds.","sourceRef":null,"criteria":[],"frozenClauses":$frozen,
        "decision":null"""
    private fun requirement(head: Int, state: String) = """{"id":"r1","code":"REQ-1","projectId":"one",
        "reviewState":"${if (state == "approved") "approved" else "draft"}","approvedRevision":1,"generationEligible":true,
        "viewer":{"author":true,"reviewer":false,"independent":false},
        "head":${revision(head, state, if (head == 1) clauses else "[]")}},"analysis":null,"revisions":[]}"""
    private val generation = """{"id":"g1","projectId":"one","requirementId":"r1","requirementCode":"REQ-1",
        "versionId":"v1","revision":1,"baselineId":"b1","route":"rules_only","method":"rules-v1",
        "categories":["boundary","edge"],"steps":{"c1":"1"},"createdAt":"2026-12-20T11:00:00Z",
        "cases":[{"id":"k1","code":"TC-1","requirementCode":"REQ-1","revision":1,"category":"boundary",
        "origin":"rule_example","title":"REQ-1 boundary","priority":null,"archived":false,"updatedAt":"2026-12-20T11:00:00Z"}],
        "coverage":{"boundary":1,"edge":0},"skipped":[{"category":"edge","clauseId":null,"reason":"model_route_required"}]}"""
    private fun case(revision: Int = 1, title: String = "REQ-1 boundary", archived: Boolean = false,
                     latest: String = "null") = """{"id":"k1","latestValidation":$latest,
        "code":"TC-1","projectId":"one","requirementId":"r1","requirementCode":"REQ-1",
        "archivedAt":${if (archived) "\"2026-12-20T12:00:00Z\"" else "null"},"reviewState":"draft",
        "generation":{"id":"g1","route":"rules_only","method":"rules-v1","createdAt":"2026-12-20T11:00:00Z"},
        "head":{"id":"cv$revision","revision":$revision,"previousId":null,"origin":"${if (revision > 1) "edited" else "rule_example"}",
        "category":"boundary","title":"$title","priority":null,"contentHash":"x","sourceRevision":1,"sourceVersionId":"v1",
        "createdAt":"2026-12-20T11:00:00Z","preconditions":null,"steps":[{"ordinal":1,"action":"Enter Page requested",
        "testData":[{"name":"Page requested","value":"2 seconds"}],"assertion":{"expected":"Page usable",
        "input":{"value":"2"},"predicate":{"holds":true},"sources":[{"clauseId":"c1","kind":"rule","start":0,"end":36,
        "text":"The page must load within 2 seconds."}]}}]},"revisions":[]}"""

    private fun attempt(n: Int, current: Boolean, details: Boolean = false): String {
        val summary = """{"id":"a$n","caseId":"k1","caseVersionId":"cv$n","attempt":$n,"caseRevision":$n,
            "sourceVersionId":"v1","baselineId":"b1","method":"rules-v2","origin":"deterministic",
            "outcome":"blocked","inputHash":"abc","current":$current,"requestedByName":"Morgan",
            "createdAt":"2026-12-21T01:00:00Z"}"""
        if (!details) return summary
        return summary.dropLast(1) + ""","caseCode":"TC-1",
            "advice":{"status":"disabled","reason":"model_route_required","items":[]},
            "findings":[{"ordinal":1,"step":1,"assertionId":"x","clauseId":"c1","origin":"deterministic",
            "class":"contradicted","reasonCode":"rule_contradicts","blocking":true,
            "evidence":{"expected":"Show timeout","claim":{"value":"2","unit":"seconds","expects":"otherwise"},
            "sources":[{"clauseId":"c1","kind":"rule","start":0,"end":36,"text":"The page must load within 2 seconds."}],
            "rules":[{"id":"r","clauseId":"c1","condition":"Page requested","comparator":"<=","threshold":"2",
            "unit":"seconds","consequence":"Page usable","otherwise":"Show timeout","holds":true,"verdict":"contradicted"}]}}]}"""
    }

    @Before fun setUp() {
        Dispatchers.setMain(Dispatchers.Unconfined)
        server = MockWebServer().apply { start() }
        model = WorkspaceModel(WorkspaceRepository(workspaceApi(server.url("/api/v1/").toString())), cache)
    }

    @After fun tearDown() {
        server.shutdown()
        Dispatchers.resetMain()
    }

    private fun reply(body: String, status: Int = 200, tag: String? = null) {
        val response = MockResponse().setResponseCode(status).setBody(body).setHeader("Content-Type", "application/json")
        if (tag != null) response.setHeader("ETag", "\"$tag\"")
        server.enqueue(response)
    }
    private suspend fun idle(): WorkspaceState = withTimeout(5000L) { model.state.first { !it.busy } }
    private fun request() = checkNotNull(server.takeRequest(3L, TimeUnit.SECONDS))
    private fun drain(count: Int) = repeat(count) { request() }

    private val reviewer = project.replace("author", "independent_reviewer")
    private suspend fun signIn(workspace: String = project) {
        reply(login, 201); reply(appearance, tag = "pref"); reply(empty)
        model.login("test@example.com", "synthetic")
        idle()
        reply(workspace); reply(dashboard)
        model.open("one")
        idle()
        drain(5)
    }

    @Test fun generationSendsTheApprovedRevisionWithTrimmedSteps() = runBlocking {
        signIn()
        reply(project); reply(requirement(1, "approved"), tag = "t1")
        model.openRequirement("r1")
        idle()
        drain(2)
        reply(generation, 201)
        model.generate(listOf("edge", "boundary"), mapOf("c1" to " 1 ", "c9" to " "))
        val result = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/generations", sent.path)
        val body = Json.parseToJsonElement(sent.body.readUtf8()).jsonObject
        assertEquals("v1", body["versionId"]!!.jsonPrimitive.content)
        assertEquals(listOf("boundary", "edge"), body["categories"]!!.jsonArray.map { it.jsonPrimitive.content })
        assertEquals("""{"c1":"1"}""", body["steps"].toString())
        assertNotNull(sent.getHeader("Idempotency-Key"))
        val created = result.generation!!
        assertEquals("k1", created.cases.single().id)
        assertEquals("model_route_required", created.skipped.single().reason)
    }

    @Test fun laterDraftNeverBecomesTheGenerationSource() = runBlocking {
        signIn()
        reply(project); reply(requirement(2, "draft"), tag = "t2")
        reply("${revision(1, "approved", clauses)},\"analysis\":null}")
        model.openRequirement("r1")
        val opened = idle()
        drain(2)
        assertEquals("/api/v1/projects/one/requirements/r1/versions/1", request().path)
        assertEquals(1, opened.approvedSource!!.revision)
        reply(generation, 201)
        model.generate(listOf("boundary"), mapOf("c1" to "1"))
        idle()
        val body = Json.parseToJsonElement(request().body.readUtf8()).jsonObject
        assertEquals("v1", body["versionId"]!!.jsonPrimitive.content)
    }

    @Test fun editingSavesASuccessorAndArchivingUsesTheNewTag() = runBlocking {
        signIn()
        reply(project); reply(case(), tag = "c1")
        model.openCase("k1")
        idle()
        drain(2)
        reply(project); reply(case(), tag = "c1")
        model.editCase()
        val editing = idle()
        drain(2)
        assertFalse(editing.dirty)
        val draft = editing.caseDraft!!
        val step = draft.steps.single()
        val (value, unit) = checkNotNull(step.measuredValue())
        assertNull(step.copy(testData = listOf(DataItem("Time", "soon"))).measuredValue())
        model.editCaseDraft(draft.copy(title = "  Slow page ", steps = listOf(
            step.copy(expected = "Show timeout", claim = Claim(value, unit, "otherwise")))))
        assertTrue(idle().dirty)
        reply(case(2, "Slow page"), tag = "c2")
        model.save()
        val saved = idle()
        val revise = request()
        assertEquals("/api/v1/projects/one/cases/k1/versions", revise.path)
        assertEquals("\"c1\"", revise.getHeader("If-Match"))
        val body = Json.parseToJsonElement(revise.body.readUtf8()).jsonObject
        assertEquals("Slow page", body["title"]!!.jsonPrimitive.content)
        val claim = body["steps"]!!.jsonArray[0].jsonObject["claim"]!!.jsonObject
        assertEquals("otherwise", claim["expects"]!!.jsonPrimitive.content)
        assertEquals("2", claim["value"]!!.jsonPrimitive.content)
        assertEquals("seconds", claim["unit"]!!.jsonPrimitive.content)
        assertEquals("c1", body["steps"]!!.jsonArray[0].jsonObject["sourceClauseIds"]!!.jsonArray[0].jsonPrimitive.content)
        assertEquals(Screen.Case, saved.screen)

        reply(case(2, "Slow page", archived = true), tag = "c3")
        model.archiveCase()
        val archived = idle()
        val archive = request()
        assertEquals("/api/v1/projects/one/cases/k1/archives", archive.path)
        assertEquals("\"c2\"", archive.getHeader("If-Match"))
        assertNotNull(archived.testCase!!.value.archivedAt)
        // An archived case cannot be edited or archived again from the client.
        model.editCase()
        model.archiveCase()
        model.validateCase()
        assertNull(server.takeRequest(300L, TimeUnit.MILLISECONDS))
    }

    @Test fun validationRetriesTheSameRevisionAndDecodesTheEvidence() = runBlocking {
        signIn()
        reply(project); reply(case(), tag = "c1")
        model.openCase("k1")
        assertTrue(idle().canValidate)
        drain(2)
        reply("{}", 503)
        model.validateCase()
        assertTrue(idle().uncertain)
        val failed = request()
        assertEquals("/api/v1/projects/one/cases/k1/validations", failed.path)
        assertEquals("""{"caseVersionId":"cv1"}""", failed.body.readUtf8())
        assertNotNull(failed.getHeader("Idempotency-Key"))
        reply(attempt(1, true, true), 201)
        model.save()
        val checked = idle()
        val retry = request()
        assertEquals(failed.getHeader("Idempotency-Key"), retry.getHeader("Idempotency-Key"))
        assertEquals("""{"caseVersionId":"cv1"}""", retry.body.readUtf8())
        assertFalse(checked.uncertain)
        assertFalse(checked.canValidate)
        val result = checked.validation!!
        assertEquals("disabled", result.advice!!.status)
        val finding = result.findings!!.single()
        assertEquals("contradicted", finding.classification)
        assertEquals("Show timeout", finding.evidence.rules.single().otherwise)
        assertEquals(36, finding.evidence.sources.single().end)
        assertFalse(checked.canSubmitReview)
        model.submitReview()
        model.validateCase()
        assertNull(server.takeRequest(300L, TimeUnit.MILLISECONDS))
    }

    @Test fun reviewerCanOpenPriorEvidenceButCannotRequestValidation() = runBlocking {
        signIn()
        reply(project.replace("author", "independent_reviewer"))
        reply(case(2, latest = attempt(2, true)), tag = "c2")
        reply(attempt(2, true, true))
        model.openCase("k1")
        assertEquals(2, idle().validation!!.attempt)
        drain(2)
        assertEquals("/api/v1/projects/one/validations/a2", request().path)
        reply("""{"items":[${attempt(2, true)},${attempt(1, false)}]}""")
        model.toggleAttempts()
        assertEquals(2, idle().attempts!!.size)
        assertEquals("/api/v1/projects/one/cases/k1/validations", request().path)
        reply(attempt(1, false, true))
        model.selectValidation("a1")
        val history = idle()
        assertEquals("/api/v1/projects/one/validations/a1", request().path)
        assertFalse(history.validation!!.current)
        assertEquals("a2", history.testCase!!.value.latestValidation!!.id)
        model.validateCase()
        assertNull(server.takeRequest(300L, TimeUnit.MILLISECONDS))
    }

    @Test fun staleValidationAllowsCheckingTheNewHeadAndHandlesAConcurrentEdit() = runBlocking {
        signIn()
        reply(project); reply(case(2, latest = attempt(1, false)), tag = "c2")
        reply(attempt(1, false, true))
        model.openCase("k1")
        assertTrue(idle().canValidate)
        drain(3)
        reply("""{"code":"case_version_not_current"}""", 409)
        model.validateCase()
        val conflict = idle()
        assertEquals("""{"caseVersionId":"cv2"}""", request().body.readUtf8())
        assertTrue(conflict.error!!.contains("Refresh"))
        assertFalse(conflict.validation!!.current)
        assertFalse(conflict.uncertain)
    }

    private fun checked(outcome: String) = attempt(1, true, true).replace("blocked", outcome)
        .replace("contradicted", if (outcome == "clear") "supported" else "held")
        .replace("rule_contradicts", if (outcome == "clear") "rule_agrees" else "one_way_rule")
        .replace(""""blocking":true""", """"blocking":false""")

    private fun review(outcome: String, state: String = "awaiting_review"): String {
        val decision = if (state == "awaiting_review") "null" else """{"outcome":"$state","reason":"Checked",
            "reviewerName":"Jamie","decidedAt":"2026-12-21T01:12:00Z"}"""
        return """{"id":"rv","caseId":"k1","caseCode":"TC-1","title":"Fast page","caseRevision":1,
            "caseVersionId":"cv1","validationId":"a1","contentHash":"x","baselineId":"b1","validationOutcome":"$outcome",
            "snapshotHash":"hash","current":true,"submittedByName":"Morgan","submittedAt":"2026-12-21T01:10:00Z",
            "state":"$state","decision":$decision}"""
    }

    private fun detail(outcome: String, state: String = "awaiting_review", notes: String = "[]",
                       writable: Boolean = state == "awaiting_review") = """{"review":${review(outcome, state)},
        "proposed":${Json.parseToJsonElement(case()).jsonObject["head"]},"previous":null,"generationMethod":"rules-v1",
        "validation":${checked(outcome)},"evidenceComplete":true,"canReview":$writable,
        "canApprove":${writable && outcome == "clear"},"assessments":$notes}"""

    @Test fun authorSubmitsExactAttemptAndSeesReadOnlyHistory() = runBlocking {
        signIn()
        reply(project); reply(case(latest = checked("held")), tag = "c1"); reply(checked("held"))
        model.openCase("k1")
        assertTrue(idle().canSubmitReview)
        drain(3)
        reply(detail("held", writable = false), 201, "rev1")
        model.submitReview()
        val saved = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/validations/a1/submissions", sent.path)
        assertEquals("""{"caseVersionId":"cv1"}""", sent.body.readUtf8())
        assertNotNull(sent.getHeader("Idempotency-Key"))
        assertEquals(Screen.Review, saved.screen)
        assertFalse(saved.canReview)
        model.decideCase(CaseDecisionInput("returned", "Needs detail"))
        model.reviews()
        assertNull(server.takeRequest(200L, TimeUnit.MILLISECONDS))
        reply(project); reply(case().dropLast(1) + ""","reviews":[${review("held")}]}""", tag = "c1")
        model.back()
        assertEquals("rv", idle().testCase!!.value.reviews.single().id)
    }

    @Test fun filteredQueueKeepsHumanAssessmentSeparateAndCannotApproveAHold() = runBlocking {
        signIn(reviewer)
        reply(reviewer); reply("""{"items":[${review("held")}],"total":3,"nextCursor":"cursor"}""")
        model.reviews("held")
        assertEquals(3, idle().queue!!.total)
        drain(1)
        assertEquals("/api/v1/projects/one/reviews?outcome=held", request().path)
        reply(reviewer); reply(detail("held"), tag = "rev1")
        model.openReview("rv")
        assertTrue(idle().canReview)
        drain(2)
        model.decideCase(CaseDecisionInput("approved", "OK", "OK"))
        model.assess(AssessmentInput(1, "Interpret", " ", "Explain"))
        assertNull(server.takeRequest(200L, TimeUnit.MILLISECONDS))
        val notes = """[{"findingOrdinal":1,"interpretation":"Interpret","evidence":"Rule","reason":"Explain",
            "createdAt":"2026-12-21T01:12:00Z","reviewerName":"Jamie"}]"""
        reply(detail("held", notes = notes), tag = "rev2")
        model.assess(AssessmentInput(1, "Interpret", "Rule", "Explain"))
        val assessed = idle().review!!.value
        val sent = request()
        assertEquals("/api/v1/projects/one/reviews/rv/assessments", sent.path)
        assertEquals("\"rev1\"", sent.getHeader("If-Match"))
        assertEquals("Jamie", assessed.assessments.single().reviewerName)
        assertTrue(assessed.remaining.isEmpty())
        assertFalse(assessed.eligible)
        reply(detail("held", "returned", notes), tag = "rev3")
        model.decideCase(CaseDecisionInput("returned", "Checked"))
        assertEquals("returned", idle().review!!.value.review.state)
        assertEquals("\"rev2\"", request().getHeader("If-Match"))
    }

    @Test fun approvalNeedsMatchingConfirmationAndRetainsItsTagOnRetry() = runBlocking {
        signIn(reviewer)
        reply(reviewer); reply(detail("clear"), tag = "rev1")
        model.openReview("rv")
        assertTrue(idle().canReview)
        drain(2)
        model.decideCase(CaseDecisionInput("approved", "Checked"))
        model.decideCase(CaseDecisionInput("approved", "Checked", "Old"))
        model.decideCase(CaseDecisionInput("rejected", " "))
        assertNull(server.takeRequest(200L, TimeUnit.MILLISECONDS))
        reply("{}", 503)
        model.decideCase(CaseDecisionInput("approved", "Checked", "Checked"))
        assertTrue(idle().uncertain)
        val sent = request()
        assertEquals("/api/v1/projects/one/reviews/rv/decisions", sent.path)
        assertEquals("\"rev1\"", sent.getHeader("If-Match"))
        assertNotNull(sent.getHeader("Idempotency-Key"))
        reply(detail("clear", "approved"), tag = "rev2")
        model.save()
        val saved = idle()
        assertFalse(saved.canReview)
        val retry = request()
        assertEquals(sent.getHeader("Idempotency-Key"), retry.getHeader("Idempotency-Key"))
        assertEquals(sent.getHeader("If-Match"), retry.getHeader("If-Match"))
        assertEquals(sent.body.readUtf8(), retry.body.readUtf8())
        reply(reviewer); reply(empty)
        model.cases()
        idle()
        drain(2)
        reply(reviewer); reply(empty)
        model.filterCases(CaseFilter(approvedOnly = true))
        idle()
        drain(1)
        assertTrue(request().path!!.contains("approvedOnly=true"))
    }

    @Test fun concurrentDecisionReloadsClosedSnapshot() = runBlocking {
        signIn(reviewer)
        reply(reviewer); reply(detail("clear"), tag = "rev1")
        model.openReview("rv")
        assertTrue(idle().canReview)
        reply("{}", 412); reply(reviewer); reply(detail("clear", "rejected"), tag = "rev2")
        model.decideCase(CaseDecisionInput("approved", "Checked", "Checked"))
        val saved = idle()
        assertFalse(saved.canReview)
        assertEquals("rejected", saved.review!!.value.review.decision!!.outcome)
        assertFalse(saved.uncertain)
    }

    private fun trace(baseline: String, current: Boolean, approved: Int) = """{"baseline":{"id":"$baseline",
        "sequence":${if (current) 2 else 1},"current":$current,"createdAt":"2026-12-21T10:00:00Z"},
        "baselines":[{"id":"b2","sequence":2,"current":true,"createdAt":"2026-12-21T10:00:00Z"},
        {"id":"b1","sequence":1,"current":false,"createdAt":"2026-12-20T10:00:00Z"}],
        "totals":{"requirements":1,"clauses":2,"uncovered":1,"cases":1,"unresolved":0,"approved":$approved,
        "blocked":0,"stale":${1 - approved},"pending":0},
        "requirements":[{"requirementId":"r1","code":"REQ-1","title":"Fast page","versionId":"v1","revision":1,
        "clauses":[{"id":"c1","ordinal":1,"source":"body","text":"The page must load within 2 seconds.",
        "rule":"confirmed","covered":${approved == 1},"cases":[{"caseId":"k1","caseCode":"TC-1",
        "state":"${if (approved == 1) "approved" else "stale"}","steps":[1]}]},
        {"id":"c2","ordinal":2,"source":"body","text":"Receipts are emailed.","rule":null,"covered":false,"cases":[]}],
        "cases":[{"id":"k1","code":"TC-1","title":"REQ-1 boundary","category":"boundary","revision":1,"sourceRevision":1,
        "state":"${if (approved == 1) "approved" else "stale"}","reason":"independent_approval",
        "validation":{"id":"a1","outcome":"clear","current":true},"run":{"id":"r1","code":"RUN-1","state":"completed","outcome":"failed","defects":[{"id":"d1","code":"BUG-1","state":"confirmed"}]}}],"unresolved":[]}],
        "export":{"status":"disabled","reason":"distribution_policy_required"}}"""

    @Test fun traceIsReadOnlyAndFiltersBaselinesAndStates() = runBlocking {
        signIn()
        reply(project); reply(trace("b2", true, 1))
        model.trace()
        var state = idle()
        drain(1)
        assertEquals("/api/v1/projects/one/trace", request().path)
        assertEquals(Screen.Trace, state.screen)
        assertEquals(1, state.trace!!.totals.approved)
        assertEquals("disabled", state.trace!!.export.status)
        assertFalse(state.trace!!.requirements.single().clauses[1].covered)

        reply(project); reply(trace("b1", false, 0))
        model.trace(state.traceFilter.copy(baselineId = "b1", state = "stale"))
        state = idle()
        drain(1)
        assertEquals("/api/v1/projects/one/trace?baselineId=b1&state=stale", request().path)
        assertFalse(state.trace!!.baseline!!.current)
        assertEquals(0, state.trace!!.totals.approved)

        model.back()
        assertEquals(Screen.Dashboard, model.state.value.screen)
    }

    private val reviewerProject = project.replace("\"member\",\"author\"", "\"member\",\"independent_reviewer\"")
    private fun impactSummary(state: String, current: String) = """"id":"i1","baselineId":"b2","previousBaselineId":"b1",
        "requirementId":"r1","requirementCode":"REQ-1","oldRevision":1,"newRevision":2,"newVersionId":"v2","caseId":"k1",
        "caseCode":"TC-1","caseTitle":"REQ-1 boundary","caseRevision":1,"step":1,"assertionId":"a1","method":"impact-v1",
        "prior":{"class":"supported","reason":"rule_agrees"},"current":$current,
        "disposition":"unmapped","outcome":"${if (current == "null") "unmapped" else "changed"}","state":"$state",
        "latestReconciliation":null,"canReconcile":${state == "needs_reconciliation"},"createdAt":"2026-12-21T10:00:00Z""""
    private fun impact(state: String, current: String = "null", relation: String = "unmapped") = """{${impactSummary(state, current)},
        "evidence":{},"evidenceHash":"h","links":[{"oldClauseId":"c1","oldText":"The page must load within 2 seconds.",
        "newClauseId":${if (relation == "replaced") "\"n1\"" else "null"},
        "newText":${if (relation == "replaced") "\"The page must load within 3 seconds.\"" else "null"},
        "relation":"$relation","reconciliationId":null}],"reconciliations":[]}"""
    private val baselineImpact = """{"baseline":{"id":"b2","sequence":2,"current":true,"previousBaselineId":"b1",
        "createdAt":"2026-12-21T10:00:00Z"},"totals":{"equivalent":0,"changed":0,"indeterminate":0,"removed":0,
        "unmapped":1,"clarificationRequested":0},"requirements":[{"requirementId":"r1","code":"REQ-1","newVersionId":"v2",
        "newRevision":2,"clauses":[{"id":"n1","ordinal":1,"text":"The page must load within 3 seconds."}]}],
        "items":[{${impactSummary("needs_reconciliation", "null")}}]}"""

    @Test fun reviewerMapsAnUnmappedClauseOnlyWithCompleteInput() = runBlocking {
        signIn(reviewerProject)
        reply(reviewerProject); reply(baselineImpact)
        model.baselineImpact("b2")
        var state = idle()
        drain(1)
        assertEquals("/api/v1/projects/one/baselines/b2/impact", request().path)
        assertEquals(1, state.baselineImpact!!.totals.unmapped)

        reply(reviewerProject); reply(impact("needs_reconciliation")); reply(baselineImpact)
        model.openImpact("i1")
        state = idle()
        drain(1)
        assertEquals("/api/v1/projects/one/impact/i1", request().path)
        assertEquals("/api/v1/projects/one/baselines/b2/impact", request().path)
        assertEquals(listOf("n1"), state.impactClauses.map { it.id })
        // A mapping must cover every unmapped clause and carry a reason.
        model.reconcile(ImpactCommand("i1", ReconciliationInput("map", "Wording only.")))
        model.reconcile(ImpactCommand("i1", ReconciliationInput("map", " ", listOf(ClauseMapping("c1", "n1")))))
        assertEquals(state, idle())

        reply(impact("reconciled", """{"class":"supported","reason":"rule_agrees"}""", "replaced"), 201)
        model.reconcile(ImpactCommand("i1", ReconciliationInput("map", "Cap raised.", listOf(ClauseMapping("c1", "n1")))))
        state = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/impact/i1/reconciliations", sent.path)
        assertNotNull(sent.getHeader("Idempotency-Key"))
        val body = Json.parseToJsonElement(sent.body.readUtf8()).jsonObject
        assertEquals("n1", body["mappings"]!!.jsonArray[0].jsonObject["newClauseId"]!!.jsonPrimitive.content)
        assertEquals("reconciled", state.impact!!.state)
        assertFalse(state.impact!!.canReconcile)
        assertTrue(state.notice!!.contains("fresh validation"))
    }

    @Test fun authorRebasesAStaleCaseWithItsTag() = runBlocking {
        signIn()
        val stale = case().replace("\"requirementCode\":\"REQ-1\",", "\"requirementCode\":\"REQ-1\",\"approvedSourceRevision\":2,")
        reply(project); reply(stale, tag = "c1")
        model.openCase("k1")
        idle()
        drain(2)
        reply("""{"type":"about:blank","status":409,"code":"reconciliation_required","title":"Conflict",
            "correlationId":"x"}""", 409)
        model.rebaseCase()
        var state = idle()
        val first = request()
        assertEquals("/api/v1/projects/one/cases/k1/rebases", first.path)
        assertEquals("\"c1\"", first.getHeader("If-Match"))
        assertEquals("cv1", Json.parseToJsonElement(first.body.readUtf8()).jsonObject["caseVersionId"]!!.jsonPrimitive.content)
        assertTrue(state.error!!.contains("independent reviewer must reconcile"))

        val moved = stale.replace("\"sourceRevision\":1,", "\"sourceRevision\":2,")
        reply(moved, tag = "c2")
        model.rebaseCase()
        state = idle()
        request()
        assertEquals(2, state.testCase!!.value.head.sourceRevision)
        assertEquals("c2", state.testCase!!.tag.trim('"'))
        // A current case cannot be rebased again.
        model.rebaseCase()
        assertEquals(state, idle())
    }

    private val tester = project.replace("author", "tester")
    private fun runJson(state: String = "assigned", outcome: String? = null, result: String = "null",
                        canRecord: Boolean = true, canReassign: Boolean = true) = """{"id":"run1","code":"RUN-1","channel":"manual",
        "state":"$state","outcome":${outcome?.let { "\"$it\"" } ?: "null"},"baseline":{"id":"b1","sequence":1,"current":true},
        "requestedBy":{"membershipId":"m1","displayName":"Taylor"},"assignee":{"membershipId":"m2","displayName":"Casey"},
        "createdAt":"2026-12-22T10:00:00Z","finishedAt":${if (state == "completed") "\"2026-12-22T11:00:00Z\"" else "null"},
        "totals":{"steps":1,"passed":0,"failed":0,"blocked":${if (result == "null") 0 else 1},"skipped":0,
        "unrecorded":${if (result == "null") 1 else 0}},
        "summary":${if (state == "completed") """{"totals":{"steps":1,"passed":0,"failed":0,"blocked":1,"skipped":0,
        "unrecorded":0},"unresolved":[{"caseCode":"TC-1","runCaseId":"rc1","stepId":"s1","step":1,"status":"blocked"}]}"""
        else "null"},"viewer":{"canRecord":$canRecord,"canReassign":$canReassign,"canReport":true},
        "cases":[{"runCaseId":"rc1","caseId":"k1","caseCode":"TC-1","caseVersionId":"cv1","revision":1,"title":"Pay",
        "preconditions":null,"approved":true,"steps":[{"stepId":"s1","ordinal":1,"action":"Pay",
        "testData":[{"name":"seconds","value":"2"}],"expected":"Payment is confirmed",
        "attempts":${if (result == "null") "[]" else "[$result]"},"result":$result,"defect":null}]}],"evidence":"disabled","scope":null}"""
    private val blocked = """{"id":"a1","attempt":1,"status":"blocked","expected":"Payment is confirmed","actual":null,
        "reason":"Sandbox down","recordedBy":"Casey","createdAt":"2026-12-22T10:30:00Z"}"""

    @Test fun testerAssignsApprovedRevisionsFromTheLibrary() = runBlocking {
        signIn(tester)
        reply(tester)
        reply("""{"items":[{"caseId":"k1","caseCode":"TC-1","requirementCode":"REQ-1","caseVersionId":"cv1","revision":1,
            "title":"Pay","category":"functional","priority":null,"openRuns":0}],"nextCursor":null,"total":1}""")
        reply("""{"items":[{"membershipId":"m2","displayName":"Casey"}]}""")
        reply("""{"items":[],"nextCursor":null}""")
        model.runs()
        var state = idle()
        drain(4)
        assertTrue(state.tester)
        assertEquals(listOf("cv1"), state.library!!.items.map { it.caseVersionId })
        // Nothing chosen: no request.
        model.runCommand(RunCommand.Create(ManualRunInput("m2", emptyList())))
        assertEquals(state, idle())
        reply(runJson(), 201, tag = "r1")
        reply("""{"items":[{"membershipId":"m1","displayName":"Taylor"},{"membershipId":"m2","displayName":"Casey"}]}""")
        model.runCommand(RunCommand.Create(ManualRunInput("m2", listOf("cv1"))))
        state = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/manual-runs", sent.path)
        assertNotNull(sent.getHeader("Idempotency-Key"))
        val body = Json.parseToJsonElement(sent.body.readUtf8()).jsonObject
        assertEquals("m2", body["assigneeId"]!!.jsonPrimitive.content)
        assertEquals("cv1", body["caseVersionIds"]!!.jsonArray.single().jsonPrimitive.content)
        assertEquals(Screen.Run, state.screen)
        assertEquals("RUN-1", state.run!!.value.code)
        assertEquals("r1", state.run!!.tag.trim('"'))
    }

    @Test fun assigneeRecordsReasonsAndFinishesIncompleteNeverPassed() = runBlocking {
        signIn(tester)
        reply(tester); reply(runJson(canReassign = false), tag = "r1")
        model.openRun("run1")
        var state = idle()
        drain(2)
        // A blocked step without a reason is refused before any request.
        model.runCommand(RunCommand.Record("run1", StepResultInput("rc1", "s1", "blocked", null, " ")))
        assertEquals(state, idle())
        assertFalse(StepResultInput("rc1", "s1", "passed", null, "why").valid)
        reply(runJson("in_progress", result = blocked, canReassign = false), 201, tag = "r2")
        model.runCommand(RunCommand.Record("run1", StepResultInput("rc1", "s1", "blocked", null, "Sandbox down")))
        state = idle()
        val recorded = request()
        assertEquals("/api/v1/projects/one/runs/run1/step-results", recorded.path)
        assertNull(recorded.getHeader("If-Match"))
        assertEquals("blocked", state.run!!.value.cases.single().steps.single().result!!.status)
        reply(runJson("completed", "incomplete", blocked, canRecord = false, canReassign = false), tag = "r3")
        model.runCommand(RunCommand.Complete("run1"))
        state = idle()
        val finished = request()
        assertEquals("/api/v1/projects/one/runs/run1/completions", finished.path)
        assertEquals("\"r2\"", finished.getHeader("If-Match"))
        assertEquals("incomplete", state.run!!.value.outcome)
        assertEquals("blocked", state.run!!.value.summary!!.unresolved.single().status)
        assertTrue(state.notice!!.contains("Incomplete"))
        // Finished runs are read-only.
        model.runCommand(RunCommand.Complete("run1"))
        assertEquals(state, idle())
    }

    @Test fun startedRunsCannotBeReassigned() = runBlocking {
        signIn(tester)
        reply(tester); reply(runJson(), tag = "r1")
        reply("""{"items":[{"membershipId":"m1","displayName":"Taylor"},{"membershipId":"m2","displayName":"Casey"}]}""")
        model.openRun("run1")
        idle()
        drain(3)
        reply("""{"type":"about:blank","status":409,"code":"run_started","title":"Conflict","correlationId":"x"}""", 409)
        model.runCommand(RunCommand.Reassign("run1", RunAssignmentInput("m1")))
        val state = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/runs/run1/assignment", sent.path)
        assertEquals("PUT", sent.method)
        assertEquals("\"r1\"", sent.getHeader("If-Match"))
        assertTrue(state.error!!.contains("can no longer be reassigned"))
    }

    @Test fun membersWithoutTheTesterRoleOnlyReadRuns() = runBlocking {
        signIn()
        reply(project)
        reply("""{"items":[{"id":"run1","code":"RUN-1","state":"completed","outcome":"failed",
            "assignee":{"membershipId":"m2","displayName":"Casey"},"caseCount":1,"baselineId":"b1",
            "createdAt":"2026-12-22T10:00:00Z","finishedAt":"2026-12-22T11:00:00Z"}],"nextCursor":null}""")
        model.runs()
        val state = idle()
        assertEquals("/api/v1/projects/one", request().path)
        assertEquals("/api/v1/projects/one/runs?sort=-created_at", request().path)
        assertFalse(state.tester)
        assertNull(state.library)
        assertEquals("failed", state.runs!!.items.single().outcome)
        model.runCommand(RunCommand.Create(ManualRunInput("m2", listOf("cv1"))))
        assertEquals(state, idle())
    }

    private fun defectJson(state: String = "draft", severity: String? = null, priority: String? = null,
                           canEdit: Boolean = true, canConfirm: Boolean = false) = """{"id":"d1","code":"BUG-1","state":"$state",
        "summary":"TC-1 step 1 failed","reproduction":"1. Pay","expected":"Payment is confirmed","actual":"No confirmation",
        "severity":${severity?.let { "\"$it\"" } ?: "null"},"priority":${priority?.let { "\"$it\"" } ?: "null"},
        "author":{"membershipId":"m2","displayName":"Casey"},
        "confirmedBy":${if (state == "confirmed") """{"membershipId":"m2","displayName":"Casey"}""" else "null"},
        "confirmedAt":${if (state == "confirmed") "\"2026-12-22T12:00:00Z\"" else "null"},"withdrawnBy":null,"withdrawnAt":null,
        "createdAt":"2026-12-22T11:00:00Z","source":{"runId":"run1","runCode":"RUN-1","runCaseId":"rc1","caseId":"k1",
        "caseCode":"TC-1","caseVersionId":"cv1","revision":1,"stepId":"s1","step":1,"stepResultId":"a1","attempt":1,
        "status":"failed","actual":"No confirmation","recordedAt":"2026-12-22T10:30:00Z"},
        "missing":${if (severity == null) "[\"severity\",\"priority\"]" else "[]"},"blockers":[],
        "viewer":{"canEdit":$canEdit,"canConfirm":$canConfirm,"canWithdraw":$canEdit},"suggestions":"disabled","evidence":"disabled"}"""
    private val failed = """{"id":"a1","attempt":1,"status":"failed","expected":"Payment is confirmed","actual":"No confirmation",
        "reason":null,"recordedBy":"Casey","createdAt":"2026-12-22T10:30:00Z"}"""

    @Test fun assigneeReportsAFailureThenConfirmsWithSeverityAndPriority() = runBlocking {
        signIn(tester)
        reply(tester); reply(runJson("in_progress", result = failed, canReassign = false), tag = "r1")
        model.openRun("run1")
        idle()
        drain(2)
        reply(defectJson(), 201, tag = "d1")
        model.defectCommand(DefectCommand.Draft(DefectDraftInput("a1")))
        var state = idle()
        val drafted = request()
        assertEquals("/api/v1/projects/one/defects", drafted.path)
        assertEquals("a1", Json.parseToJsonElement(drafted.body.readUtf8()).jsonObject["stepResultId"]!!.jsonPrimitive.content)
        assertEquals(Screen.Defect, state.screen)
        assertEquals(listOf("severity", "priority"), state.defect!!.value.missing)
        // Not confirmable yet: no request.
        model.defectCommand(DefectCommand.Confirm("d1"))
        assertEquals(state, idle())
        // An incomplete edit is refused locally.
        model.defectCommand(DefectCommand.Edit("d1", state.defect!!.value.input.copy(actual = " ")))
        assertEquals(state, idle())
        reply(defectJson(severity = "major", priority = "high", canConfirm = true), tag = "d2")
        model.defectCommand(DefectCommand.Edit("d1", state.defect!!.value.input.copy(severity = "major", priority = "high")))
        state = idle()
        val edited = request()
        assertEquals("PUT", edited.method)
        assertEquals("\"d1\"", edited.getHeader("If-Match"))
        reply(defectJson("confirmed", "major", "high", canEdit = false), tag = "d3")
        model.defectCommand(DefectCommand.Confirm("d1"))
        state = idle()
        val confirmed = request()
        assertEquals("/api/v1/projects/one/defects/d1/confirmations", confirmed.path)
        assertEquals("\"d2\"", confirmed.getHeader("If-Match"))
        assertEquals("confirmed", state.defect!!.value.state)
        assertTrue(state.notice!!.contains("BUG-1 confirmed"))
        model.defectCommand(DefectCommand.Withdraw("d1"))
        assertEquals(state, idle())
    }

    @Test fun defectListDecodesStrictly() = runBlocking {
        signIn()
        reply(project)
        reply("""{"items":[{"id":"d1","code":"BUG-1","state":"confirmed","summary":"No confirmation","severity":"major",
            "priority":"high","caseCode":"TC-1","step":1,"runId":"run1","createdAt":"2026-12-22T11:00:00Z"}],
            "nextCursor":null,"total":1}""")
        model.defects()
        val state = idle()
        assertEquals("/api/v1/projects/one", request().path)
        assertEquals("/api/v1/projects/one/defects?sort=-created_at", request().path)
        assertEquals("BUG-1", state.defects!!.items.single().code)
    }

    private val candidatesJson = """{"baseline":{"id":"b2","sequence":2},"changedRequirements":1,
        "affected":[{"caseId":"k2","caseCode":"TC-2","caseVersionId":"v2","revision":2,"title":"Receipt",
        "requirementCode":"REQ-1","changedOutcomes":0,"rank":1,"reasons":["requirement_changed"]}],
        "unaffected":[{"caseId":"k3","caseCode":"TC-3","caseVersionId":"v3","revision":1,"title":"Partial",
        "requirementCode":"REQ-2","changedOutcomes":0}],"unresolved":[{"caseId":"k1","caseCode":"TC-1","requirementCode":"REQ-1"}],
        "viewer":{"canSelect":true}}"""
    private fun scopeJson(canRun: Boolean = false) = """{"id":"s1","code":"REG-1","rationale":"Cap raised","scopeHash":"h",
        "baseline":{"id":"b2","sequence":2,"current":true},"reviewer":{"membershipId":"m1","displayName":"Jamie"},
        "createdAt":"2026-12-22T10:00:00Z","items":[{"caseId":"k2","caseCode":"TC-2","caseVersionId":"v2","revision":2,
        "title":"Receipt","decision":"included","basis":"impact","rank":1,"reason":null},{"caseId":"k3","caseCode":"TC-3",
        "caseVersionId":"v3","revision":1,"title":"Partial","decision":"included","basis":"discretionary","rank":null,
        "reason":"Shares the receipt"}],"runs":[],"comparison":{"items":[{"caseId":"k2","current":null,
        "previous":{"runId":"r0","runCode":"RUN-1","caseVersionId":"v1","outcome":"passed"},"change":"unobserved"}],
        "totals":{"included":2,"observed":0,"passed":0,"failed":0,"incomplete":0,"unobserved":2,"regressed":0,"fixed":0,"new":0}},
        "viewer":{"canRun":$canRun}}"""

    @Test fun reviewerFreezesAScopeWithReasons() = runBlocking {
        signIn(reviewerProject)
        reply(reviewerProject); reply(candidatesJson); reply("""{"items":[],"nextCursor":null}""")
        model.regression()
        var state = idle()
        drain(3)
        val candidates = state.candidates!!
        assertTrue(candidates.viewer.canSelect)
        // An unaffected case without a reason, or an empty rationale, never leaves the device.
        val incomplete = scopeInput(candidates, "Cap raised", emptyMap(), mapOf("v3" to " "))
        assertFalse(incomplete.valid)
        model.freezeScope(scopeInput(candidates, " ", emptyMap(), emptyMap()))
        assertEquals(state, idle())
        val input = scopeInput(candidates, "Cap raised", emptyMap(), mapOf("v3" to "Shares the receipt"))
        assertEquals(listOf("v2", "v3"), input.included.map { it.caseVersionId })
        assertEquals(listOf(null, "Shares the receipt"), input.included.map { it.reason })
        reply(scopeJson(), 201, tag = "s1")
        model.freezeScope(input)
        state = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/regression-scopes", sent.path)
        val body = Json.parseToJsonElement(sent.body.readUtf8()).jsonObject
        assertEquals("Cap raised", body["rationale"]!!.jsonPrimitive.content)
        assertEquals(2, body["included"]!!.jsonArray.size)
        assertEquals(Screen.Scope, state.screen)
        assertEquals("REG-1", state.scope!!.value.code)
        assertEquals("unobserved", state.scope!!.value.comparison.items.single().change)
    }

    @Test fun testerRunsExactlyTheScope() = runBlocking {
        signIn(tester)
        reply(tester); reply(scopeJson(canRun = true), tag = "s1")
        reply("""{"items":[{"membershipId":"m2","displayName":"Casey"}]}""")
        model.openScope("s1")
        idle()
        drain(3)
        reply(runJson().replace("\"scope\":null", "\"scope\":{\"id\":\"s1\",\"code\":\"REG-1\"}")
            .replace("\"cases\":[{\"runCaseId\":\"rc1\",\"caseId\":\"k1\",\"caseCode\":\"TC-1\",\"caseVersionId\":\"cv1\"",
                "\"cases\":[{\"runCaseId\":\"rc1\",\"caseId\":\"k2\",\"caseCode\":\"TC-2\",\"caseVersionId\":\"v2\""),
            201, tag = "r1")
        model.runCommand(RunCommand.Create(ManualRunInput("m2", listOf("v2", "v3"), "s1")))
        val state = idle()
        val body = Json.parseToJsonElement(request().body.readUtf8()).jsonObject
        assertEquals("s1", body["scopeId"]!!.jsonPrimitive.content)
        assertEquals(listOf("v2", "v3"), body["caseVersionIds"]!!.jsonArray.map { it.jsonPrimitive.content })
        // The returned run lists only one of the two scoped revisions, so the response is rejected.
        assertNull(state.run)
    }

    private fun readinessJson(decision: String = "withheld") = """{"baseline":{"id":"b2","sequence":2,"current":true,
        "createdAt":"2026-12-22T10:00:00Z"},"baselines":[{"id":"b2","sequence":2,"current":true,"createdAt":"2026-12-22T10:00:00Z"}],
        "policy":{"id":null,"state":"not_approved","decision":"D5"},"score":null,
        "decision":{"state":"$decision","reason":"release_policy_required"},
        "gates":[{"key":"traceability","label":"Requirement coverage (M06)","state":"available","reason":"derived",
        "figures":{"uncovered":1},"sourceTime":null,"link":"trace","decisions":[]},{"key":"api_testing","label":"API testing (M11)",
        "state":"unavailable","reason":"decision_pending","figures":{},"sourceTime":null,"link":null,"decisions":["D4","D6"]}],
        "blockers":[{"kind":"confirmed_defects","count":2,"link":"defects"}],"viewer":{"canDecide":false,"canOverride":false}}"""

    @Test fun readinessIsReadOnlyAndRejectsInventedDecisions() = runBlocking {
        signIn()
        reply(project); reply(readinessJson())
        model.readiness()
        var state = idle()
        assertEquals("/api/v1/projects/one", request().path)
        assertEquals("/api/v1/projects/one/readiness", request().path)
        val data = state.readiness!!
        assertTrue(data.withheld)
        assertEquals(listOf("available", "unavailable"), data.gates.map { it.state })
        reply(project); reply(readinessJson().replace("b2", "b1").replace("\"current\":true", "\"current\":false"))
        model.showReadiness("b1")
        state = idle()
        request()
        assertEquals("/api/v1/projects/one/readiness?baselineId=b1", request().path)
        assertEquals(false, state.readiness?.baseline?.current)
        reply(project); reply(readinessJson())
        model.showReadiness("b1")
        assertNull(idle().readiness)
        request(); request()
        // A response that claims a decision is outside the contract and never shown.
        reply(project); reply(readinessJson(decision = "approved"))
        model.readiness()
        state = idle()
        assertNull(state.readiness)
    }

    private fun reportJson(baseline: String = "b1", distribution: String = "disabled") = """{"id":"p1","code":"RPT-1",
        "template":"test_summary","title":"Test summary","contentHash":"${"a".repeat(64)}","createdAt":"2026-12-22T10:00:00Z",
        "createdBy":{"membershipId":"m1","displayName":"Riley"},"baseline":{"id":"$baseline","sequence":1,"current":false},
        "freshness":"baseline_superseded","score":null,"sections":[{"key":"executed","title":"Executed runs",
        "state":"stale","reason":"baseline_superseded","figures":{"passed":1},"sourceTime":"2026-12-21T10:00:00Z",
        "link":"runs","columns":["Run","State","Outcome","Cases","Finished"],
        "rows":[{"cells":["RUN-1","completed","passed","1","2026-12-21T10:00:00Z"],"link":"runs/u1"}]}],
        "distribution":{"status":"$distribution","reason":"distribution_policy_required","decision":"D7"}}"""

    @Test fun reportPreviewsFreezeTheChosenBaselineAndStayProtected() = runBlocking {
        signIn()
        reply(project); reply("""{"items":[],"nextCursor":null}"""); reply(trace("b2", true, 1))
        model.reports()
        var state = idle()
        drain(3)
        assertEquals(listOf("b2", "b1"), state.reportBaselines.map { it.id })
        reply(reportJson(), 201, tag = "p1")
        model.freezeReport(ReportInput("test_summary", "b1"))
        state = idle()
        val body = Json.parseToJsonElement(request().body.readUtf8()).jsonObject
        assertEquals("b1", body["baselineId"]!!.jsonPrimitive.content)
        assertEquals(Screen.Report, state.screen)
        val section = state.report!!.value.sections.single()
        assertEquals("stale" to 1, section.state to section.figures["passed"])
        // A snapshot offering distribution is outside the contract and never shown.
        reply(project); reply(reportJson(distribution = "enabled"), tag = "p1")
        model.openReport("p1")
        state = idle()
        drain(2)
        assertNull(state.report)
    }
}
