package com.qualivern.app

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import java.time.Instant
import javax.net.ssl.SSLException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

enum class Screen(val title: String) {
    Projects("Projects"), Create("Create project"), Dashboard("Dashboard"),
    Settings("Project settings"), Members("Project members"), Access("Member access"),
    Appearance("Appearance"), Account("Sign-in methods"),
    Requirements("Requirements"), Requirement("Requirement"), RequirementEdit("Edit requirement"),
    Cases("Test cases"), Case("Test case"), CaseEdit("Edit test case"),
    Reviews("Case reviews"), Review("Case review"),
    Trace("Traceability"), BaselineImpact("Baseline impact"), Impact("Impact comparison"),
    Runs("Manual runs"), Run("Manual run"), Defects("Defects"), Defect("Defect"),
    Regression("Regression"), Scope("Regression scope"), Readiness("Release readiness"), Execution("Execution"), Reports("Reports"), Report("Report preview"),
}

val Screen.caseArea get() = this in setOf(Screen.Cases, Screen.Case, Screen.CaseEdit)

val Screen.requirementArea get() = this in setOf(Screen.Requirements, Screen.Requirement, Screen.RequirementEdit)

data class WorkspaceState(
    val session: Session? = null,
    val screen: Screen = Screen.Projects,
    val busy: Boolean = false,
    val lastRead: Instant? = null,
    val offline: Boolean = false,
    val error: String? = null,
    val field: String? = null,
    val notice: String? = null,
    val filter: Filter = Filter(),
    val projects: Page<Project>? = null,
    val projectId: String? = null,
    val project: Project? = null,
    val dashboard: Dashboard? = null,
    val settings: Version<Settings>? = null,
    val details: Settings = Settings("", null),
    val policy: String? = null,
    val memberFilter: Filter = Filter(),
    val members: Page<Membership>? = null,
    val memberId: String? = null,
    val member: Version<Membership>? = null,
    val access: GrantChange? = null,
    val appearance: Version<Appearance>? = null,
    val saved: Appearance = Appearance(),
    val preview: Appearance = Appearance(),
    val returnTo: Screen = Screen.Projects,
    val conflict: Boolean = false,
    val uncertain: Boolean = false,
    val providers: Providers? = null,
    val linked: Providers? = null,
    val provider: Provider? = null,
    val launchUrl: String? = null,
    val awaitingCode: Boolean = false,
    val requirementFilter: RequirementFilter = RequirementFilter(),
    val requirements: Page<RequirementSummary>? = null,
    val requirementId: String? = null,
    val requirement: Version<Requirement>? = null,
    val draft: RequirementInput = RequirementInput.blank,
    // The approved revision when the head is a later draft. Generation reads only this source.
    val approvedSource: Revision? = null,
    val generation: Generation? = null,
    val caseFilter: CaseFilter = CaseFilter(),
    val cases: Page<CaseSummary>? = null,
    val caseId: String? = null,
    val testCase: Version<TestCase>? = null,
    val caseDraft: CaseInput? = null,
    val validation: Validation? = null,
    val attempts: List<Validation>? = null,
    val reviewFilter: String? = null,
    val queue: ReviewQueue? = null,
    val reviewId: String? = null,
    val review: Version<CaseReviewDetail>? = null,
    val fromQueue: Boolean = false,
    val traceFilter: TraceFilter = TraceFilter(),
    val trace: Trace? = null,
    val baselineId: String? = null,
    val baselineImpact: BaselineImpact? = null,
    val impactId: String? = null,
    val impact: Impact? = null,
    val impactClauses: List<ImpactClause> = emptyList(),
    val library: LibraryPage? = null,
    val testers: List<RunPerson> = emptyList(),
    val runs: Page<RunSummary>? = null,
    val runId: String? = null,
    val run: Version<Run>? = null,
    val defects: DefectPage? = null,
    val defectId: String? = null,
    val defect: Version<Defect>? = null,
    val candidates: RegressionCandidates? = null,
    val scopes: Page<ScopeSummary>? = null,
    val scopeId: String? = null,
    val scope: Version<RegressionScope>? = null,
    val readiness: Readiness? = null,
    val readinessBaseline: String? = null,
    val board: JobBoard? = null,
    val picture: Pair<String, JobPicture>? = null,
    val reports: Page<ReportSummary>? = null,
    val reportBaselines: List<TraceBaseline> = emptyList(),
    val reportId: String? = null,
    val report: Version<ReportPreview>? = null,
) {
    // D2: authors and reviewers cannot test, so the tester role is never combined with either.
    val tester get() = project?.roles?.contains("tester") == true
    val author get() = project?.roles?.contains("author") == true
    val reviewer get() = !author && project?.roles?.contains("independent_reviewer") == true
    val canSubmitReview get() = screen == Screen.Case && author && mayEdit && !offline &&
        testCase?.value?.let { case ->
            case.archivedAt == null && case.reviewState == "draft" && validation != null &&
                validation.id == case.latestValidation?.id && validation.current && validation.caseVersionId == case.head.id &&
                validation.outcome in listOf("clear", "held") && validation.findings?.none { it.reasonCode == "stale_source" } == true
        } == true
    val canReview get() = screen == Screen.Review && reviewer && mayEdit && !offline && !conflict &&
        review?.value?.let { it.canReview && it.review.current && it.review.state == "awaiting_review" } == true
    val canValidate get() = screen == Screen.Case && author && mayEdit && !offline &&
        testCase?.value?.let { it.archivedAt == null && it.latestValidation?.current != true } == true
    val dirty: Boolean get() = when (screen) {
        Screen.Create -> details.name.isNotEmpty() || !details.description.isNullOrEmpty()
        Screen.Settings -> settings != null && settings.value != details
        Screen.Appearance -> preview != saved
        Screen.Access -> member != null && access != member.value.grant
        Screen.RequirementEdit -> draft.normalized() != (requirement?.value?.head?.input ?: RequirementInput.blank)
        Screen.CaseEdit -> testCase != null && caseDraft?.normalized() != testCase.value.input
        else -> false
    }
    val mayEdit get() = !busy && !uncertain
    val maySave get() = mayEdit && !conflict && !offline && dirty
}

val Membership.grant get() = GrantChange(roles.sortedBy { it != "member" }, state)

// Mirrors the API's trimming so an unchanged draft is not reported as dirty.
fun RequirementInput.normalized() = copy(
    title = title.trim(), body = body.trim(), sourceRef = sourceRef?.trim()?.ifEmpty { null },
    criteria = criteria.map(String::trim).filter(String::isNotEmpty),
)

