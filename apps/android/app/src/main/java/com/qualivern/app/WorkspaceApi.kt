package com.qualivern.app

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject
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
                setOf("member"), setOf("member", "author"), setOf("member", "independent_reviewer"),
                setOf("member", "tester"), setOf("member", "operator"), setOf("member", "integrator"))
}

@Serializable
data class GrantChange(val roles: List<String>, val state: String) {
    companion object {
        val member = GrantChange(listOf("member"), "active")
        val author = GrantChange(listOf("member", "author"), "active")
        // D2: authors cannot approve, so the reviewer grant never includes author.
        val reviewer = GrantChange(listOf("member", "independent_reviewer"), "active")
        // D2 (22 December 2026): authors and reviewers cannot test, so the tester grant stands alone.
        val tester = GrantChange(listOf("member", "tester"), "active")
        val integrator = GrantChange(listOf("member", "integrator"), "active")
        val operator = GrantChange(listOf("member", "operator"), "active")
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
    val reviewerName: String, val decidedAt: String, val otherwise: String? = null,
) {
    val description get() = "$condition $comparator $threshold $unit, then $consequence" +
        (otherwise?.let { ". Otherwise $it" } ?: "")
}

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
    val reason: String? = null, val otherwise: String? = null,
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
    // Present only when one revision is read on its own.
    val analysis: Analysis? = null,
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

// M03 rule-based generation. Model suggestions stay disabled until D3.
@Serializable
data class GenerationInput(
    val requirementId: String, val versionId: String, val categories: List<String>, val steps: Map<String, String>,
) {
    companion object { val categories = listOf("functional", "negative", "boundary", "edge") }
}

@Serializable
data class CaseSummary(
    val id: String, val code: String, val requirementCode: String, val revision: Int, val category: String,
    val origin: String, val title: String, val priority: String?, val archived: Boolean, val updatedAt: String,
)

@Serializable
data class GenerationSkip(val category: String?, val clauseId: String?, val reason: String, val caseCode: String? = null)

@Serializable
data class Generation(
    val id: String, val projectId: String, val requirementId: String, val requirementCode: String,
    val versionId: String, val revision: Int, val baselineId: String, val route: String, val method: String,
    val categories: List<String>, val steps: Map<String, String>, val createdAt: String,
    val cases: List<CaseSummary>, val coverage: Map<String, Int>, val skipped: List<GenerationSkip>,
)

@Serializable
data class DataItem(val name: String, val value: String)

@Serializable
data class CaseSource(val clauseId: String, val kind: String, val start: Int, val end: Int, val text: String)

@Serializable
data class CaseAssertion(
    val expected: String, val input: JsonObject?, val predicate: JsonObject?, val sources: List<CaseSource>,
)

@Serializable
data class CaseStep(val ordinal: Int, val action: String, val testData: List<DataItem>, val assertion: CaseAssertion)

@Serializable
data class CaseRevisionSummary(
    val id: String, val revision: Int, val previousId: String?, val origin: String, val category: String,
    val title: String, val priority: String?, val contentHash: String, val sourceRevision: Int,
    val sourceVersionId: String, val createdAt: String,
)

@Serializable
data class CaseRevision(
    val id: String, val revision: Int, val previousId: String?, val origin: String, val category: String,
    val title: String, val priority: String?, val contentHash: String, val sourceRevision: Int,
    val sourceVersionId: String, val createdAt: String, val preconditions: String?, val steps: List<CaseStep>,
)

@Serializable
data class CaseGeneration(val id: String, val route: String, val method: String, val createdAt: String)

@Serializable
data class TestCase(
    val id: String, val code: String, val projectId: String, val requirementId: String,
    val requirementCode: String, val archivedAt: String?, val reviewState: String,
    val approvedSourceRevision: Int? = null,
    val generation: CaseGeneration, val head: CaseRevision, val revisions: List<CaseRevisionSummary>,
    val latestValidation: Validation? = null, val reviews: List<CaseReview> = emptyList(),
) {
    val input get() = CaseInput(head.title, head.priority, head.preconditions, head.steps.map { step ->
        CaseStepInput(step.action, step.testData, step.assertion.expected,
            step.assertion.sources.map { it.clauseId }.distinct())
    })
}

@Serializable
data class CaseStepInput(
    val action: String, val testData: List<DataItem>, val expected: String, val sourceClauseIds: List<String>,
    val claim: Claim? = null,
)

@Serializable
data class CaseInput(val title: String, val priority: String?, val preconditions: String?, val steps: List<CaseStepInput>) {
    // Mirrors the API's trimming so an unchanged draft is not reported as dirty.
    fun normalized() = copy(title = title.trim(), preconditions = preconditions?.trim()?.ifEmpty { null },
        steps = steps.map { it.copy(action = it.action.trim(), expected = it.expected.trim()) })
}

data class CaseFilter(val category: String? = null, val archived: Boolean = false, val approvedOnly: Boolean = false)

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

