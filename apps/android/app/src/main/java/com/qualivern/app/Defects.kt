package com.qualivern.app

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import kotlinx.serialization.Serializable

// FR-M09.01, FR-M09.02 and FR-M09.04. A draft always cites one failed step result. Its author edits
// it, then confirms or withdraws it. AI wording waits for D3 and evidence files for D4.

@Serializable
data class DefectLink(val id: String, val code: String, val state: String)

@Serializable
data class DefectSummary(
    val id: String, val code: String, val state: String, val summary: String, val severity: String?,
    val priority: String?, val caseCode: String, val step: Int, val runId: String, val createdAt: String,
)

@Serializable
data class DefectPage(val items: List<DefectSummary>, val nextCursor: String?, val total: Int)

@Serializable
data class DefectSource(
    val runId: String, val runCode: String, val runCaseId: String, val caseId: String, val caseCode: String,
    val caseVersionId: String, val revision: Int, val stepId: String, val step: Int, val stepResultId: String,
    val attempt: Int, val status: String, val actual: String?, val recordedAt: String,
)

@Serializable
data class DefectViewer(val canEdit: Boolean, val canConfirm: Boolean, val canWithdraw: Boolean)

@Serializable
data class Defect(
    val id: String, val code: String, val state: String, val summary: String, val reproduction: String,
    val expected: String, val actual: String, val severity: String?, val priority: String?, val author: RunPerson,
    val confirmedBy: RunPerson?, val confirmedAt: String?, val withdrawnBy: RunPerson?, val withdrawnAt: String?,
    val createdAt: String, val source: DefectSource, val missing: List<String>, val blockers: List<String>,
    val viewer: DefectViewer, val suggestions: String, val evidence: String,
) {
    val input get() = DefectInput(summary, reproduction, expected, actual, severity, priority)
}

@Serializable
data class DefectDraftInput(val stepResultId: String)

@Serializable
data class DefectInput(
    val summary: String, val reproduction: String, val expected: String, val actual: String,
    val severity: String?, val priority: String?,
) {
    val valid get() = summary.isNotBlank() && summary.length <= 200 &&
        listOf(reproduction, expected, actual).all { it.isNotBlank() && it.length <= 4000 } &&
        (severity == null || severity in severities) && (priority == null || priority in priorities)
}

@Serializable
class DefectDecisionInput

sealed interface DefectCommand {
    data class Draft(val input: DefectDraftInput) : DefectCommand
    data class Edit(val defectId: String, val input: DefectInput) : DefectCommand
    data class Confirm(val defectId: String) : DefectCommand
    data class Withdraw(val defectId: String) : DefectCommand
}

val severities = listOf("critical", "major", "minor", "trivial")
val priorities = listOf("low", "medium", "high", "critical")
private fun String.cap() = replaceFirstChar { it.uppercase() }
internal fun String.defectStateText() = when (this) { "draft" -> "Draft"; "confirmed" -> "Confirmed"; else -> "Withdrawn" }
private fun String.blockerText() = when (this) {
    "source_changed" -> "A later attempt replaced this failure. Record the failure again before reporting it."
    else -> "A newer baseline replaced the run's baseline. Retest on the current baseline."
}

internal fun LazyListScope.defectList(state: WorkspaceState, model: WorkspaceModel) {
    val page = state.defects ?: return
    if (page.items.isEmpty()) item { Secondary("No defects. Testers report defects from failed steps in their runs.") }
    items(page.items, key = { it.id }) { defect ->
        Entry("${defect.code} • ${defect.state.defectStateText()}",
            "${defect.summary} • ${defect.caseCode} step ${defect.step}" +
                (defect.severity?.let { " • ${it.cap()}" } ?: ""), state.mayEdit) { model.openDefect(defect.id) }
    }
}

@Composable
internal fun DefectDetails(state: WorkspaceState, model: WorkspaceModel) {
    val current = state.defect ?: return
    val defect = current.value
    Panel("${defect.code} • ${defect.state.defectStateText()}") {
        Text(defect.summary)
        Secondary("${defect.source.runCode} • ${defect.source.caseCode} revision ${defect.source.revision}, " +
            "step ${defect.source.step}, attempt ${defect.source.attempt}")
        Secondary("Recorded actual result: ${defect.source.actual.orEmpty()}")
        defect.blockers.forEach { Secondary(it.blockerText()) }
    }
    if (defect.viewer.canEdit) DefectEditor(state, model, current) else Panel("Report") {
        Text("Steps to reproduce", style = MaterialTheme.typography.titleSmall)
        Text(defect.reproduction)
        Text("Expected: ${defect.expected}")
        Text("Actual: ${defect.actual}")
        Secondary("Severity: ${defect.severity?.cap() ?: "Not set"} • Priority: ${defect.priority?.cap() ?: "Not set"}")
        Secondary("Author: ${defect.author.displayName ?: "Former member"}")
        defect.confirmedBy?.let { Secondary("Confirmed by ${it.displayName ?: "Former member"}") }
        defect.withdrawnBy?.let { Secondary("Withdrawn by ${it.displayName ?: "Former member"}") }
    }
    Secondary("Suggested wording is disabled until AI use is approved.")
    Secondary(when (defect.evidence) {
        "verified" -> "Source status receipt verified."
        "unavailable" -> "Source receipt unavailable."
        else -> "No status receipt attached."
    })
}

@Composable
private fun DefectEditor(state: WorkspaceState, model: WorkspaceModel, current: Version<Defect>) {
    val defect = current.value
    var draft by remember(current.tag) { mutableStateOf(defect.input) }
    val enabled = state.mayEdit && !state.offline && !state.conflict
    val dirty = draft != defect.input
    Panel("Draft report") {
        ReviewField("Summary", draft.summary, enabled) { draft = draft.copy(summary = it) }
        ReviewField("Steps to reproduce", draft.reproduction, enabled) { draft = draft.copy(reproduction = it) }
        ReviewField("Expected", draft.expected, enabled) { draft = draft.copy(expected = it) }
        ReviewField("Actual", draft.actual, enabled) { draft = draft.copy(actual = it) }
        Text("Severity", style = MaterialTheme.typography.titleSmall)
        Column(Modifier.selectableGroup()) {
            severities.forEach { choice -> Option(choice.cap(), draft.severity == choice, enabled) { draft = draft.copy(severity = choice) } }
        }
        Text("Priority", style = MaterialTheme.typography.titleSmall)
        Column(Modifier.selectableGroup()) {
            priorities.forEach { choice -> Option(choice.cap(), draft.priority == choice, enabled) { draft = draft.copy(priority = choice) } }
        }
        if (!dirty && defect.missing.isNotEmpty()) Secondary("Set ${defect.missing.joinToString(" and ")} to confirm.")
        if (dirty) Secondary("Save your changes before confirming.")
        Action("Save draft", enabled && dirty && draft.valid,
            { model.defectCommand(DefectCommand.Edit(defect.id, draft.copy(summary = draft.summary.trim()))) }, secondary = true)
        Action("Confirm defect", enabled && !dirty && defect.viewer.canConfirm,
            { model.defectCommand(DefectCommand.Confirm(defect.id)) })
        Action("Withdraw", enabled && defect.viewer.canWithdraw, { model.defectCommand(DefectCommand.Withdraw(defect.id)) },
            secondary = true)
    }
}
