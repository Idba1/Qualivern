package com.qualivern.app

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.Json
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

/** M02 native flows through the real Retrofit serializer and state model against loopback fixtures. */
@OptIn(ExperimentalCoroutinesApi::class)
class RequirementsTest {
    private val server = MockWebServer()
    private lateinit var model: WorkspaceModel
    private val cache = object : AppearanceCache {
        override suspend fun read(userId: String): Appearance? = null
        override suspend fun store(userId: String, confirmed: Appearance) = Unit
    }

    private val login = """{"accessToken":"synthetic","tokenType":"Bearer","session":{"userId":"actor",
        "displayName":"Test","expiresAt":"${Instant.now().plusSeconds(3600)}",
        "canCreateProject":false,"governancePolicyIds":[]}}"""
    private fun project(vararg roles: String) = """{"id":"one","name":"First","description":null,
        "governancePolicyId":"policy","roles":[${roles.joinToString(",") { "\"$it\"" }}]}"""
    private val dashboard = """{"projectId":"one","evaluationState":"unevaluated","requirementCount":1,
        "caseCount":0,"qrs":null,"overrideAllowed":false}"""
    private val appearance = """{"mode":"system","accent":"indigo","background":"default","deviceColor":false}"""
    private val empty = """{"items":[],"nextCursor":null}"""

    private fun question(status: String) = """{"id":"q1","ordinal":1,"clause":1,"kind":"vague_term","term":"fast",
        "prompt":"Define fast.","required":true,"status":"$status","response":${if (status == "answered") "\"Under 2 s\"" else "null"},
        "sourceRef":null}"""
    private fun analysis(status: String) = """{"id":"a1","versionId":"v1","createdAt":"2026-12-20T10:00:00Z",
        "method":"rules-v1","actors":[],"conditions":[],"inputs":[],"expectedBehavior":["load fast"],
        "clauses":[{"ordinal":1,"source":"body","start":0,"end":24,"text":"The page must load fast.",
        "mode":"informal","proposal":null}],"insufficientSource":false,"clarifications":[],"questions":[${question(status)}]}"""
    private fun requirement(revision: Int = 1, state: String = "draft", analysis: String? = null) =
        """{"id":"r1","code":"REQ-1","projectId":"one","reviewState":"${if (state == "submitted") "awaiting_review" else "draft"}",
        "approvedRevision":null,"generationEligible":false,"head":{"id":"v$revision","revision":$revision,
        "previousId":${if (revision > 1) "\"v${revision - 1}\"" else "null"},"title":"Fast page","kind":"requirement",
        "priority":"medium","state":"$state","contentHash":"abc","createdAt":"2026-12-20T10:00:00Z",
        "submittedAt":${if (state == "submitted") "\"2026-12-20T10:05:00Z\"" else "null"},
        "body":"The page must load fast.","sourceRef":null,"criteria":[],"frozenClauses":[]},
        "analysis":${analysis ?: "null"},"revisions":[]}"""
    private val summary = """{"items":[{"id":"r1","code":"REQ-1","revision":1,"title":"Fast page","kind":"requirement",
        "priority":"medium","reviewState":"draft","updatedAt":"2026-12-20T10:00:00Z"}],"nextCursor":null}"""

    @Before
    fun start() {
        Dispatchers.setMain(Dispatchers.Unconfined)
        server.start()
        model = WorkspaceModel(WorkspaceRepository(workspaceApi(server.url("/api/v1/").toString())), cache)
    }

