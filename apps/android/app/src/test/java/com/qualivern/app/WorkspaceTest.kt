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

/** Exercises the actual Retrofit serializer, HTTP adapter and state model against loopback fixtures. */
@OptIn(ExperimentalCoroutinesApi::class)
class WorkspaceTest {
    private val server = MockWebServer()
    private lateinit var repository: WorkspaceRepository
    private lateinit var model: WorkspaceModel
    private val profiles = mutableMapOf<String, Appearance>()
    private val cache = object : AppearanceCache {
        override suspend fun read(userId: String) = profiles[userId]
        override suspend fun store(userId: String, confirmed: Appearance) { profiles[userId] = confirmed }
    }

    private val login = """{"accessToken":"synthetic","tokenType":"Bearer","session":{"userId":"actor",
        "displayName":"Test","expiresAt":"${Instant.now().plusSeconds(3600)}",
        "canCreateProject":true,"governancePolicyIds":["policy"]}}"""
    private val project = """{"id":"one","name":"First","description":null,"governancePolicyId":"policy",
        "roles":["member","administrator"]}"""
    private val dashboard = """{"projectId":"one","evaluationState":"unevaluated","requirementCount":0,
        "caseCount":0,"qrs":null,"overrideAllowed":false}"""
    private val appearance = """{"mode":"system","accent":"indigo","background":"default","deviceColor":false}"""
    private val empty = """{"items":[],"nextCursor":null}"""

