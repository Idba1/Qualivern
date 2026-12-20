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
            state == "active" && roles.toSet() in listOf(
                setOf("member"), setOf("member", "author"), setOf("member", "independent_reviewer"))
}

@Serializable
data class GrantChange(val roles: List<String>, val state: String) {
    companion object {
        val member = GrantChange(listOf("member"), "active")
        val author = GrantChange(listOf("member", "author"), "active")
        // D2: authors cannot approve, so the reviewer grant never includes author.
        val reviewer = GrantChange(listOf("member", "independent_reviewer"), "active")
        val revoked = GrantChange(emptyList(), "revoked")
    }
}

@Serializable
data class Page<T>(val items: List<T>, val nextCursor: String?)

// M02. Field names mirror the OpenAPI contract. Decoding stays strict.
@Serializable
data class RequirementInput(
    val title: String, val kind: String, val priority: String, val body: String,
    val sourceRef: String?, val criteria: List<String>,
) {
    companion object {
        val kinds = listOf("story", "feature", "requirement")
        val priorities = listOf("low", "medium", "high", "critical")
        val blank = RequirementInput("", "requirement", "medium", "", null, emptyList())
    }
}

@Serializable
data class RequirementSummary(
    val id: String, val code: String, val revision: Int, val title: String, val kind: String,
    val priority: String, val reviewState: String, val updatedAt: String,
)

@Serializable
data class RuleProposal(val comparator: String, val bound: String, val unit: String, val phrase: String)

@Serializable
data class AnalysisClause(
    val ordinal: Int, val source: String, val start: Int, val end: Int, val text: String,
    val mode: String, val proposal: RuleProposal?,
)

@Serializable
data class RuleDecision(
    val id: String, val decision: String, val condition: String?, val comparator: String?,
    val threshold: String?, val unit: String?, val consequence: String?, val reason: String?,
    val reviewerName: String, val decidedAt: String,
)

@Serializable
data class ReviewDecision(
    val outcome: String, val reason: String, val reviewerName: String, val decidedAt: String,
    val contentHash: String, val replacedRevision: Int?,
)

@Serializable
data class Viewer(val author: Boolean, val reviewer: Boolean, val independent: Boolean)

@Serializable
data class FrozenClause(
    val id: String, val lineageId: String, val ordinal: Int, val source: String, val start: Int,
    val end: Int, val textHash: String, val mode: String, val proposal: RuleProposal?,
    val ruleDecision: RuleDecision?,
)

@Serializable
data class RuleDecisionInput(
    val decision: String, val condition: String? = null, val comparator: String? = null,
    val threshold: String? = null, val unit: String? = null, val consequence: String? = null,
    val reason: String? = null,
) {
    companion object { val comparators = listOf("<", "<=", ">", ">=", "=") }
}

@Serializable
data class DecisionInput(val outcome: String, val reason: String)

@Serializable
data class Question(
    val id: String, val ordinal: Int, val clause: Int, val kind: String, val term: String,
    val prompt: String, val required: Boolean, val status: String, val response: String?,
    val sourceRef: String?,
) {
    val blocking get() = required && status != "answered"
}

@Serializable
data class RecordedClarification(val response: String, val sourceRef: String?)

@Serializable
data class Analysis(
    val id: String, val versionId: String, val createdAt: String, val method: String,
    val actors: List<String>, val conditions: List<String>, val inputs: List<String>,
    val expectedBehavior: List<String>, val clauses: List<AnalysisClause>,
    val insufficientSource: Boolean, val clarifications: List<RecordedClarification>,
    val questions: List<Question>,
)

@Serializable
data class RevisionSummary(
    val id: String, val revision: Int, val previousId: String?, val title: String, val kind: String,
    val priority: String, val state: String, val contentHash: String, val createdAt: String,
    val submittedAt: String?,
)

@Serializable
data class Revision(
    val id: String, val revision: Int, val previousId: String?, val title: String, val kind: String,
    val priority: String, val state: String, val contentHash: String, val createdAt: String,
    val submittedAt: String?, val body: String, val sourceRef: String?, val criteria: List<String>,
    val frozenClauses: List<FrozenClause>, val decision: ReviewDecision?,
) {
    fun clauseText(clause: FrozenClause): String {
        val source = if (clause.source == "body") body
            else criteria.getOrNull(clause.source.substringAfter(':').toInt() - 1).orEmpty()
        return source.substring(clause.start.coerceAtMost(source.length), clause.end.coerceAtMost(source.length))
    }

    val input get() = RequirementInput(title, kind, priority, body, sourceRef, criteria)
}

@Serializable
data class Requirement(
    val id: String, val code: String, val projectId: String, val reviewState: String,
    val approvedRevision: Int?, val generationEligible: Boolean, val viewer: Viewer, val head: Revision,
    val analysis: Analysis?, val revisions: List<RevisionSummary>,
) {
    // Submission needs a current analysis and no required question left unanswered.
    val submittable get() = head.state == "draft" && analysis != null && analysis.questions.none { it.blocking }
    val undecidedRules get() = head.frozenClauses.count { it.mode == "formal_candidate" && it.ruleDecision == null }
    val decidable get() = head.state == "submitted" && viewer.independent
}