    @GET("projects/{projectId}/requirements/{requirementId}/versions/{revision}")
    suspend fun requirementVersion(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("requirementId") requirementId: String, @Path("revision") revision: Int,
    ): Response<Revision>

    @POST("projects/{projectId}/generations")
    suspend fun generate(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Body body: GenerationInput,
    ): Response<Generation>

    @GET("projects/{projectId}/cases")
    suspend fun cases(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Query("category") category: String?, @Query("archived") archived: Boolean?,
        @Query("approvedOnly") approvedOnly: Boolean?,
        @Query("sort") sort: String, @Query("cursor") cursor: String?,
    ): Response<Page<CaseSummary>>

    @GET("projects/{projectId}/cases/{caseId}")
    suspend fun testCase(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("caseId") caseId: String,
    ): Response<TestCase>

    @POST("projects/{projectId}/cases/{caseId}/versions")
    suspend fun reviseCase(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("caseId") caseId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: CaseInput,
    ): Response<TestCase>

    @POST("projects/{projectId}/cases/{caseId}/archives")
    suspend fun archiveCase(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("caseId") caseId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: EmptyCommand,
    ): Response<TestCase>

    @POST("projects/{projectId}/cases/{caseId}/validations")
    suspend fun validateCase(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("caseId") caseId: String,
        @Header("Idempotency-Key") key: String, @Body body: ValidationInput,
    ): Response<Validation>

    @GET("projects/{projectId}/cases/{caseId}/validations")
    suspend fun validations(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("caseId") caseId: String,
    ): Response<ValidationList>

    @GET("projects/{projectId}/validations/{validationId}")
    suspend fun validation(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("validationId") validationId: String,
    ): Response<Validation>

    @GET("projects/{projectId}/baselines/{baselineId}/impact")
    suspend fun baselineImpact(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("baselineId") baselineId: String,
    ): Response<BaselineImpact>

    @GET("projects/{projectId}/impact/{impactId}")
    suspend fun impact(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("impactId") impactId: String,
    ): Response<Impact>

    @POST("projects/{projectId}/impact/{impactId}/reconciliations")
    suspend fun reconcileImpact(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("impactId") impactId: String,
        @Header("Idempotency-Key") key: String, @Body body: ReconciliationInput,
    ): Response<Impact>

    @POST("projects/{projectId}/cases/{caseId}/rebases")
    suspend fun rebaseCase(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("caseId") caseId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: RebaseInput,
    ): Response<TestCase>

    @GET("projects/{projectId}/manual-library")
    suspend fun manualLibrary(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Query("sort") order: String,
    ): Response<LibraryPage>

    @GET("projects/{projectId}/testers")
    suspend fun testers(@Header("Authorization") auth: String, @Path("projectId") id: String): Response<TesterList>

    @GET("projects/{projectId}/runs")
    suspend fun runs(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Query("sort") order: String,
        @Query("cursor") cursor: String?,
    ): Response<Page<RunSummary>>

