package com.qualivern.app

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import kotlinx.serialization.Serializable

// FR-M07.01 to FR-M07.05. Runs bind exact approved revisions to one tester. Blocked, skipped and
// unrecorded steps never count as passed. Status receipts exclude raw files and text.

@Serializable
data class RunPerson(val membershipId: String, val displayName: String?)

@Serializable
data class TesterList(val items: List<RunPerson>)

@Serializable
data class LibraryItem(
    val caseId: String, val caseCode: String, val requirementCode: String, val caseVersionId: String,
    val revision: Int, val title: String, val category: String, val priority: String?, val openRuns: Int,
)

@Serializable
data class LibraryPage(val items: List<LibraryItem>, val nextCursor: String?, val total: Int)

@Serializable
data class RunSummary(
    val id: String, val code: String, val state: String, val outcome: String?, val assignee: RunPerson,
    val caseCount: Int, val baselineId: String, val createdAt: String, val finishedAt: String?,
)

@Serializable
data class RunTotals(
    val steps: Int, val passed: Int, val failed: Int, val blocked: Int, val skipped: Int, val unrecorded: Int,
)

@Serializable
data class StepAttempt(
    val id: String, val attempt: Int, val status: String, val expected: String, val actual: String?,
    val reason: String?, val recordedBy: String?, val createdAt: String, val receipt: String? = null,
)

@Serializable
data class RunStep(
    val stepId: String, val ordinal: Int, val action: String, val testData: List<DataItem>, val expected: String,
    val attempts: List<StepAttempt>, val result: StepAttempt?, val defect: DefectLink?,
)

@Serializable
data class RunCase(
    val runCaseId: String, val caseId: String, val caseCode: String, val caseVersionId: String, val revision: Int,
    val title: String, val preconditions: String?, val approved: Boolean, val steps: List<RunStep>,
)

@Serializable
data class RunBaseline(val id: String, val sequence: Int, val current: Boolean)

@Serializable
data class RunUnresolved(val caseCode: String, val runCaseId: String, val stepId: String, val step: Int, val status: String)

@Serializable
data class RunOutcomeSummary(val totals: RunTotals, val unresolved: List<RunUnresolved>)

@Serializable
data class RunViewer(val canRecord: Boolean, val canReassign: Boolean, val canReport: Boolean)

@Serializable
data class Run(
    val id: String, val code: String, val channel: String, val state: String, val outcome: String?,
    val baseline: RunBaseline, val requestedBy: RunPerson, val assignee: RunPerson, val createdAt: String,
    val finishedAt: String?, val totals: RunTotals, val summary: RunOutcomeSummary?, val viewer: RunViewer,
    val cases: List<RunCase>, val evidence: String, val scope: RunScopeLink?, val sourceAttempt: String? = null,
)

@Serializable
data class RunScopeLink(val id: String, val code: String)

@Serializable
data class ManualRunInput(val assigneeId: String, val caseVersionIds: List<String>, val scopeId: String? = null)

@Serializable
data class RunAssignmentInput(val assigneeId: String)

@Serializable
data class StepResultInput(val runCaseId: String, val stepId: String, val status: String, val actual: String?, val reason: String?) {
    // Passed and failed need an actual result. Blocked and skipped need a reason instead.
    val valid get() = status in stepStatuses &&
        (if (status in listOf("passed", "failed")) actual.validNote() && reason == null else reason.validNote() && actual == null)
}

@Serializable
class RunCompletionInput

@Serializable data class ReceiptInput(val resultId: String, val status: String)

sealed interface RunCommand {
    data class Attach(val runId: String, val input: ReceiptInput) : RunCommand
    data class Create(val input: ManualRunInput) : RunCommand
    data class Reassign(val runId: String, val input: RunAssignmentInput) : RunCommand
    data class Record(val runId: String, val input: StepResultInput) : RunCommand
    data class Complete(val runId: String) : RunCommand
}