@Serializable
class EmptyCommand

@Serializable
data class ClarificationInput(val action: String, val response: String? = null, val sourceRef: String? = null)

data class RequirementFilter(
    val query: String? = null, val kind: String? = null, val priority: String? = null, val state: String? = null,
)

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

    @GET("projects/{projectId}/requirements")
    suspend fun requirements(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Query("q") query: String?, @Query("kind") kind: String?, @Query("priority") priority: String?,
        @Query("state") state: String?, @Query("cursor") cursor: String?,
    ): Response<Page<RequirementSummary>>

    @POST("projects/{projectId}/requirements")
    suspend fun createRequirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Body body: RequirementInput,
    ): Response<Requirement>

    @GET("projects/{projectId}/requirements/{requirementId}")
    suspend fun requirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("requirementId") requirementId: String,
    ): Response<Requirement>

    @POST("projects/{projectId}/requirements/{requirementId}/versions")
    suspend fun reviseRequirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("requirementId") requirementId: String, @Header("Idempotency-Key") key: String,
        @Header("If-Match") tag: String, @Body body: RequirementInput,
    ): Response<Requirement>

    @POST("projects/{projectId}/requirement-versions/{versionId}/analyses")
    suspend fun analyzeRequirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("versionId") versionId: String, @Header("Idempotency-Key") key: String,
        @Body body: EmptyCommand,
    ): Response<Requirement>

    @POST("projects/{projectId}/requirement-questions/{questionId}/clarifications")
    suspend fun clarifyRequirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("questionId") questionId: String, @Header("Idempotency-Key") key: String,
        @Header("If-Match") tag: String?, @Body body: ClarificationInput,
    ): Response<Requirement>

    @POST("projects/{projectId}/requirement-clauses/{clauseId}/rule-decisions")
    suspend fun decideRule(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("clauseId") clauseId: String, @Header("Idempotency-Key") key: String,
        @Body body: RuleDecisionInput,
    ): Response<Requirement>

    @POST("projects/{projectId}/requirement-versions/{versionId}/decisions")
    suspend fun decideRequirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("versionId") versionId: String, @Header("Idempotency-Key") key: String,
        @Header("If-Match") tag: String, @Body body: DecisionInput,
    ): Response<Requirement>

    @POST("projects/{projectId}/requirement-versions/{versionId}/submissions")
    suspend fun submitRequirement(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("versionId") versionId: String, @Header("Idempotency-Key") key: String,
        @Header("If-Match") tag: String, @Body body: EmptyCommand,
    ): Response<Requirement>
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

    suspend fun requirements(id: String, filter: RequirementFilter, cursor: String?) =
        api.requirements(auth, id, filter.query, filter.kind, filter.priority, filter.state, cursor).read()

    private fun Version<Requirement>.inProject(id: String, requirementId: String? = null) = also {
        if (it.value.projectId != id || (requirementId != null && it.value.id != requirementId)) throw ApiError(403)
    }

    suspend fun requirement(id: String, requirementId: String) =
        api.requirement(auth, id, requirementId).versioned().inProject(id, requirementId)

    suspend fun saveRequirement(id: String, requirementId: String?, intent: WriteIntent, value: RequirementInput) =
        (if (requirementId == null) api.createRequirement(auth, id, intent.key, value)
        else api.reviseRequirement(auth, id, requirementId, intent.key, checkNotNull(intent.tag), value))
            .versioned().inProject(id, requirementId)

    suspend fun requirementCommand(id: String, requirementId: String, intent: WriteIntent) =
        when (val command = intent.payload) {
            is RequirementCommand.Analyze -> api.analyzeRequirement(auth, id, command.versionId, intent.key, EmptyCommand())
            is RequirementCommand.Clarify ->
                api.clarifyRequirement(auth, id, command.questionId, intent.key, intent.tag, command.input)
            is RequirementCommand.Submit ->
                api.submitRequirement(auth, id, command.versionId, intent.key, checkNotNull(intent.tag), EmptyCommand())
            is RequirementCommand.Rule -> api.decideRule(auth, id, command.clauseId, intent.key, command.input)
            is RequirementCommand.Decide ->
                api.decideRequirement(auth, id, command.versionId, intent.key, checkNotNull(intent.tag), command.input)
            else -> throw IllegalArgumentException("Not a requirement command")
        }.versioned().inProject(id, requirementId)
}

sealed interface RequirementCommand {
    data class Analyze(val versionId: String) : RequirementCommand
    data class Clarify(val questionId: String, val input: ClarificationInput) : RequirementCommand
    data class Submit(val versionId: String) : RequirementCommand
    data class Rule(val clauseId: String, val input: RuleDecisionInput) : RequirementCommand
    data class Decide(val versionId: String, val input: DecisionInput) : RequirementCommand
}

data class Filter(val text: String = "", val newest: Boolean = true) {
    val query get() = text.trim().ifEmpty { null }
    val order get() = if (newest) "-created_at" else "created_at"
}