    @GET("projects/{projectId}/runs/{runId}")
    suspend fun run(@Header("Authorization") auth: String, @Path("projectId") id: String, @Path("runId") runId: String): Response<Run>

    @POST("projects/{projectId}/manual-runs")
    suspend fun createRun(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Body body: ManualRunInput,
    ): Response<Run>

    @PUT("projects/{projectId}/runs/{runId}/assignment")
    suspend fun reassignRun(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("runId") runId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: RunAssignmentInput,
    ): Response<Run>

    @POST("projects/{projectId}/runs/{runId}/step-results")
    suspend fun recordStep(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("runId") runId: String,
        @Header("Idempotency-Key") key: String, @Body body: StepResultInput,
    ): Response<Run>

    @POST("projects/{projectId}/runs/{runId}/completions")
    suspend fun completeRun(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("runId") runId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: RunCompletionInput,
    ): Response<Run>

    @GET("projects/{projectId}/defects")
    suspend fun defects(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Query("sort") order: String,
        @Query("cursor") cursor: String?,
    ): Response<DefectPage>

    @GET("projects/{projectId}/defects/{defectId}")
    suspend fun defect(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("defectId") defectId: String,
    ): Response<Defect>

    @POST("projects/{projectId}/defects")
    suspend fun draftDefect(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Body body: DefectDraftInput,
    ): Response<Defect>

    @PUT("projects/{projectId}/defects/{defectId}")
    suspend fun editDefect(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("defectId") defectId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: DefectInput,
    ): Response<Defect>

    @POST("projects/{projectId}/defects/{defectId}/confirmations")
    suspend fun confirmDefect(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("defectId") defectId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: DefectDecisionInput,
    ): Response<Defect>

    @POST("projects/{projectId}/defects/{defectId}/withdrawals")
    suspend fun withdrawDefect(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("defectId") defectId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: DefectDecisionInput,
    ): Response<Defect>

    @GET("projects/{projectId}/regression-candidates")
    suspend fun regressionCandidates(@Header("Authorization") auth: String, @Path("projectId") id: String): Response<RegressionCandidates>

    @GET("projects/{projectId}/regression-scopes")
    suspend fun regressionScopes(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Query("sort") order: String,
        @Query("cursor") cursor: String?,
    ): Response<Page<ScopeSummary>>

    @GET("projects/{projectId}/regression-scopes/{scopeId}")
    suspend fun regressionScope(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("scopeId") scopeId: String,
    ): Response<RegressionScope>

    @POST("projects/{projectId}/regression-scopes")
    suspend fun freezeScope(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Body body: ScopeInput,
    ): Response<RegressionScope>

    @POST("projects/{projectId}/report-previews/{reportId}/exports")
    suspend fun exportSummary(@Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("reportId") reportId: String, @Body body: RunCompletionInput): Response<LocalSummary>

    @GET("projects/{projectId}/report-previews")
    suspend fun reports(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Query("sort") order: String,
        @Query("cursor") cursor: String?,
    ): Response<Page<ReportSummary>>

    @GET("projects/{projectId}/report-previews/{reportId}")
    suspend fun report(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("reportId") reportId: String,
    ): Response<ReportPreview>

    @POST("projects/{projectId}/report-previews")
    suspend fun freezeReport(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Body body: ReportInput,
    ): Response<ReportPreview>

    @POST("projects/{projectId}/runs/{runId}/artifacts")
    suspend fun attach(@Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("runId") run: String, @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String,
        @Body body: ReceiptInput): Response<Run>

    @GET("projects/{projectId}/execution")
    suspend fun board(@Header("Authorization") auth: String, @Path("projectId") id: String): Response<JobBoard>

    @POST("projects/{projectId}/execution")
    suspend fun execute(@Header("Authorization") auth: String, @Path("projectId") id: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String?,
        @Body body: JobInput): Response<JobReceipt>