val stepStatuses = listOf("passed", "failed", "blocked", "skipped")
private fun String?.validNote() = this != null && isNotBlank() && length <= 4000
private val name = { person: RunPerson -> person.displayName ?: "Former member" }
internal fun String.runStateText() = when (this) { "assigned" -> "Assigned"; "in_progress" -> "In progress"; else -> "Finished" }
internal fun String.outcomeText() = when (this) { "passed" -> "Passed"; "failed" -> "Failed"; else -> "Incomplete" }
private fun String.statusText() = replaceFirstChar { it.uppercase() }
private fun label(state: String, outcome: String?) = outcome?.outcomeText() ?: state.runStateText()

internal fun LazyListScope.runList(state: WorkspaceState, model: WorkspaceModel) {
    if (state.tester) item { LibraryPanel(state, model) }
    else item { Secondary("Only members with the tester role can assign or record runs.") }
    val runs = state.runs ?: return
    if (runs.items.isEmpty()) item { Secondary("No runs yet. A tester assigns runs from the approved library.") }
    items(runs.items, key = { it.id }) { run ->
        Entry("${run.code} • ${label(run.state, run.outcome)}",
            "${run.caseCount} case(s) • ${name(run.assignee)}", state.mayEdit) { model.openRun(run.id) }
    }
}

@Composable
private fun LibraryPanel(state: WorkspaceState, model: WorkspaceModel) {
    val library = state.library ?: return
    val chosen = remember(library) { mutableStateListOf<String>() }
    var assignee by remember(library) { mutableStateOf<String?>(null) }
    val enabled = state.mayEdit && !state.offline
    Panel("Approved library") {
        Secondary("Only case revisions approved on the current baseline appear here.")
        if (library.items.isEmpty()) Text("No approved case revisions yet.")
        library.items.forEach { item ->
            val selected = item.caseVersionId in chosen
            Option("${item.caseCode} • ${item.title} (revision ${item.revision})" +
                if (item.openRuns > 0) " • in ${item.openRuns} open run(s)" else "", selected, enabled) {
                if (selected) chosen.remove(item.caseVersionId) else chosen.add(item.caseVersionId)
            }
        }
        Text("Tester", style = MaterialTheme.typography.titleSmall)
        Column(Modifier.selectableGroup()) {
            state.testers.forEach { person ->
                Option(name(person), assignee == person.membershipId, enabled) { assignee = person.membershipId }
            }
        }
        val input = assignee?.let { ManualRunInput(it, chosen.toList()) }
        Action("Assign run (${chosen.size})", enabled && input != null && chosen.isNotEmpty(),
            { input?.let { model.runCommand(RunCommand.Create(it)) } })
    }
}