private val conflictMessages = mapOf(
    "no_change" to "Nothing changed. Edit the text before saving a new revision.",
    "analysis_required" to "Analyze this revision before submitting it.",
    "clarification_required" to "Answer every required question before submitting.",
    "revision_not_current" to "A newer revision exists. Refresh before continuing.",
    "analysis_not_current" to "The text changed after this analysis. Analyze again.",
    "revision_submitted" to "This revision is already submitted.",
    "question_answered" to "This question is already answered.",
    "question_deferred" to "This question is already deferred.",
    "revision_not_submitted" to "This revision is not awaiting review.",
    "rule_decided" to "This clause already has a rule decision.",
    "rule_decisions_required" to "Decide every proposed rule before approving.",
    "source_not_approved" to "This revision is no longer approved. Refresh before generating.",
    "case_archived" to "This test case is archived.",
    "case_version_not_current" to "A newer case revision exists. Refresh before validating.",
    "validation_not_current" to "Refresh and validate the current case before submitting.",
    "validation_blocked" to "Correct the blockers and validate a new revision.",
    "already_submitted" to "This snapshot was already submitted. Refresh to open its review.",
    "review_closed" to "This review closed or became historical. Refresh to see its history.",
    "approval_held" to "This review needs a corrected revision before approval.",
    "reconciliation_required" to "A cited clause changed. An independent reviewer must reconcile it before rebasing.",
    "source_removed" to "A step has no remaining source in the approved revision. Edit or archive the case instead.",
    "source_current" to "This case already cites the approved revision.",
    "already_reconciled" to "This comparison is already reconciled. Refresh to see the mapping.",
    "mapping_not_required" to "This comparison needed no mapping.",
    "baseline_superseded" to "A newer baseline replaced this one. Reconcile on the current baseline.",
    "run_started" to "This run has started. It can no longer be reassigned.",
    "run_completed" to "This run is finished. Its results are read-only.",
    "case_not_approved" to "A chosen revision is no longer approved. Refresh the library.",
    "defect_exists" to "A defect already cites this failure. Refresh the run.",
    "defect_closed" to "This defect is no longer a draft. It is read-only.",
    "source_changed" to "A later attempt replaced this failure. Record the failure again before reporting it.",
    "defect_incomplete" to "Set severity and priority before confirming.",
    "selection_incomplete" to "Include or exclude every affected case.",
    "scope_invalidated" to "A newer baseline replaced this scope.",
    "scope_mismatch" to "The run must list exactly the scope's included cases.",
)
private fun String?.searchText() = this?.trim()?.takeIf { it.isNotEmpty() }