    @GET("projects/{projectId}/execution/pictures/{pictureId}")
    suspend fun picture(@Header("Authorization") auth: String, @Path("projectId") id: String,
        @Path("pictureId") picture: String): Response<JobPicture>

    @GET("projects/{projectId}/readiness")
    suspend fun readiness(@Header("Authorization") auth: String, @Path("projectId") id: String,
        @Query("baselineId") baselineId: String?): Response<Readiness>

    @GET("projects/{projectId}/trace")
    suspend fun trace(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Query("baselineId") baselineId: String?, @Query("state") state: String?,
    ): Response<Trace>

    @GET("projects/{projectId}/reviews")
    suspend fun reviews(
        @Header("Authorization") auth: String, @Path("projectId") id: String,
        @Query("outcome") outcome: String?, @Query("cursor") cursor: String?,
    ): Response<ReviewQueue>

    @GET("projects/{projectId}/reviews/{reviewId}")
    suspend fun review(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("reviewId") reviewId: String,
    ): Response<CaseReviewDetail>

    @POST("projects/{projectId}/validations/{validationId}/submissions")
    suspend fun submitReview(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("validationId") validationId: String,
        @Header("Idempotency-Key") key: String, @Body body: ValidationInput,
    ): Response<CaseReviewDetail>

    @POST("projects/{projectId}/reviews/{reviewId}/assessments")
    suspend fun assess(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("reviewId") reviewId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: AssessmentInput,
    ): Response<CaseReviewDetail>

    @POST("projects/{projectId}/reviews/{reviewId}/decisions")
    suspend fun decideCase(
        @Header("Authorization") auth: String, @Path("projectId") id: String, @Path("reviewId") reviewId: String,
        @Header("Idempotency-Key") key: String, @Header("If-Match") tag: String, @Body body: CaseDecisionInput,
    ): Response<CaseReviewDetail>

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

    suspend fun requirementVersion(id: String, requirementId: String, revision: Int) =
        api.requirementVersion(auth, id, requirementId, revision).read()

    suspend fun generate(id: String, intent: WriteIntent, value: GenerationInput) =
        api.generate(auth, id, intent.key, value).read().also { if (it.projectId != id) throw ApiError(403) }

    suspend fun cases(id: String, filter: CaseFilter, cursor: String?) =
        api.cases(auth, id, filter.category, filter.archived.takeIf { it }, filter.approvedOnly.takeIf { it },
            "-created_at", cursor).read()

    private fun Version<TestCase>.caseIn(id: String, caseId: String) = also {
        if (it.value.projectId != id || it.value.id != caseId) throw ApiError(403)
    }

    suspend fun testCase(id: String, caseId: String) = api.testCase(auth, id, caseId).versioned().caseIn(id, caseId)

    suspend fun saveCase(id: String, caseId: String, intent: WriteIntent, value: CaseInput) =
        api.reviseCase(auth, id, caseId, intent.key, checkNotNull(intent.tag), value).versioned().caseIn(id, caseId)

    suspend fun archiveCase(id: String, caseId: String, intent: WriteIntent) =
        api.archiveCase(auth, id, caseId, intent.key, checkNotNull(intent.tag), EmptyCommand()).versioned().caseIn(id, caseId)

    suspend fun validateCase(id: String, caseId: String, intent: WriteIntent, value: ValidationInput) =
        api.validateCase(auth, id, caseId, intent.key, value).read().also {
            if (it.caseId != caseId || it.caseVersionId != value.caseVersionId) throw ApiError(403)
            it.requireDetail()
        }

    suspend fun validations(id: String, caseId: String) =
        api.validations(auth, id, caseId).read().items.also { items ->
            if (items.any { it.caseId != caseId }) throw ApiError(403)
        }

    suspend fun validation(id: String, caseId: String, validationId: String) =
        api.validation(auth, id, validationId).read().also {
            if (it.caseId != caseId || it.id != validationId) throw ApiError(403)
            it.requireDetail()
        }

