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

/** M03 rule-based generation and case editing against loopback fixtures. */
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
    private fun case(revision: Int = 1, title: String = "REQ-1 boundary", archived: Boolean = false) = """{"id":"k1",
        "code":"TC-1","projectId":"one","requirementId":"r1","requirementCode":"REQ-1",
        "archivedAt":${if (archived) "\"2026-12-20T12:00:00Z\"" else "null"},"reviewState":"draft",
        "generation":{"id":"g1","route":"rules_only","method":"rules-v1","createdAt":"2026-12-20T11:00:00Z"},
        "head":{"id":"cv$revision","revision":$revision,"previousId":null,"origin":"${if (revision > 1) "edited" else "rule_example"}",
        "category":"boundary","title":"$title","priority":null,"contentHash":"x","sourceRevision":1,"sourceVersionId":"v1",
        "createdAt":"2026-12-20T11:00:00Z","preconditions":null,"steps":[{"ordinal":1,"action":"Enter Page requested",
        "testData":[{"name":"Page requested","value":"2 seconds"}],"assertion":{"expected":"Page usable",
        "input":{"value":"2"},"predicate":{"holds":true},"sources":[{"clauseId":"c1","kind":"rule","start":0,"end":36,
        "text":"The page must load within 2 seconds."}]}}]},"revisions":[]}"""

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

    private suspend fun signIn() {
        reply(login, 201); reply(appearance, tag = "pref"); reply(empty)
        model.login("test@example.com", "synthetic")
        idle()
        reply(project); reply(dashboard)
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
        model.editCaseDraft(editing.caseDraft!!.copy(title = "  Slow page "))
        assertTrue(idle().dirty)
        reply(case(2, "Slow page"), tag = "c2")
        model.save()
        val saved = idle()
        val revise = request()
        assertEquals("/api/v1/projects/one/cases/k1/versions", revise.path)
        assertEquals("\"c1\"", revise.getHeader("If-Match"))
        val body = Json.parseToJsonElement(revise.body.readUtf8()).jsonObject
        assertEquals("Slow page", body["title"]!!.jsonPrimitive.content)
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
        assertNull(server.takeRequest(300L, TimeUnit.MILLISECONDS))
    }
}