class WorkspaceModel(
    private val repository: WorkspaceRepository,
    private val cache: AppearanceCache,
) : ViewModel() {
    private val mutable = MutableStateFlow(WorkspaceState())
    val state = mutable.asStateFlow()
    private var ui: WorkspaceState
        get() = mutable.value
        set(value) { mutable.value = value }
    private var request: Job? = null
    private var expiry: Job? = null
    private var pending: WriteIntent? = null
    private var attempt: BrowserAttempt? = null

    private fun session(session: Session) {
        val expiresAt = Instant.parse(session.expiresAt)
        if (session.userId != (ui.session?.userId ?: session.userId) || !expiresAt.isAfter(Instant.now())) {
            throw ApiError(401)
        }
        ui = ui.copy(session = session)
        expiry?.cancel()
        expiry = viewModelScope.launch {
            delay((expiresAt.toEpochMilli() - System.currentTimeMillis()).coerceAtLeast(1))
            expire()
        }
    }

    private fun expire() {
        request?.cancel()
        expiry?.cancel()
        repository.clear()
        pending = null
        attempt = null
        ui = WorkspaceState(error = "Your session has expired. Sign in again.")
    }

    override fun onCleared() {
        attempt = null
        repository.clear()
    }

    fun signOut() {
        request?.cancel()
        expiry?.cancel()
        pending = null
        attempt = null
        ui = WorkspaceState(busy = true)
        request = viewModelScope.launch {
            val revoked = try { repository.logout() }
                catch (e: CancellationException) { throw e }
                catch (_: Exception) { false }
            repository.clear()
            ui = if (revoked) WorkspaceState(notice = "Signed out.")
            else WorkspaceState(error = "Signed out on this device. Server revocation is unconfirmed until the session expires.")
        }
    }

    // Serialize UI operations. An uncertain write can only be retried with its original
    // path, input, actor session, precondition and operation key.
    private fun runRequest(block: suspend () -> Unit) {
        if (ui.busy) return
        ui = ui.copy(busy = true, error = null, field = null, notice = null)
        request = viewModelScope.launch {
            try {
                block()
                ui = ui.copy(lastRead = Instant.now(), offline = false)
            } catch (e: CancellationException) {
                throw e
            } catch (e: ApiError) {
                handleError(e)
            } catch (_: SSLException) {
                connectionError("Secure connection failed. Check the local certificate and device clock.")
            } catch (_: IOException) {
                connectionError("Offline or server unreachable. Check your connection.")
            } catch (_: Exception) {
                connectionError("Unable to verify the server response.")
            }
            ui = ui.copy(busy = false)
        }
    }

    private fun connectionError(message: String) {
        ui = ui.copy(error = message, offline = true, uncertain = pending != null)
    }

    private suspend fun handleError(e: ApiError) {
        if (e.status >= 500) return connectionError("Service unavailable. Try again later.")
        pending = null
        ui = ui.copy(uncertain = false, offline = false)
        when (e.status) {
            401 -> if (ui.session != null) expire() else ui = ui.copy(error = "Could not sign in. Check your details.")
            403, 404 -> {
                val lost = ui.projectId != null || ui.screen == Screen.Create
                ui = if (lost) projectListState().copy(projects = null, error = "Access changed or this project is unavailable. Refresh projects.")
                else ui.copy(error = "You do not have access to this action.")
            }
            412, 428 -> {
                ui = ui.copy(conflict = true)
                try {
                    loadScreen()
                    ui = ui.copy(error = "A newer version was saved. Compare before saving again.")
                } catch (cancel: CancellationException) { throw cancel }
                catch (failure: ApiError) {
                    if (failure.status in listOf(401, 403, 404)) handleError(failure)
                    else connectionError("Could not retrieve the new version. Refresh before saving.")
                } catch (_: Exception) { connectionError("Could not retrieve the new version. Refresh before saving.") }
            }
            409 -> ui = ui.copy(error = conflictMessages[e.code]
                ?: "The request conflicts with the current state. Refresh and review before retrying.")
            400, 422 -> ui = ui.copy(
                error = when (e.pointer) {
                    "/name" -> "Check the project name."
                    "/description" -> "Check the project description."
                    "/email" -> "Enter a valid email address."
                    "/governancePolicyId" -> "Choose an available review policy."
                    "/title" -> "Enter a requirement title."
                    "/body" -> "Enter the requirement text."
                    "/response" -> "Enter a clarification before answering."
                    "/threshold" -> if (e.code == "threshold_not_in_source")
                        "The threshold and unit must appear in this clause or a recorded answer about it."
                        else "Enter a numeric threshold."
                    "/condition", "/comparator", "/unit", "/consequence" -> "Complete every rule field before confirming."
                    "/reason" -> "Enter a reason for the decision."
                    "/steps" -> if (e.code == "step_without_rule") "A step size was given for a clause without a confirmed rule."
                        else "Check every step: it needs an action, an expected result and a source."
                    else -> "Check your input or refresh the current list."
                },
                field = e.pointer,
            )
            429 -> ui = ui.copy(error = "Too many requests. Wait before trying again.")
            else -> ui = ui.copy(error = "The server declined this request.")
        }
    }

    fun login(email: String, password: String) = runRequest {
        finishLogin(repository.login(email.trim(), password))
    }

    private suspend fun finishLogin(current: Session) {
        session(current)
        ui = ui.copy(saved = cache.read(current.userId) ?: Appearance())
        readAppearance(false)
        loadScreen()
    }

    fun providers() {
        val notice = ui.notice
        val error = ui.error
        runRequest {
            try {
                ui = ui.copy(providers = repository.providers(), error = error, notice = notice)
                if (ui.session != null) ui = ui.copy(linked = repository.linked())
            } catch (e: IOException) {
                if (error == null) throw e
                ui = ui.copy(error = error)
            }
        }
    }

    fun choose(provider: Provider) {
        if (ui.busy || ui.providers?.get(provider) != true) return
        if (ui.session != null && ui.linked?.get(provider) != false) return
        ui = ui.copy(provider = provider, error = null, notice = null)
        if (ui.session == null) startBrowser(null)
    }

    fun startBrowser(password: String?) {
        val provider = ui.provider ?: return
        val link = ui.session != null
        if (link && password.isNullOrEmpty()) return
        runRequest {
            try {
                val pending = repository.start(provider, link, password)
                attempt = pending
                ui = ui.copy(launchUrl = pending.url, awaitingCode = true)
            } catch (e: ApiError) {
                if (e.status == 401 && e.code != "invalid_credentials") throw e
                cancelBrowser(when (e.status) {
                    401 -> "Could not confirm your password."
                    409 -> "This account already has a link for that provider."
                    429 -> "Too many requests. Wait before trying again."
                    else -> "Could not start ${provider.label} authorization. Check service availability."
                })
            } catch (e: IOException) {
                cancelBrowser("Secure connection failed. Check your connection before retrying.")
            }
        }
    }

    fun browserOpened() { ui = ui.copy(launchUrl = null) }

    fun cancelBrowser(message: String? = null) {
        attempt = null
        ui = ui.copy(provider = null, launchUrl = null, awaitingCode = false, error = message)
    }

    fun completeBrowser(code: String) {
        val current = attempt ?: return
        runRequest {
            val signedIn = try {
                repository.complete(current, code.trim())
            } catch (e: ApiError) {
                cancelBrowser(when (e.status) {
                    409 -> "This identity cannot be linked. Check your sign-in methods."
                    429 -> "Too many requests. Wait before trying again."
                    else -> "Authorization failed or expired. Use a linked account or sign in with your password."
                })
                if (e.status == 401 && current.link && e.code == "invalid_session") expire()
                return@runRequest
            } catch (e: IOException) {
                cancelBrowser("Could not confirm authorization. Check your account before retrying.")
                return@runRequest
            }
            cancelBrowser()
            if (signedIn != null) finishLogin(signedIn)
            else {
                ui = ui.copy(notice = "${current.provider.label} linked.", linked = null)
                ui = ui.copy(linked = repository.linked())
            }
        }
    }

    private suspend fun readAppearance(compare: Boolean) {
        val incoming = repository.appearance()
        val editing = compare && (ui.dirty || ui.conflict)
        ui = ui.copy(
            appearance = incoming, saved = incoming.value,
            preview = if (editing) ui.preview else incoming.value,
            conflict = compare && (ui.conflict || (editing && ui.appearance?.tag != incoming.tag)),
        )
        cache.store(checkNotNull(ui.session).userId, incoming.value)
    }

    fun resume() {
        val current = ui.session ?: return
        if (!Instant.parse(current.expiresAt).isAfter(Instant.now())) return expire()
        if (!ui.uncertain && ui.provider == null) refresh()
    }

    fun refresh() = runRequest {
        session(repository.session())
        if (ui.screen != Screen.Appearance) readAppearance(false)
        loadScreen()
    }

    private suspend fun loadScreen() {
        when (ui.screen) {
            Screen.Projects -> ui = ui.copy(projects = repository.projects(ui.filter, null))
            Screen.Account -> {
                ui = ui.copy(providers = repository.providers())
                ui = ui.copy(linked = repository.linked())
            }
            Screen.Appearance -> readAppearance(true)
            Screen.Create -> {
                val current = checkNotNull(ui.session)
                if (!current.creationAllowed) throw ApiError(403)
                if (ui.policy !in current.governancePolicyIds) ui = ui.copy(policy = current.governancePolicyIds.first())
            }
            else -> {
                val id = checkNotNull(ui.projectId)
                val project = repository.project(id)
                if (!project.administrator && ui.screen in listOf(Screen.Members, Screen.Access)) throw ApiError(403)
                if ("author" !in project.roles && ui.screen in listOf(Screen.RequirementEdit, Screen.CaseEdit)) throw ApiError(403)
                val editing = ui.dirty || ui.conflict
                ui = ui.copy(project = project)
                when (ui.screen) {
                    Screen.Dashboard -> ui = ui.copy(dashboard = repository.dashboard(id))
                    Screen.Settings -> {
                        val incoming = repository.settings(id)
                        ui = ui.copy(
                            details = if (editing && project.administrator) ui.details else incoming.value,
                            conflict = project.administrator && (ui.conflict || (editing && incoming.tag != ui.settings?.tag)),
                            settings = incoming,
                        )
                    }
                    Screen.Members -> ui = ui.copy(members = repository.members(id, ui.memberFilter, null))
                    Screen.Access -> {
                        val incoming = repository.member(id, checkNotNull(ui.memberId))
                        if (!incoming.value.editableBy(project, checkNotNull(ui.session).userId)) throw ApiError(403)
                        ui = ui.copy(
                            access = if (editing) ui.access else incoming.value.grant,
                            conflict = ui.conflict || (editing && incoming.tag != ui.member?.tag),
                            member = incoming,
                        )
                    }
                    Screen.Requirements ->
                        ui = ui.copy(requirements = repository.requirements(id, ui.requirementFilter, null))
                    Screen.Requirement -> {
                        val incoming = repository.requirement(id, checkNotNull(ui.requirementId))
                        val approved = incoming.value.approvedRevision
                        ui = ui.copy(requirement = incoming, approvedSource =
                            if (approved != null && approved != incoming.value.head.revision)
                                repository.requirementVersion(id, incoming.value.id, approved) else null)
                    }
                    Screen.Reviews -> ui = ui.copy(queue = repository.reviews(id, ui.reviewFilter, null))
                    Screen.Trace -> ui = ui.copy(trace = repository.trace(id, ui.traceFilter))
                    Screen.BaselineImpact -> ui = ui.copy(baselineImpact = repository.baselineImpact(id, checkNotNull(ui.baselineId)))
                    Screen.Impact -> loadImpact(id)
                    Screen.Runs -> {
                        val tester = "tester" in project.roles
                        ui = ui.copy(library = if (tester) repository.manualLibrary(id) else null,
                            testers = if (tester) repository.testers(id) else emptyList(), runs = repository.runs(id, null))
                    }
                    Screen.Readiness -> ui = ui.copy(readiness = repository.readiness(id, ui.readinessBaseline))
                    Screen.Execution -> ui = ui.copy(board = repository.board(id), picture = null)
                    Screen.Reports -> ui = ui.copy(reports = repository.reports(id, null),
                        reportBaselines = repository.trace(id, TraceFilter()).baselines)
                    Screen.Report -> ui = ui.copy(report = repository.report(id, checkNotNull(ui.reportId)))
                    Screen.Regression -> ui = ui.copy(candidates = repository.regressionCandidates(id),
                        scopes = repository.regressionScopes(id, null))
                    Screen.Scope -> {
                        val incoming = repository.regressionScope(id, checkNotNull(ui.scopeId))
                        ui = ui.copy(scope = incoming, testers = if (incoming.value.viewer.canRun) repository.testers(id) else emptyList())
                    }
                    Screen.Defects -> ui = ui.copy(defects = repository.defects(id, null))
                    Screen.Defect -> ui = ui.copy(defect = repository.defect(id, checkNotNull(ui.defectId)), conflict = false)
                    Screen.Run -> {
                        val incoming = repository.run(id, checkNotNull(ui.runId))
                        ui = ui.copy(run = incoming, conflict = false, testers =
                            if (incoming.value.viewer.canReassign) repository.testers(id) else emptyList())
                    }
                    Screen.Review -> ui = ui.copy(review = repository.review(id, checkNotNull(ui.reviewId)), conflict = false)
                    Screen.Cases -> ui = ui.copy(cases = repository.cases(id, ui.caseFilter, null))
                    Screen.Case -> showCase(repository.testCase(id, checkNotNull(ui.caseId)))
                    Screen.CaseEdit -> {
                        val incoming = repository.testCase(id, checkNotNull(ui.caseId))
                        ui = ui.copy(
                            caseDraft = if (editing && ui.caseDraft != null) ui.caseDraft else incoming.value.input,
                            conflict = ui.conflict || (editing && incoming.tag != ui.testCase?.tag),
                            testCase = incoming,
                        )
                    }
                    Screen.RequirementEdit -> ui.requirementId?.let { requirementId ->
                        val incoming = repository.requirement(id, requirementId)
                        ui = ui.copy(
                            draft = if (editing) ui.draft else incoming.value.head.input,
                            conflict = ui.conflict || (editing && incoming.tag != ui.requirement?.tag),
                            requirement = incoming,
                        )
                    }
                    else -> Unit
                }
            }
        }
    }

    private fun projectListState() = WorkspaceState(
        session = ui.session, appearance = ui.appearance, saved = ui.saved, preview = ui.saved,
        projects = ui.projects, filter = ui.filter, lastRead = ui.lastRead, offline = ui.offline,
    )

    private fun go(next: WorkspaceState) {
        if (ui.busy) return
        pending = null
        ui = next.copy(conflict = false, uncertain = false)
        runRequest { loadScreen() }
    }

    fun projects() = go(projectListState())
    fun account() = go(projectListState().copy(screen = Screen.Account))
    fun create() {
        val current = ui.session?.takeIf { it.creationAllowed } ?: return
        go(projectListState().copy(screen = Screen.Create, policy = current.governancePolicyIds.first()))
    }
    fun open(id: String) = go(projectListState().copy(screen = Screen.Dashboard, projectId = id))
    fun settings() = go(ui.copy(screen = Screen.Settings, settings = null, details = Settings("", null)))
    fun members() = go(ui.copy(screen = Screen.Members, memberId = null, access = null, member = null))
    fun access(id: String) = go(ui.copy(screen = Screen.Access, memberId = id, access = null, member = null))
    fun appearance() = go(ui.copy(screen = Screen.Appearance, returnTo = ui.screen, preview = ui.saved))
    fun requirements() = go(ui.copy(screen = Screen.Requirements, requirements = null, requirementId = null, requirement = null))
    fun openRequirement(id: String) = go(ui.copy(screen = Screen.Requirement, requirementId = id, requirement = null,
        approvedSource = null, generation = null))
    fun cases() = go(ui.copy(screen = Screen.Cases, cases = null, caseId = null, testCase = null,
        validation = null, attempts = null))
    fun openCase(id: String) = go(ui.copy(screen = Screen.Case, caseId = id, testCase = null,
        validation = null, attempts = null))

    fun trace(filter: TraceFilter = TraceFilter()) = go(ui.copy(screen = Screen.Trace, traceFilter = filter, trace = null))
    fun runs() = go(ui.copy(screen = Screen.Runs, runs = null, library = null, runId = null, run = null))
    fun openRun(id: String) = go(ui.copy(screen = Screen.Run, runId = id, run = null))
    fun readiness() = showReadiness(null)
    fun showReadiness(baseline: String?) = go(ui.copy(screen = Screen.Readiness, readiness = null, readinessBaseline = baseline))
    fun evidence(link: String, baseline: String?) {
        when (link) {
            "execution" -> execution()
            "trace" -> trace(TraceFilter(baseline))
            "impact" -> if (baseline != null) baselineImpact(baseline) else trace()
            "runs" -> runs()
            "defects" -> defects()
            "regression" -> regression()
            "readiness" -> showReadiness(baseline)
        }
    }
    fun execution() = go(ui.copy(screen = Screen.Execution, board = null, picture = null))
    fun execute(body: JobInput, tag: String? = null) {
        if (!ui.mayEdit || ui.offline) return
        send(WriteIntent(body, "projects/${ui.projectId}/execution", tag))
    }
    fun picture(id: String) = runRequest {
        ui = ui.copy(picture = id to repository.picture(checkNotNull(ui.projectId), id))
    }
    fun reports() = go(ui.copy(screen = Screen.Reports, reports = null, reportId = null, report = null))
    fun openReport(id: String) = go(ui.copy(screen = Screen.Report, reportId = id, report = null))
    fun exportSummary(directory: java.io.File) = runRequest {
        val report = checkNotNull(ui.report).value
        val summary = repository.exportSummary(checkNotNull(ui.projectId), report.id)
        if (summary.code != report.code || summary.digest != report.contentHash ||
            summary.format != "qualivern-summary-v1") throw ApiError(502)
        val file = java.io.File.createTempFile("summary-", ".json", directory)
        file.writeText(kotlinx.serialization.json.Json.encodeToString(LocalSummary.serializer(), summary))
        ui = ui.copy(notice = "Saved in private app cache as " + file.name)
    }
    fun freezeReport(input: ReportInput) {
        if (ui.busy || ui.uncertain || ui.offline || input.template !in reportTemplates) return
        send(WriteIntent(input, "projects/${ui.projectId}/report-previews", null))
    }
    fun openReportLink(link: String) {
        if ('/' !in link) { evidence(link, ui.report?.value?.baseline?.id); return }
        val (kind, id) = link.split('/', limit = 2).takeIf { it.size == 2 } ?: return
        when (kind) { "runs" -> openRun(id); "defects" -> openDefect(id); "cases" -> openCase(id) }
    }
    fun regression() = go(ui.copy(screen = Screen.Regression, candidates = null, scopes = null, scopeId = null, scope = null))
    fun openScope(id: String) = go(ui.copy(screen = Screen.Scope, scopeId = id, scope = null))
    fun freezeScope(input: ScopeInput) {
        if (ui.busy || ui.uncertain || ui.offline || ui.candidates?.viewer?.canSelect != true || !input.valid) return
        send(WriteIntent(input, "projects/${ui.projectId}/regression-scopes", null))
    }
    fun defects() = go(ui.copy(screen = Screen.Defects, defects = null, defectId = null, defect = null))
    fun openDefect(id: String) = go(ui.copy(screen = Screen.Defect, defectId = id, defect = null))
    fun defectCommand(command: DefectCommand) {
        if (ui.busy || ui.uncertain || ui.offline) return
        val current = ui.defect
        val allowed = when (command) {
            is DefectCommand.Draft -> ui.tester && ui.run?.value?.viewer?.canReport == true
            is DefectCommand.Edit -> current?.value?.viewer?.canEdit == true && command.input.valid && !ui.conflict
            is DefectCommand.Confirm -> current?.value?.viewer?.canConfirm == true && !ui.conflict
            is DefectCommand.Withdraw -> current?.value?.viewer?.canWithdraw == true && !ui.conflict
        }
        if (!allowed) return
        val path = "projects/${ui.projectId}/" + when (command) {
            is DefectCommand.Draft -> "defects"
            is DefectCommand.Edit -> "defects/${command.defectId}"
            is DefectCommand.Confirm -> "defects/${command.defectId}/confirmations"
            is DefectCommand.Withdraw -> "defects/${command.defectId}/withdrawals"
        }
        send(WriteIntent(command, path, if (command is DefectCommand.Draft) null else current?.tag))
    }
    fun runCommand(command: RunCommand) {
        if (ui.busy || ui.uncertain || ui.offline) return
        val current = ui.run
        val allowed = when (command) {
            is RunCommand.Create -> (ui.tester || ui.scope?.value?.viewer?.canRun == true) && command.input.caseVersionIds.isNotEmpty()
            is RunCommand.Reassign -> current?.value?.viewer?.canReassign == true && !ui.conflict
            is RunCommand.Attach -> current?.value?.viewer?.canRecord == true && !ui.conflict
            is RunCommand.Record -> current?.value?.viewer?.canRecord == true && command.input.valid
            is RunCommand.Complete -> current?.value?.viewer?.canRecord == true && !ui.conflict
        }
        if (!allowed) return
        val path = "projects/${ui.projectId}/" + when (command) {
            is RunCommand.Create -> "manual-runs"
            is RunCommand.Reassign -> "runs/${command.runId}/assignment"
            is RunCommand.Attach -> "runs/${command.runId}/artifacts"
            is RunCommand.Record -> "runs/${command.runId}/step-results"
            is RunCommand.Complete -> "runs/${command.runId}/completions"
        }
        val tag = if (command is RunCommand.Attach || command is RunCommand.Reassign || command is RunCommand.Complete) current?.tag else null
        send(WriteIntent(command, path, tag))
    }
    fun baselineImpact(id: String) = go(ui.copy(screen = Screen.BaselineImpact, baselineId = id, baselineImpact = null))
    fun openImpact(id: String) = go(ui.copy(screen = Screen.Impact, impactId = id, impact = null, impactClauses = emptyList()))
    fun reconcile(command: ImpactCommand) {
        val current = ui.impact ?: return
        if (ui.busy || ui.uncertain || ui.offline || !current.canReconcile || !command.input.validFor(current)) return
        send(WriteIntent(command, "projects/${ui.projectId}/impact/${command.impactId}/reconciliations", null))
    }
    fun rebaseCase() {
        val current = ui.testCase ?: return
        val approved = current.value.approvedSourceRevision ?: return
        if (ui.busy || ui.uncertain || ui.offline || !ui.author || current.value.archivedAt != null ||
            approved == current.value.head.sourceRevision) return
        send(WriteIntent(RebaseInput(current.value.head.id), "projects/${ui.projectId}/cases/${current.value.id}/rebases",
            current.tag))
    }

    private suspend fun loadImpact(projectId: String) {
        val detail = repository.impact(projectId, checkNotNull(ui.impactId))
        // Reviewers choose among the new revision's clauses, from the same baseline comparison.
        val clauses = if (detail.canReconcile) repository.baselineImpact(projectId, detail.baselineId).requirements
            .firstOrNull { it.requirementId == detail.requirementId }?.clauses.orEmpty() else emptyList()
        ui = ui.copy(impact = detail, impactClauses = clauses, baselineId = ui.baselineId ?: detail.baselineId)
    }

    fun reviews(outcome: String? = null) {
        if (ui.reviewer) go(ui.copy(screen = Screen.Reviews, queue = null, reviewFilter = outcome, reviewId = null, review = null))
    }

    fun openReview(id: String) = go(ui.copy(screen = Screen.Review, reviewId = id, review = null,
        fromQueue = ui.screen == Screen.Reviews))

    fun submitReview() {
        val validation = ui.validation ?: return
        if (!ui.canSubmitReview) return
        send(WriteIntent(ReviewCommand.Submit(validation.id, validation.caseVersionId),
            "projects/${ui.projectId}/validations/${validation.id}/submissions", null))
    }

    fun assess(input: AssessmentInput) {
        val current = ui.review ?: return
        if (!ui.canReview || !input.valid || current.value.remaining.none { it.ordinal == input.findingOrdinal }) return
        val id = current.value.review.id
        send(WriteIntent(ReviewCommand.Assess(id, input), "projects/${ui.projectId}/reviews/$id/assessments", current.tag))
    }

    fun decideCase(input: CaseDecisionInput) {
        val current = ui.review ?: return
        if (!ui.canReview || !input.validFor(current.value)) return
        val id = current.value.review.id
        send(WriteIntent(ReviewCommand.Decide(id, input), "projects/${ui.projectId}/reviews/$id/decisions", current.tag))
    }

    private suspend fun showCase(saved: Version<TestCase>) {
        ui = ui.copy(screen = Screen.Case, testCase = saved, caseDraft = null, validation = null, attempts = null)
        saved.value.latestValidation?.let { readValidation(it.id) }
    }

    private suspend fun readValidation(validationId: String) {
        val saved = checkNotNull(ui.testCase)
        val case = saved.value
        val result = repository.validation(case.projectId, case.id, validationId)
        // Selecting an older attempt must never change which revision the author can validate.
        val updated = if (case.latestValidation?.id == result.id) saved.copy(value = case.copy(latestValidation = result))
            else saved
        ui = ui.copy(testCase = updated, validation = result)
    }

    fun selectValidation(validationId: String) {
        if (!ui.mayEdit || ui.screen != Screen.Case || ui.attempts?.any { it.id == validationId } != true) return
        runRequest { readValidation(validationId) }
    }

    fun toggleAttempts() {
        val saved = ui.testCase ?: return
        if (!ui.mayEdit || ui.screen != Screen.Case || saved.value.latestValidation == null) return
        if (ui.attempts != null) {
            ui = ui.copy(attempts = null)
            return
        }
        runRequest {
            val items = repository.validations(saved.value.projectId, saved.value.id)
            val latest = items.firstOrNull()
            if (latest?.current == true && latest.caseVersionId != saved.value.head.id) {
                throw ApiError(409, code = "case_version_not_current")
            }
            val selected = ui.validation?.let { result ->
                items.firstOrNull { it.id == result.id }?.let { result.copy(current = it.current) }
            }
            ui = ui.copy(attempts = items, validation = selected,
                testCase = saved.copy(value = saved.value.copy(latestValidation = latest)))
        }
    }

    fun validateCase() {
        val case = ui.testCase?.value ?: return
        if (!ui.canValidate) return
        send(WriteIntent(ValidationInput(case.head.id), "projects/${case.projectId}/cases/${case.id}/validations", null))
    }
    fun editCase() {
        val current = ui.testCase ?: return
        if (current.value.archivedAt != null) return
        go(ui.copy(screen = Screen.CaseEdit, caseDraft = current.value.input))
    }
    fun filterCases(filter: CaseFilter) = go(ui.copy(caseFilter = filter, cases = null))
    fun editCaseDraft(value: CaseInput) { ui = ui.copy(caseDraft = value, field = null, error = null) }
    fun newRequirement() = go(ui.copy(screen = Screen.RequirementEdit, requirementId = null, requirement = null,
        draft = RequirementInput.blank))
    fun editRequirement() {
        val current = ui.requirement ?: return
        go(ui.copy(screen = Screen.RequirementEdit, draft = current.value.head.input))
    }
    fun filterRequirements(filter: RequirementFilter) = go(ui.copy(requirementFilter = filter, requirements = null))

    fun back() {
        when (ui.screen) {
            Screen.Projects -> Unit
            Screen.Dashboard, Screen.Create, Screen.Account -> projects()
            Screen.Appearance -> go(ui.copy(screen = ui.returnTo, preview = ui.saved))
            Screen.Settings, Screen.Members, Screen.Requirements -> open(checkNotNull(ui.projectId))
            Screen.Access -> members()
            Screen.Requirement -> requirements()
            Screen.Cases, Screen.Reviews, Screen.Trace, Screen.Runs, Screen.Defects, Screen.Regression, Screen.Readiness,
            Screen.Execution, Screen.Reports -> open(checkNotNull(ui.projectId))
            Screen.Report -> reports()
            Screen.Scope -> regression()
            Screen.Defect -> defects()
            Screen.Run -> runs()
            Screen.BaselineImpact -> trace(ui.traceFilter)
            Screen.Impact -> ui.baselineId?.let(::baselineImpact) ?: trace(ui.traceFilter)
            Screen.Review -> if (ui.fromQueue && ui.reviewer) reviews(ui.reviewFilter)
                else (ui.review?.value?.review?.caseId ?: ui.caseId)?.let(::openCase) ?: cases()
            Screen.Case -> cases()
            Screen.CaseEdit -> openCase(checkNotNull(ui.caseId))
            Screen.RequirementEdit -> ui.requirementId?.let(::openRequirement) ?: requirements()
        }
    }

    fun search(filter: Filter) {
        if (ui.screen == Screen.Members) go(ui.copy(memberFilter = filter, members = null))
        else go(projectListState().copy(filter = filter, projects = null))
    }

    fun more() = runRequest {
        if (ui.screen == Screen.Reviews) {
            val current = checkNotNull(ui.queue)
            val page = repository.reviews(checkNotNull(ui.projectId), ui.reviewFilter, checkNotNull(current.nextCursor))
            ui = ui.copy(queue = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Reports) {
            val current = checkNotNull(ui.reports)
            val page = repository.reports(checkNotNull(ui.projectId), checkNotNull(current.nextCursor))
            ui = ui.copy(reports = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Regression) {
            val current = checkNotNull(ui.scopes)
            val page = repository.regressionScopes(checkNotNull(ui.projectId), checkNotNull(current.nextCursor))
            ui = ui.copy(scopes = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Defects) {
            val current = checkNotNull(ui.defects)
            val page = repository.defects(checkNotNull(ui.projectId), checkNotNull(current.nextCursor))
            ui = ui.copy(defects = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Runs) {
            val current = checkNotNull(ui.runs)
            val page = repository.runs(checkNotNull(ui.projectId), checkNotNull(current.nextCursor))
            ui = ui.copy(runs = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Cases) {
            val current = checkNotNull(ui.cases)
            val page = repository.cases(checkNotNull(ui.projectId), ui.caseFilter, checkNotNull(current.nextCursor))
            ui = ui.copy(cases = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Requirements) {
            val current = checkNotNull(ui.requirements)
            val page = repository.requirements(checkNotNull(ui.projectId), ui.requirementFilter, checkNotNull(current.nextCursor))
            ui = ui.copy(requirements = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else if (ui.screen == Screen.Members) {
            val current = checkNotNull(ui.members)
            val page = repository.members(checkNotNull(ui.projectId), ui.memberFilter, checkNotNull(current.nextCursor))
            ui = ui.copy(members = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        } else {
            val current = checkNotNull(ui.projects)
            val page = repository.projects(ui.filter, checkNotNull(current.nextCursor))
            ui = ui.copy(projects = page.copy(items = (current.items + page.items).distinctBy { it.id }))
        }
    }

    fun editDetails(value: Settings) { ui = ui.copy(details = value, field = null, error = null) }
    fun choosePolicy(value: String) { ui = ui.copy(policy = value) }
    fun changeAccess(value: GrantChange) { ui = ui.copy(access = value) }
    fun editDraft(value: RequirementInput) { ui = ui.copy(draft = value, field = null, error = null) }
    fun preview(value: Appearance) { ui = ui.copy(preview = value) }
    fun resolve(keepMine: Boolean) {
        if (!keepMine) {
            when (ui.screen) {
                Screen.Settings -> editDetails(checkNotNull(ui.settings).value)
                Screen.Appearance -> preview(ui.saved)
                Screen.Access -> changeAccess(checkNotNull(ui.member).value.grant)
                Screen.RequirementEdit -> editDraft(ui.requirement?.value?.head?.input ?: RequirementInput.blank)
                Screen.CaseEdit -> editCaseDraft(checkNotNull(ui.testCase).value.input)
                else -> return
            }
        }
        ui = ui.copy(conflict = false, error = null)
    }

    fun save() {
        if (ui.busy || ui.conflict || (!ui.maySave && !ui.uncertain)) return
        val id = ui.projectId
        val fresh = when (ui.screen) {
            Screen.Create -> WriteIntent(
                ProjectInput(ui.details.name.trim(), ui.details.description.searchText(), checkNotNull(ui.policy)), "projects", null,
            )
            Screen.Settings -> WriteIntent(ui.details, "projects/$id/settings", checkNotNull(ui.settings).tag)
            Screen.Access -> WriteIntent(checkNotNull(ui.access), "projects/$id/memberships/${ui.memberId}", checkNotNull(ui.member).tag)
            Screen.Appearance -> WriteIntent(ui.preview, "me/appearance", checkNotNull(ui.appearance).tag)
            Screen.RequirementEdit -> WriteIntent(ui.draft.normalized(), "projects/$id/requirements/${ui.requirementId}",
                ui.requirement?.tag)
            Screen.CaseEdit -> WriteIntent(checkNotNull(ui.caseDraft).normalized(), "projects/$id/cases/${ui.caseId}",
                checkNotNull(ui.testCase).tag)
            // Retrying an unconfirmed requirement command resends it unchanged.
            else -> pending ?: return
        }
        val intent = pending?.also { check(it == fresh) } ?: fresh
        send(intent)
    }

    // Requirement commands change server state without an editable draft.
    private fun command(command: RequirementCommand, tag: String?) {
        val review = command is RequirementCommand.Rule || command is RequirementCommand.Decide
        // Authors run text commands. Only an independent reviewer of this requirement decides.
        if (ui.busy || ui.uncertain || ui.offline) return
        if (if (review) ui.requirement?.value?.decidable != true else !ui.author) return
        val id = ui.projectId ?: return
        send(WriteIntent(command, "projects/$id/requirements/${ui.requirementId}", tag))
    }
    fun analyze() = ui.requirement?.let { command(RequirementCommand.Analyze(it.value.head.id), null) }
    fun submit() = ui.requirement?.takeIf { it.value.submittable }?.let { command(RequirementCommand.Submit(it.value.head.id), it.tag) }
    fun answer(questionId: String, response: String, source: String) {
        if (response.isBlank()) return
        val current = ui.requirement ?: return
        command(RequirementCommand.Clarify(questionId, ClarificationInput("answer", response.trim(),
            source.trim().ifEmpty { null })), current.tag)
    }
    fun decideRule(clauseId: String, input: RuleDecisionInput) = command(RequirementCommand.Rule(clauseId, input), null)
    fun decide(outcome: String, reason: String) {
        val current = ui.requirement ?: return
        if (reason.isBlank() || (outcome == "approve" && current.value.undecidedRules > 0)) return
        command(RequirementCommand.Decide(current.value.head.id, DecisionInput(outcome, reason.trim())), current.tag)
    }
    /** FR-M03.01 and FR-M03.03. Only the approved revision is a source. */
    fun generate(categories: List<String>, steps: Map<String, String>) {
        if (ui.busy || ui.uncertain || ui.offline || !ui.author || categories.isEmpty()) return
        val current = ui.requirement?.value ?: return
        val approved = current.approvedRevision ?: return
        val source = if (approved == current.head.revision) current.head else ui.approvedSource ?: return
        val chosen = steps.mapValues { it.value.trim() }.filterValues { it.isNotEmpty() }
        send(WriteIntent(GenerationInput(current.id, source.id,
            GenerationInput.categories.filter { it in categories }, chosen), "projects/${ui.projectId}/generations", null))
    }
    fun archiveCase() {
        val current = ui.testCase ?: return
        if (ui.busy || ui.uncertain || ui.offline || !ui.author || current.value.archivedAt != null) return
        send(WriteIntent(CaseArchive(current.value.id), "projects/${ui.projectId}/cases/${current.value.id}/archives", current.tag))
    }
    fun defer(questionId: String) = command(RequirementCommand.Clarify(questionId, ClarificationInput("defer")), null)

    private fun send(intent: WriteIntent) {
        val id = ui.projectId
        pending = intent
        runRequest {
            when (val value = intent.payload) {
                is ProjectInput -> {
                    val created = repository.create(intent, value)
                    pending = null
                    ui = projectListState().copy(
                        busy = true, screen = Screen.Dashboard, projectId = created.id, projects = null,
                        notice = "Project created.",
                    )
                    loadScreen()
                }
                is Settings -> {
                    val saved = repository.saveSettings(checkNotNull(id), intent, value)
                    ui = ui.copy(settings = saved, details = saved.value, projects = null, notice = "Project saved.",
                        project = ui.project?.copy(name = saved.value.name, description = saved.value.description))
                }
                is GrantChange -> {
                    val saved = repository.saveMember(checkNotNull(id), checkNotNull(ui.memberId), intent, value)
                    ui = ui.copy(member = saved, access = saved.value.grant, members = null,
                        notice = if (saved.value.state == "revoked") "Access revoked." else "Access updated.")
                }
                is Appearance -> {
                    val saved = repository.saveAppearance(intent, value)
                    ui = ui.copy(appearance = saved, saved = saved.value, preview = saved.value, notice = "Appearance saved.")
                    cache.store(checkNotNull(ui.session).userId, saved.value)
                }
                is RequirementInput -> {
                    val created = ui.requirementId == null
                    val saved = repository.saveRequirement(checkNotNull(id), ui.requirementId, intent, value)
                    ui = ui.copy(screen = Screen.Requirement, requirementId = saved.value.id, requirement = saved,
                        requirements = null, draft = saved.value.head.input,
                        notice = if (created) "Draft revision 1 saved." else "Revision ${saved.value.head.revision} saved.")
                }
                is GenerationInput -> {
                    val result = repository.generate(checkNotNull(id), intent, value)
                    ui = ui.copy(generation = result, cases = null, notice =
                        if (result.cases.isEmpty()) "No new cases were created."
                        else "${result.cases.size} draft case(s) created. Draft cases are not executed or approved.")
                }
                is CaseInput -> {
                    val saved = repository.saveCase(checkNotNull(id), checkNotNull(ui.caseId), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, cases = null, notice = "Revision ${saved.value.head.revision} saved.")
                    showCase(saved)
                }
                is CaseArchive -> {
                    val saved = repository.archiveCase(checkNotNull(id), value.caseId, intent)
                    pending = null
                    ui = ui.copy(uncertain = false, cases = null, notice = "Test case archived. Its history is kept.")
                    showCase(saved)
                }
                is ImpactCommand -> {
                    val saved = repository.reconcileImpact(checkNotNull(id), value, intent)
                    pending = null
                    ui = ui.copy(uncertain = false, impact = saved, baselineImpact = null, trace = null,
                        notice = if (value.input.decision == "map") "Mapping recorded. The case still needs a rebase, " +
                            "fresh validation and fresh review." else "Clarification requested. The item stays held.")
                }
                is JobInput -> {
                    repository.execute(checkNotNull(id), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, notice = "Execution updated.", picture = null)
                    loadScreen()
                }
                is ReportInput -> {
                    val saved = repository.freezeReport(checkNotNull(id), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, screen = Screen.Report, reportId = saved.value.id, report = saved,
                        reports = null, notice = "Preview ${saved.value.code} frozen.")
                }
                is ScopeInput -> {
                    val saved = repository.freezeScope(checkNotNull(id), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, screen = Screen.Scope, scopeId = saved.value.id, scope = saved,
                        candidates = null, scopes = null, notice = "Scope ${saved.value.code} frozen.",
                        testers = if (saved.value.viewer.canRun) repository.testers(checkNotNull(id)) else emptyList())
                }
                is DefectCommand -> {
                    val saved = repository.defectCommand(checkNotNull(id), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, screen = Screen.Defect, defectId = saved.value.id, defect = saved,
                        defects = null, run = null, trace = null, notice = when (value) {
                            is DefectCommand.Draft -> "Defect ${saved.value.code} drafted from the failed step."
                            is DefectCommand.Edit -> "Draft saved."
                            is DefectCommand.Confirm -> "Defect ${saved.value.code} confirmed."
                            is DefectCommand.Withdraw -> "Draft withdrawn. It stays readable as history."
                        })
                }
                is RunCommand -> {
                    val saved = repository.runCommand(checkNotNull(id), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, screen = Screen.Run, runId = saved.value.id, run = saved, runs = null,
                        library = null, trace = null, notice = when (value) {
                            is RunCommand.Create -> "Run ${saved.value.code} assigned to ${saved.value.assignee.displayName ?: "the tester"}."
                            is RunCommand.Reassign -> "Run reassigned. The audit keeps the change."
                            is RunCommand.Attach -> "Redacted status attached."
                            is RunCommand.Record -> "Step result recorded."
                            is RunCommand.Complete -> "Run finished: ${saved.value.outcome?.outcomeText() ?: "Incomplete"}."
                        })
                    if (value is RunCommand.Create || value is RunCommand.Reassign) ui = ui.copy(testers =
                        if (saved.value.viewer.canReassign) repository.testers(checkNotNull(id)) else emptyList())
                }
                is RebaseInput -> {
                    val saved = repository.rebaseCase(checkNotNull(id), checkNotNull(ui.caseId), intent, value)
                    pending = null
                    ui = ui.copy(uncertain = false, cases = null, trace = null,
                        notice = "Rebased. Validate and submit this revision again.")
                    showCase(saved)
                }
                is ValidationInput -> {
                    val saved = checkNotNull(ui.testCase)
                    val result = repository.validateCase(checkNotNull(id), saved.value.id, intent, value)
                    ui = ui.copy(testCase = saved.copy(value = saved.value.copy(latestValidation = result)),
                        validation = result, attempts = null, notice = "Validation complete. ${result.label}.")
                }
                is ReviewCommand -> {
                    val saved = repository.reviewCommand(checkNotNull(id), intent, value)
                    ui = ui.copy(screen = Screen.Review, reviewId = saved.value.review.id, review = saved,
                        fromQueue = value !is ReviewCommand.Submit && ui.fromQueue, caseId = saved.value.review.caseId,
                        queue = null, cases = null, testCase = null, notice = when (value) {
                            is ReviewCommand.Submit -> "Snapshot submitted for independent review."
                            is ReviewCommand.Assess -> "Assessment recorded. The validation evidence is unchanged."
                            is ReviewCommand.Decide -> "Decision recorded."
                        })
                }
                is RequirementCommand -> {
                    val saved = repository.requirementCommand(checkNotNull(id), checkNotNull(ui.requirementId), intent)
                    ui = ui.copy(requirement = saved, requirements = null, notice = when (value) {
                        is RequirementCommand.Analyze -> "Analysis complete."
                        is RequirementCommand.Clarify ->
                            if (value.input.action == "answer") "Answer saved as revision ${saved.value.head.revision}."
                            else "Question deferred. It still blocks submission if required."
                        is RequirementCommand.Submit -> "Revision ${saved.value.head.revision} submitted. Its clauses are frozen."
                        is RequirementCommand.Rule ->
                            if (value.input.decision == "confirmed") "Rule confirmed." else "Clause classified as informal."
                        is RequirementCommand.Decide -> when (value.input.outcome) {
                            "approve" -> "Revision ${saved.value.head.revision} approved and pinned in the baseline."
                            "return" -> "Revision returned to the author."
                            else -> "Revision rejected."
                        }
                    })
                }
            }
            pending = null
            ui = ui.copy(uncertain = false)
        }
    }
}

data class CaseArchive(val caseId: String)