    suspend fun reviews(id: String, outcome: String?, cursor: String?) = api.reviews(auth, id, outcome, cursor).read()
    suspend fun trace(id: String, filter: TraceFilter) = api.trace(auth, id, filter.baselineId, filter.state).read()
    suspend fun baselineImpact(id: String, baselineId: String) = api.baselineImpact(auth, id, baselineId).read().also {
        if (it.baseline.id != baselineId) throw ApiError(403)
    }
    suspend fun impact(id: String, impactId: String) = api.impact(auth, id, impactId).read().also {
        if (it.id != impactId) throw ApiError(403)
    }
    suspend fun reconcileImpact(id: String, command: ImpactCommand, intent: WriteIntent) =
        api.reconcileImpact(auth, id, command.impactId, intent.key, command.input).read().also {
            if (it.id != command.impactId) throw ApiError(403)
        }
    suspend fun manualLibrary(id: String) = api.manualLibrary(auth, id, "created_at").read()
    suspend fun testers(id: String) = api.testers(auth, id).read().items
    suspend fun runs(id: String, cursor: String?) = api.runs(auth, id, "-created_at", cursor).read()
    private fun Version<Run>.runIn(runId: String?) = also { if (runId != null && it.value.id != runId) throw ApiError(403) }
    suspend fun run(id: String, runId: String) = api.run(auth, id, runId).versioned().runIn(runId)
    suspend fun runCommand(id: String, intent: WriteIntent, command: RunCommand) = when (command) {
        is RunCommand.Create -> api.createRun(auth, id, intent.key, command.input).versioned().also { saved ->
            if (saved.value.assignee.membershipId != command.input.assigneeId || saved.value.scope?.id != command.input.scopeId ||
                saved.value.cases.map { it.caseVersionId }.toSet() != command.input.caseVersionIds.toSet()) throw ApiError(502)
        }
        is RunCommand.Reassign -> api.reassignRun(auth, id, command.runId, intent.key, checkNotNull(intent.tag),
            command.input).versioned().runIn(command.runId)
        is RunCommand.Attach -> api.attach(auth, id, command.runId, intent.key, checkNotNull(intent.tag),
            command.input).versioned().runIn(command.runId)
        is RunCommand.Record -> api.recordStep(auth, id, command.runId, intent.key, command.input).versioned().runIn(command.runId)
        is RunCommand.Complete -> api.completeRun(auth, id, command.runId, intent.key, checkNotNull(intent.tag),
            RunCompletionInput()).versioned().runIn(command.runId)
    }
    suspend fun exportSummary(id: String, reportId: String) =
        api.exportSummary(auth, id, reportId, RunCompletionInput()).read()

