package com.qualivern.app

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.*
import java.io.IOException
import java.time.Instant
import java.util.UUID
import java.util.concurrent.TimeUnit

@Serializable
class Credentials(val email: String, val password: String)

@Serializable
class NativeSession(val accessToken: String, val tokenType: String, val session: Session)

@Serializable
data class Session(
    val userId: String, val displayName: String, val expiresAt: String,
    val canCreateProject: Boolean, val governancePolicyIds: List<String>,
) {
    val creationAllowed get() = canCreateProject && governancePolicyIds.isNotEmpty()
}

@Serializable
data class Appearance(
    val mode: String = "system",
    val accent: String = "indigo",
    val background: String = "default",
    val deviceColor: Boolean = false,
)

@Serializable
data class Project(
    val id: String, val name: String, val description: String?,
    val governancePolicyId: String, val roles: List<String>,
) {
    val administrator get() = "administrator" in roles && "member" in roles
}

@Serializable
data class ProjectInput(val name: String, val description: String?, val governancePolicyId: String)

@Serializable
data class Settings(val name: String, val description: String?)

@Serializable
data class Dashboard(
    val projectId: String, val evaluationState: String, val requirementCount: Int,
    val caseCount: Int, val qrs: Nothing?, val overrideAllowed: Boolean,
)

@Serializable
data class Membership(
    val id: String, val projectId: String, val userId: String,
    val displayName: String, val roles: List<String>, val state: String,
) {
    fun editableBy(project: Project, actorId: String): Boolean =
        project.id == projectId && project.administrator && userId != actorId &&
            state == "active" && roles.toSet() in listOf(setOf("member"), setOf("member", "author"))
}

@Serializable
data class GrantChange(val roles: List<String>, val state: String) {
    companion object {
        val member = GrantChange(listOf("member"), "active")
        val author = GrantChange(listOf("member", "author"), "active")
        val revoked = GrantChange(emptyList(), "revoked")
    }
}

@Serializable
data class Page<T>(val items: List<T>, val nextCursor: String?)

data class Version<T>(val value: T, val tag: String)
data class WriteIntent(val payload: Any, val path: String, val tag: String?) {
    val key = UUID.randomUUID().toString()
}

@Serializable
private data class Problem(val code: String? = null, val errors: List<FieldIssue> = emptyList())

@Serializable
private data class FieldIssue(val pointer: String, val code: String)

class ApiError(val status: Int, val pointer: String? = null, val code: String? = null) : IOException()

// Explicit header parameters keep a request bound to the initiating session.
// No mutable global token, browser cookie channel or redirect to another origin.
interface WorkspaceApi {
    @GET("auth/oauth/providers")
    suspend fun providers(): Response<Providers>

    @GET("auth/oauth/links")
    suspend fun linked(@Header("Authorization") auth: String): Response<Providers>

    @POST("auth/oauth/{provider}/start")
    suspend fun start(
        @Path("provider") provider: String, @Header("Authorization") auth: String?,
        @Body body: BrowserStart,
    ): Response<BrowserFlow>

    @POST("auth/oauth/{provider}/complete")
    suspend fun complete(
        @Path("provider") provider: String, @Body body: BrowserProof,
    ): Response<NativeSession>

    @POST("auth/oauth/{provider}/complete")
    suspend fun link(
        @Path("provider") provider: String, @Header("Authorization") auth: String,
        @Body body: BrowserProof,
    ): Response<LinkResult>

    @POST("auth/native-sessions")
    suspend fun login(@Body body: Credentials): Response<NativeSession>

    @GET("auth/session")
    suspend fun session(@Header("Authorization") auth: String): Response<Session>

    @DELETE("auth/session")
    suspend fun logout(@Header("Authorization") auth: String): Response<Unit>

    @GET("me/appearance")
    suspend fun appearance(@Header("Authorization") auth: String): Response<Appearance>

    @PUT("me/appearance")
    suspend fun saveAppearance(
        @Header("Authorization") auth: String, @Header("Idempotency-Key") key: String,
        @Header("If-Match") tag: String, @Body value: Appearance,
    ): Response<Appearance>

    @GET("projects")
    suspend fun projects(
        @Header("Authorization") auth: String, @Query("q") query: String?,
        @Query("cursor") cursor: String?, @Query("sort") sort: String,
    ): Response<Page<Project>>

    @POST("projects")
    suspend fun create(
        @Header("Authorization") auth: String, @Header("Idempotency-Key") key: String,
        @Body body: ProjectInput,
    ): Response<Project>

    @GET("projects/{projectId}")
    suspend fun project(@Header("Authorization") auth: String, @Path("projectId") id: String): Response<Project>

    @GET("projects/{projectId}/dashboard")
    suspend fun dashboard(@Header("Authorization") auth: String, @Path("projectId") id: String): Response<Dashboard>

    @GET("projects/{projectId}/settings")
    suspend fun settings(@Header("Authorization") auth: String, @Path("projectId") id: String): Response<Settings>

    @PUT("projects/{projectId}/settings")
    suspend fun saveSettings(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: Settings,
    ): Response<Settings>

    @GET("projects/{projectId}/memberships")
    suspend fun memberships(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Query("q") query: String?, @Query("cursor") cursor: String?, @Query("sort") sort: String,
    ): Response<Page<Membership>>