@Composable
internal fun RunDetails(state: WorkspaceState, model: WorkspaceModel) {
    val current = state.run ?: return
    val run = current.value
    Panel(run.code) {
        run.sourceAttempt?.let { Secondary("Reproduce the failure from attempt $it. Record only what you observe.") }
        Text("${label(run.state, run.outcome)} • assigned to ${name(run.assignee)} by ${name(run.requestedBy)} " +
            "on baseline ${run.baseline.sequence}")
        if (!run.baseline.current && run.state != "completed")
            Secondary("A newer baseline replaced this run's baseline. Steps can no longer be recorded.")
        with(run.totals) {
            Secondary("$steps steps • $passed passed • $failed failed • $blocked blocked • $skipped skipped • $unrecorded unrecorded")
        }
        run.summary?.unresolved?.takeIf { it.isNotEmpty() }?.let { unresolved ->
            Text("Unresolved steps", style = MaterialTheme.typography.titleSmall)
            unresolved.forEach { Secondary("${it.caseCode} step ${it.step}: ${it.status.statusText()}") }
        }
        run.scope?.let { scope -> Entry("Regression run for ${scope.code}", "Open the scope", state.mayEdit) { model.openScope(scope.id) } }
        Secondary("Status receipts omit free text and expire after 24 hours. Raw files are disabled.")
    }
    if (run.viewer.canReassign) ReassignPanel(state, model, run)
    run.cases.forEach { entry ->
        Panel("${entry.caseCode} • ${entry.title}") {
            Secondary("Revision ${entry.revision}" + if (!entry.approved) " • no longer the approved revision" else "")
            entry.preconditions?.let { Text("Preconditions: $it") }
            entry.steps.forEach { step ->
                Text("Step ${step.ordinal}. ${step.action}", style = MaterialTheme.typography.titleSmall)
                if (step.testData.isNotEmpty()) Secondary(step.testData.joinToString { "${it.name} = ${it.value}" })
                Text("Expected: ${step.expected}")
                val result = step.result
                Secondary(if (result == null) "Not recorded" else "${result.status.statusText()}: " +
                    (result.actual ?: result.reason.orEmpty()) +
                    if (step.attempts.size > 1) " (attempt ${result.attempt} of ${step.attempts.size})" else "")
                step.defect?.let { link ->
                    Entry("Defect ${link.code}", link.state.defectStateText(), state.mayEdit) { model.openDefect(link.id) }
                }
                if (result?.receipt != null) Secondary(result.receipt)
                else if (result != null && run.viewer.canRecord && run.evidence == "status_receipt")
                    Action("Attach redacted status", state.mayEdit && !state.offline, {
                        model.runCommand(RunCommand.Attach(run.id, ReceiptInput(result.id, result.status)))
                    }, secondary = true)
                if (step.defect == null && run.viewer.canReport && state.tester && result?.status == "failed")
                    Action("Report defect", state.mayEdit && !state.offline,
                        { model.defectCommand(DefectCommand.Draft(DefectDraftInput(result.id))) }, secondary = true)
                if (run.viewer.canRecord) RecordStep(state, model, run.id, entry.runCaseId, step)
            }
        }
    }
    if (run.viewer.canRecord) Panel("Finish run") {
        Secondary(with(run.totals) {
            when {
                failed > 0 -> "A failed step fails the run."
                blocked + skipped + unrecorded > 0 -> "Blocked, skipped or unrecorded steps make the run incomplete, never passed."
                else -> "Every step passed."
            }
        })
        Action("Finish run", state.mayEdit && !state.offline && !state.conflict, { model.runCommand(RunCommand.Complete(run.id)) })
    }
}

@Composable
private fun RecordStep(state: WorkspaceState, model: WorkspaceModel, runId: String, runCaseId: String, step: RunStep) {
    var status by remember(step.stepId, step.attempts.size) { mutableStateOf<String?>(null) }
    var note by remember(step.stepId, step.attempts.size) { mutableStateOf("") }
    val enabled = state.mayEdit && !state.offline
    Column(Modifier.selectableGroup()) {
        stepStatuses.forEach { choice -> Option(choice.statusText(), status == choice, enabled) { status = choice } }
    }
    val chosen = status ?: return
    val executed = chosen in listOf("passed", "failed")
    ReviewField(if (executed) "Actual result" else "Reason", note, enabled) { note = it }
    val text = note.trim()
    val input = StepResultInput(runCaseId, step.stepId, chosen, text.takeIf { executed }, text.takeIf { !executed })
    Action(if (step.result == null) "Save step ${step.ordinal}" else "Correct step ${step.ordinal}", enabled && input.valid,
        { model.runCommand(RunCommand.Record(runId, input)) }, secondary = true)
}

@Composable
private fun ReassignPanel(state: WorkspaceState, model: WorkspaceModel, run: Run) {
    var assignee by remember(run.id) { mutableStateOf<String?>(null) }
    val enabled = state.mayEdit && !state.offline && !state.conflict
    Panel("Reassign") {
        Secondary("A run can move to another tester until its first step is recorded.")
        Column(Modifier.selectableGroup()) {
            state.testers.filter { it.membershipId != run.assignee.membershipId }.forEach { person ->
                Option(name(person), assignee == person.membershipId, enabled) { assignee = person.membershipId }
            }
        }
        Action("Reassign run", enabled && assignee != null,
            { assignee?.let { model.runCommand(RunCommand.Reassign(run.id, RunAssignmentInput(it))) } }, secondary = true)
    }
}