    suspend fun reports(id: String, cursor: String?) = api.reports(auth, id, "-created_at", cursor).read()
    suspend fun report(id: String, reportId: String) = api.report(auth, id, reportId).versioned().also {
        if (it.value.id != reportId || !it.value.protected) throw ApiError(502)
    }
    suspend fun freezeReport(id: String, intent: WriteIntent, value: ReportInput) =
        api.freezeReport(auth, id, intent.key, value).versioned().also { saved ->
            // The snapshot must describe the template and baseline that were asked for.
            if (saved.value.template != value.template || !saved.value.protected ||
                (value.baselineId != null && saved.value.baseline.id != value.baselineId)) throw ApiError(502)
        }
    suspend fun board(id: String) = api.board(auth, id).read().also {
        if (it.projectId != id) throw ApiError(403)
    }
    suspend fun execute(id: String, intent: WriteIntent, body: JobInput) =
        api.execute(auth, id, intent.key, intent.tag, body).read()
    suspend fun picture(id: String, picture: String) = api.picture(auth, id, picture).read()
    suspend fun readiness(id: String, baselineId: String?) = api.readiness(auth, id, baselineId).read().also {
        if (!it.withheld || (baselineId != null && it.baseline?.id != baselineId)) throw ApiError(502)
    }
    suspend fun regressionCandidates(id: String) = api.regressionCandidates(auth, id).read()
    suspend fun regressionScopes(id: String, cursor: String?) = api.regressionScopes(auth, id, "-created_at", cursor).read()
    suspend fun regressionScope(id: String, scopeId: String) = api.regressionScope(auth, id, scopeId).versioned().also {
        if (it.value.id != scopeId) throw ApiError(403)
    }
    suspend fun freezeScope(id: String, intent: WriteIntent, value: ScopeInput) =
        api.freezeScope(auth, id, intent.key, value).versioned().also { saved ->
            // The frozen list must be exactly what the reviewer chose.
            val sent = (value.included.map { it.caseVersionId to "included" } + value.excluded.map { it.caseVersionId to "excluded" }).toSet()
            if (saved.value.items.map { it.caseVersionId to it.decision }.toSet() != sent) throw ApiError(502)
        }
    suspend fun defects(id: String, cursor: String?) = api.defects(auth, id, "-created_at", cursor).read()
    private fun Version<Defect>.defectIn(defectId: String?) =
        also { if (defectId != null && it.value.id != defectId) throw ApiError(403) }
    suspend fun defect(id: String, defectId: String) = api.defect(auth, id, defectId).versioned().defectIn(defectId)
    suspend fun defectCommand(id: String, intent: WriteIntent, command: DefectCommand) = when (command) {
        is DefectCommand.Draft -> api.draftDefect(auth, id, intent.key, command.input).versioned().also {
            if (it.value.source.stepResultId != command.input.stepResultId) throw ApiError(502)
        }
        is DefectCommand.Edit -> api.editDefect(auth, id, command.defectId, intent.key, checkNotNull(intent.tag),
            command.input).versioned().defectIn(command.defectId)
        is DefectCommand.Confirm -> api.confirmDefect(auth, id, command.defectId, intent.key, checkNotNull(intent.tag),
            DefectDecisionInput()).versioned().defectIn(command.defectId)
        is DefectCommand.Withdraw -> api.withdrawDefect(auth, id, command.defectId, intent.key, checkNotNull(intent.tag),
            DefectDecisionInput()).versioned().defectIn(command.defectId)
    }
    suspend fun rebaseCase(id: String, caseId: String, intent: WriteIntent, value: RebaseInput) =
        api.rebaseCase(auth, id, caseId, intent.key, checkNotNull(intent.tag), value).versioned().caseIn(id, caseId)

    private fun Response<CaseReviewDetail>.snapshot(reviewId: String?) = versioned().also {
        val review = it.value.review
        val proposed = it.value.proposed
        val validation = it.value.validation
        if ((reviewId != null && review.id != reviewId) || review.caseVersionId != proposed.id ||
            review.contentHash != proposed.contentHash || validation.id != review.validationId ||
            validation.caseId != review.caseId || validation.caseVersionId != proposed.id ||
            validation.baselineId != review.baselineId || validation.outcome != review.validationOutcome) throw ApiError(502)
        validation.requireDetail()
    }

    suspend fun review(id: String, reviewId: String) = api.review(auth, id, reviewId).snapshot(reviewId)

    suspend fun reviewCommand(id: String, intent: WriteIntent, command: ReviewCommand) = when (command) {
        is ReviewCommand.Submit -> api.submitReview(auth, id, command.validationId, intent.key,
            ValidationInput(command.caseVersionId)).snapshot(null).also {
            if (it.value.review.validationId != command.validationId ||
                it.value.review.caseVersionId != command.caseVersionId) throw ApiError(502)
        }
        is ReviewCommand.Assess -> api.assess(auth, id, command.reviewId, intent.key,
            checkNotNull(intent.tag), command.input).snapshot(command.reviewId)
        is ReviewCommand.Decide -> api.decideCase(auth, id, command.reviewId, intent.key,
            checkNotNull(intent.tag), command.input).snapshot(command.reviewId)
    }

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