    @After
    fun stop() {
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

    private suspend fun openRequirement(vararg roles: String) {
        reply(login, 201); reply(appearance, tag = "pref"); reply(empty)
        model.login("test@example.com", "synthetic")
        idle()
        reply(project(*roles)); reply(dashboard)
        model.open("one")
        idle()
        reply(project(*roles)); reply(summary)
        model.requirements()
        assertEquals("REQ-1", idle().requirements?.items?.single()?.code)
        reply(project(*roles)); reply(requirement(analysis = analysis("open")), tag = "t1")
        model.openRequirement("r1")
        assertEquals("r1", idle().requirement?.value?.id)
        drain(9)
    }

    @Test fun requiredQuestionBlocksSubmitUntilAnsweredWithCurrentTag() = runBlocking {
        openRequirement("member", "author")
        val opened = idle()
        assertTrue(opened.author)
        assertFalse(opened.requirement!!.value.submittable)
        model.submit()
        assertFalse("A blocked submission must not reach the server", idle().busy)

        reply(requirement(2, analysis = analysis("answered")), 201, tag = "t2")
        model.answer("q1", "  Under 2 s  ", "")
        val answered = idle()
        val sent = request()
        assertEquals("/api/v1/projects/one/requirement-questions/q1/clarifications", sent.path)
        assertEquals("\"t1\"", sent.getHeader("If-Match"))
        val body = Json.parseToJsonElement(sent.body.readUtf8()).jsonObject
        assertEquals("Under 2 s", body["response"]!!.jsonPrimitive.content)
        val successor = answered.requirement!!.value
        assertEquals(2, successor.head.revision)
        assertTrue(successor.submittable)

        reply(requirement(2, "submitted", analysis("answered")), tag = "t3")
        model.submit()
        val submitted = idle()
        val submit = request()
        assertEquals("/api/v1/projects/one/requirement-versions/v2/submissions", submit.path)
        assertEquals("\"t2\"", submit.getHeader("If-Match"))
        val frozen = submitted.requirement!!.value
        assertEquals("awaiting_review", frozen.reviewState)
        assertNull(frozen.approvedRevision)
    }

    @Test fun unconfirmedCommandRetriesWithSameKey() = runBlocking {
        openRequirement("member", "author")
        reply("{}", 503)
        model.analyze()
        assertTrue(idle().uncertain)
        val first = request()
        reply(requirement(analysis = analysis("open")), 201, tag = "t1")
        model.save()
        assertFalse(idle().uncertain)
        val retry = request()
        assertEquals(first.path, retry.path)
        assertEquals(first.getHeader("Idempotency-Key"), retry.getHeader("Idempotency-Key"))
    }

    @Test fun membersWithoutAuthorRoleCannotWriteOrOpenEditor() = runBlocking {
        openRequirement("member")
        assertFalse(idle().author)
        model.analyze()
        model.answer("q1", "Under 2 s", "")
        model.defer("q1")
        assertNull("No write may leave the client", server.takeRequest(300L, TimeUnit.MILLISECONDS))
        reply(project("member"))
        model.newRequirement()
        val denied = idle()
        assertEquals(Screen.Projects, denied.screen)
    }

    @Test fun staleRevisionKeepsDraftAndConflictMessageIsSpecific() = runBlocking {
        openRequirement("member", "author")
        reply(project("member", "author")); reply(requirement(analysis = analysis("open")), tag = "t1")
        model.editRequirement()
        idle()
        drain(2)
        model.editDraft(idle().draft.copy(body = "The page must load within 2 seconds."))
        assertTrue(idle().dirty)
        reply("""{"code":"stale_version"}""", 412)
        reply(project("member", "author")); reply(requirement(2), tag = "t9")
        model.save()
        val stale = idle()
        assertEquals("The page must load within 2 seconds.", stale.draft.body)
        assertTrue(stale.conflict)

        model.resolve(false)
        drain(3)
        // Whitespace-only edits normalize to the saved text, so no revision request leaves the client.
        model.editDraft(idle().draft.copy(title = " Fast page "))
        assertFalse(idle().dirty)
        model.save()
        assertNull(server.takeRequest(300L, TimeUnit.MILLISECONDS))
    }

    @Test fun normalizedDraftMatchesServerTrimming() {
        val raw = RequirementInput(" A ", "story", "low", " Body ", "  ", listOf(" one ", " ", ""))
        assertEquals(RequirementInput("A", "story", "low", "Body", null, listOf("one")), raw.normalized())
    }
}