    @GET("projects/{projectId}/memberships/{membershipId}")
    suspend fun membership(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("membershipId") memberId: String,
    ): Response<Membership>

    @PUT("projects/{projectId}/memberships/{membershipId}")
    suspend fun saveMembership(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("membershipId") memberId: String, @Header("Idempotency-Key") key: String,
        @Header("If-Match") tag: String, @Body body: GrantChange,
    ): Response<Membership>
}

private val wire = Json { encodeDefaults = true }
private val problems = Json { ignoreUnknownKeys = true }

internal const val API_BASE = "https://localhost:8443/api/v1/"

internal fun workspaceApi(base: String = API_BASE): WorkspaceApi {
    val client = OkHttpClient.Builder()
        .retryOnConnectionFailure(false)
        .followRedirects(false)
        .followSslRedirects(false)
        .callTimeout(20, TimeUnit.SECONDS)
        .build()
    return Retrofit.Builder().baseUrl(base).client(client)
        .addConverterFactory(wire.asConverterFactory("application/json".toMediaType()))
        .build().create(WorkspaceApi::class.java)
}

fun <T> Response<T>.read(): T {
    if (!isSuccessful) {
        val problem = errorBody()?.use { body ->
            runCatching { problems.decodeFromString<Problem>(body.string()) }.getOrNull()
        }
        throw ApiError(code(), problem?.errors?.firstOrNull()?.pointer, problem?.code)
    }
    return body() ?: throw ApiError(502)
}

fun <T> Response<T>.versioned(): Version<T> {
    val value = read()
    val tag = headers()["ETag"]
    if (tag == null || !tag.matches(Regex("\"[^\"]+\""))) throw ApiError(502)
    return Version(value, tag)
}

class WorkspaceRepository(private val api: WorkspaceApi) {
    private var bearer: String? = null
    private val auth get() = bearer ?: throw ApiError(401)

    suspend fun login(email: String, password: String) =
        accept(api.login(Credentials(email, password)).read())

    private fun accept(result: NativeSession): Session {
        if (result.tokenType != "Bearer" || result.accessToken.isBlank()) throw ApiError(502)
        if (!Instant.parse(result.session.expiresAt).isAfter(Instant.now())) throw ApiError(401)
        bearer = "Bearer " + result.accessToken
        return result.session
    }

    suspend fun providers() = api.providers().read()
    suspend fun linked() = api.linked(auth).read()

    internal suspend fun start(provider: Provider, link: Boolean, password: String?): BrowserAttempt {
        val verifier = verifier()
        val flow = api.start(
            provider.id, if (link) auth else null,
            BrowserStart(if (link) "link" else "login", challenge(verifier), if (link) password else null),
        ).read()
        return BrowserAttempt(provider, link, flow, verifier)
    }

    internal suspend fun complete(attempt: BrowserAttempt, code: String): Session? {
        val proof = attempt.proof(code)
        val id = attempt.provider.id
        if (!attempt.link) return accept(api.complete(id, proof).read())
        if (!api.link(id, auth, proof).read().linked) throw ApiError(502)
        return null
    }

    fun clear() { bearer = null }

    suspend fun logout(): Boolean {
        val credential = bearer ?: return true
        clear()
        val response = api.logout(credential)
        response.errorBody()?.close()
        return response.code() in listOf(204, 401)
    }

    suspend fun session() = api.session(auth).read()
    suspend fun appearance() = api.appearance(auth).versioned()
    suspend fun saveAppearance(intent: WriteIntent, value: Appearance) =
        api.saveAppearance(auth, intent.key, checkNotNull(intent.tag), value).versioned()

    suspend fun projects(filter: Filter, cursor: String?) =
        api.projects(auth, filter.query, cursor, filter.order).read()
    suspend fun create(intent: WriteIntent, value: ProjectInput) = api.create(auth, intent.key, value).read()

    suspend fun project(id: String) = api.project(auth, id).read().also {
        if (it.id != id || "member" !in it.roles) throw ApiError(403)
    }

    suspend fun dashboard(id: String) = api.dashboard(auth, id).read().also {
        if (it.projectId != id || it.overrideAllowed) throw ApiError(403)
    }

    suspend fun settings(id: String) = api.settings(auth, id).versioned()

    suspend fun saveSettings(id: String, intent: WriteIntent, value: Settings) =
        api.saveSettings(auth, id, intent.key, checkNotNull(intent.tag), value).versioned()

    suspend fun members(id: String, filter: Filter, cursor: String?) =
        api.memberships(auth, id, filter.query, cursor, filter.order).read().also { page ->
            if (page.items.any { it.projectId != id }) throw ApiError(403)
        }

    suspend fun member(id: String, memberId: String) = api.membership(auth, id, memberId).versioned().also {
        if (it.value.projectId != id || it.value.id != memberId) throw ApiError(403)
    }

    suspend fun saveMember(id: String, memberId: String, intent: WriteIntent, value: GrantChange) =
        api.saveMembership(auth, id, memberId, intent.key, checkNotNull(intent.tag), value).versioned().also {
            if (it.value.projectId != id || it.value.id != memberId) throw ApiError(403)
        }
}

data class Filter(val text: String = "", val newest: Boolean = true) {
    val query get() = text.trim().ifEmpty { null }
    val order get() = if (newest) "-created_at" else "created_at"
}