    @Before
    fun start() {
        Dispatchers.setMain(Dispatchers.Unconfined)
        server.start()
        repository = WorkspaceRepository(workspaceApi(server.url("/api/v1/").toString()))
        model = WorkspaceModel(repository, cache)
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

    private suspend fun signedIn() {
        reply(login, 201)
        reply(appearance, tag = "pref")
        reply(empty)
        model.login("test@example.com", "synthetic")
        assertTrue(idle().projects?.items?.isEmpty() == true)
        assertNull(request().getHeader("Authorization"))
        assertEquals("Bearer synthetic", request().getHeader("Authorization"))
        assertTrue(request().path!!.startsWith("/api/v1/projects?"))
    }

    @Test fun loginFailureAndExpiryClearPrivateState() = runBlocking {
        reply("""{"code":"invalid_credentials"}""", 401)
        model.login("test@example.com", "wrong")
        assertNull(idle().session)
        request()
        signedIn()
        reply("""{"code":"invalid_session"}""", 401)
        model.refresh()
        val state = idle()
        assertNull(state.session)
        assertNull(state.projects)
        assertTrue(state.error!!.contains("expired"))
    }

    @Test fun lostAcknowledgmentReusesKeyAndSwitchingProjectClearsPriorDashboard() = runBlocking {
        signedIn()
        model.create()
        model.editDetails(Settings("First", null))
        reply("{}", 503)
        model.save()
        assertTrue(idle().uncertain)
        val sent = request()
        reply(project, 201)
        reply(project)
        reply(dashboard)
        model.save()
        assertEquals("one", idle().dashboard?.projectId)
        val retry = request()
        assertEquals(sent.getHeader("Idempotency-Key"), retry.getHeader("Idempotency-Key"))
        assertEquals(sent.body.readUtf8(), retry.body.readUtf8())
        reply("{}", 404)
        model.open("missing")
        val recovered = idle()
        assertEquals(Screen.Projects, recovered.screen)
        assertNull(recovered.dashboard)
        assertNull(recovered.project)
    }

    @Test fun staleSettingsComparePreservesDraftAndUsesNewVersionOnlyAfterReview() = runBlocking {
        signedIn()
        reply(project)
        reply(dashboard)
        model.open("one")
        idle()
        reply(project)
        reply("""{"name":"First","description":null}""", tag = "before")
        model.settings()
        assertEquals("First", idle().details.name)
        repeat(4) { request() }
        model.editDetails(Settings("Draft", null))
        reply("{}", 412)
        reply(project)
        reply("""{"name":"Someone else","description":null}""", tag = "now")
        model.save()
        val state = idle()
        assertTrue(state.conflict)
        assertEquals("Draft", state.details.name)
        assertEquals("Someone else", state.settings?.value?.name)
        assertFalse(state.maySave)
        assertEquals("\"before\"", request().getHeader("If-Match"))
        repeat(2) { request() }
        model.resolve(true)
        reply("""{"name":"Draft","description":null}""", tag = "saved")
        model.save()
        assertFalse(idle().dirty)
        assertEquals("\"now\"", request().getHeader("If-Match"))
    }

    @Test fun appearancePersistsOnlyAfterSaveAndOfflineSignOutHidesAccount() = runBlocking {
        signedIn()
        reply(appearance, tag = "pref")
        model.appearance()
        idle()
        val draft = Appearance(mode = "dark", accent = "plum", background = "minimal", deviceColor = true)
        model.preview(draft)
        assertEquals(Appearance(), profiles["actor"])
        reply(Json.encodeToString(draft), tag = "saved")
        model.save()
        assertEquals(draft, idle().saved)
        assertEquals(draft, profiles["actor"])
        assertNull(profiles["someoneElse"])
        reply("{}", 503)
        model.signOut()
        val state = idle()
        assertNull(state.session)
        assertEquals(Appearance(), state.saved)
        assertTrue(state.error!!.contains("unconfirmed"))
    }

    @Test fun memberRestrictionsAreNotBypassed() {
        val admin = Project("one", "First", null, "policy", listOf("member", "administrator"))
        val person = Membership("membership", "one", "actor", "Test", listOf("member"), "active")
        assertFalse(person.editableBy(admin, "actor"))
        assertFalse(person.editableBy(admin.copy(id = "different"), "other"))
        assertFalse(person.editableBy(admin.copy(roles = listOf("member")), "other"))
        assertFalse(person.copy(roles = emptyList(), state = "revoked").editableBy(admin, "other"))
        assertFalse(person.copy(roles = admin.roles).editableBy(admin, "other"))
        assertTrue(person.editableBy(admin, "other"))
    }

    @Test fun modeAccentAndBackgroundCombinationsKeepManualFallback() {
        for (mode in listOf("system", "light", "dark")) for (accent in presets.keys) {
            for (background in listOf("default", "minimal", "soft_tint")) for (dark in listOf(true, false)) {
                val preference = Appearance(mode, accent, background, true)
                val night = preference.night(dark)
                assertEquals(mode == "dark" || mode == "system" && dark, night)
                val tokens = preference.resolve(night, null)
                assertTrue(tokens.fallback)
                assertEquals(presets.getValue(accent).base(night), tokens.scheme.primary)
            }
        }
    }

    @Test fun browserSignInUsesChallengeAndAppHeldVerifier() = runBlocking {
        val id = "9b7a3d31-521f-41c9-a918-79cc237319ef"
        for (provider in Provider.entries) {
            val url = "${API_BASE}auth/oauth/${provider.id}/browser?flowId=$id"
            reply("""{"authorizationUrl":"$url","flowId":"$id"}""")
            val attempt = repository.start(provider, false, null)
            assertEquals(url, attempt.url)
            val start = request()
            assertNull(start.getHeader("Authorization"))
            assertNull(start.getHeader("Cookie"))
            val body = Json.parseToJsonElement(start.body.readUtf8()).jsonObject
            assertFalse(body.containsKey("password"))
            assertEquals("native", body["channel"]!!.jsonPrimitive.content)
            assertEquals("login", body["intent"]!!.jsonPrimitive.content)
            reply(login)
            assertEquals("actor", repository.complete(attempt, "ABCD2345EFGH")?.userId)
            val finish = request()
            assertNull(finish.getHeader("Authorization"))
            assertEquals("/api/v1/auth/oauth/${provider.id}/complete", finish.path)
            val proof = Json.decodeFromString<BrowserProof>(finish.body.readUtf8())
            assertEquals(body["challenge"]!!.jsonPrimitive.content, challenge(proof.verifier))
            assertFalse(url.contains(proof.verifier))
            assertFalse(url.contains(proof.code))
            repository.clear()
        }
    }

    @Test fun explicitLinkRequiresSessionAndNeverReplacesIt() = runBlocking {
        signedIn()
        val id = "9b7a3d31-521f-41c9-a918-79cc237319ef"
        val url = "${API_BASE}auth/oauth/github/browser?flowId=$id"
        reply("""{"authorizationUrl":"$url","flowId":"$id"}""")
        val attempt = repository.start(Provider.GitHub, true, "synthetic proof")
        val start = request()
        assertEquals("Bearer synthetic", start.getHeader("Authorization"))
        val body = Json.parseToJsonElement(start.body.readUtf8()).jsonObject
        assertEquals("link", body["intent"]!!.jsonPrimitive.content)
        assertEquals("synthetic proof", body["password"]!!.jsonPrimitive.content)
        reply("""{"linked":true}""")
        assertNull(repository.complete(attempt, "ABCD2345EFGH"))
        val finish = request()
        assertEquals("Bearer synthetic", finish.getHeader("Authorization"))
        assertFalse(finish.body.readUtf8().contains("synthetic proof"))
        reply("", 204)
        assertTrue(repository.logout())
        assertEquals("Bearer synthetic", request().getHeader("Authorization"))
    }

    @Test fun browserLaunchRejectsUnexpectedOriginsAndExtraParameters() {
        val id = "9b7a3d31-521f-41c9-a918-79cc237319ef"
        val url = "${API_BASE}auth/oauth/google/browser?flowId=$id"
        for (bad in listOf(url.replace("localhost", "other.example"), url + "&unexpected=1", url.replace("https", "http"))) {
            assertThrows(ApiError::class.java) { BrowserAttempt(Provider.Google, false, BrowserFlow(bad, id), verifier()) }
        }
    }
}
