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
import kotlinx.serialization.json.JsonNull

// Frozen snapshots with server-authorized local counts and no publication.

@Serializable data class LocalSection(val key: String, val state: String, val figures: Map<String, Int>)
@Serializable data class LocalSummary(val format: String, val template: String, val code: String,
    val createdAt: String, val baseline: Int, val digest: String, val sections: List<LocalSection>)

@Serializable
data class ReportInput(val template: String, val baselineId: String? = null)

@Serializable
data class ReportBaseline(val id: String, val sequence: Int, val current: Boolean)

@Serializable
data class ReportRow(val cells: List<String>, val link: String?)

@Serializable
data class ReportSection(
    val key: String, val title: String, val state: String, val reason: String, val figures: Map<String, Int>,
    val sourceTime: String?, val link: String?, val columns: List<String>, val rows: List<ReportRow>,
)

@Serializable
data class ReportAuthor(val membershipId: String, val displayName: String?)

@Serializable
data class ReportDistribution(val status: String, val reason: String, val decision: String)

@Serializable
data class ReportPreview(
    val id: String, val code: String, val template: String, val title: String, val contentHash: String,
    val createdAt: String, val createdBy: ReportAuthor, val baseline: ReportBaseline, val freshness: String,
    val score: JsonNull?, val sections: List<ReportSection>, val distribution: ReportDistribution,
    val canSaveLocal: Boolean = false,
) {
    // A response that offers distribution or a score is outside the contract and is rejected.
    val protected get() = distribution.status == "disabled" && sections.none { it.state == "passed" }
}

@Serializable
data class ReportSummary(
    val id: String, val code: String, val template: String, val title: String, val baseline: ReportBaseline,
    val createdBy: String?, val createdAt: String,
)

internal val reportTemplates = linkedMapOf("test_summary" to "Test summary", "defects" to "Defects",
    "coverage" to "Requirement coverage", "readiness" to "Release readiness")
private const val distributionNote = "Export and publication are disabled until the data owner approves formats, " +
    "recipients and expiry."

private fun String.sectionState() = when (this) { "available" -> "Evidence available"; "stale" -> "Stale"; else -> "Unavailable" }
private fun String.sectionReason() = when (this) {
    "derived" -> "Derived from the records at snapshot time."
    "baseline_superseded" -> "From a replaced baseline."
    "no_completed_run" -> "No finished run on this baseline, so nothing counts as executed."
    else -> "No release policy is approved, so the decision is withheld."
}
private fun String.words() = replace('_', ' ').replaceFirstChar { it.uppercase() }
private val coded = setOf("State", "Outcome", "Severity", "Priority", "Reason", "Blocker", "Decision")

internal fun LazyListScope.reportList(state: WorkspaceState, model: WorkspaceModel) {
    item { Secondary(if (state.project?.administrator == true) "Protected snapshots. Local summaries only." else distributionNote) }
    item { NewReport(state, model) }
    val reports = state.reports ?: return
    item { Text("History", style = MaterialTheme.typography.titleMedium) }
    if (reports.items.isEmpty()) item { Secondary("No previews. Choose a template to freeze the first one.") }
    items(reports.items, key = { it.id }) { report ->
        Entry("${report.code} • ${report.title}", "Baseline ${report.baseline.sequence}" +
            (if (report.baseline.current) "" else " (replaced)") + " • ${report.createdBy ?: "Former member"}",
            state.mayEdit) { model.openReport(report.id) }
    }
    if (reports.nextCursor != null) item { Action("Load more previews", state.mayEdit, model::more, secondary = true) }
}

@Composable
private fun NewReport(state: WorkspaceState, model: WorkspaceModel) {
    var template by remember { mutableStateOf("test_summary") }
    var baseline by remember { mutableStateOf<String?>(null) }
    val enabled = state.mayEdit && !state.offline
    Panel("New preview") {
        Column(Modifier.selectableGroup()) {
            reportTemplates.forEach { (key, title) -> Option(title, template == key, enabled) { template = key } }
        }
        val older = state.reportBaselines.filter { !it.current }
        if (older.isNotEmpty()) Column(Modifier.selectableGroup()) {
            Option("Current baseline", baseline == null, enabled) { baseline = null }
            older.forEach { item -> Option("Baseline ${item.sequence}", baseline == item.id, enabled) { baseline = item.id } }
        }
        Action("Freeze preview", enabled, { model.freezeReport(ReportInput(template, baseline)) })
    }
}

@Composable
internal fun ReportDetails(state: WorkspaceState, model: WorkspaceModel) {
    val report = state.report?.value ?: return
    Panel("${report.code} • ${report.title}") {
        Secondary("Baseline ${report.baseline.sequence} • ${report.createdBy.displayName ?: "Former member"} • ${report.createdAt}")
        if (report.freshness == "baseline_superseded") Secondary("A newer baseline has replaced the one this preview describes.")
        if (state.project?.administrator == true && report.baseline.current && report.canSaveLocal) {
            val directory = androidx.compose.ui.platform.LocalContext.current.cacheDir
            Secondary("Only your own current snapshots under 24 hours old qualify. Saves counts and source metadata in app-private cache.")
            Action("Save local summary", state.mayEdit && !state.offline, { model.exportSummary(directory) })
        } else Secondary("No score is shown. Export and publication are disabled for this preview.")
    }
    report.sections.forEach { section ->
        Panel("${section.title} • ${section.state.sectionState()}") {
            Secondary(section.reason.sectionReason() + section.figures.entries.joinToString("") { " • ${it.key} ${it.value}" })
            section.sourceTime?.let { Secondary("As of $it") }
            if (section.rows.isEmpty()) Secondary("Nothing recorded.")
            section.rows.forEach { row ->
                val text = row.cells.mapIndexed { index, cell ->
                    if (cell.isEmpty()) "—" else if (section.columns.getOrNull(index) in coded) cell.words() else cell
                }
                val target = row.link
                if (target != null && (target in setOf("execution", "trace", "regression", "impact", "runs", "defects", "readiness") ||
                        target.startsWith("runs/") || target.startsWith("defects/") || target.startsWith("cases/")))
                    Entry(text.first(), text.drop(1).joinToString(" • "), state.mayEdit) { model.openReportLink(target) }
                else Secondary(text.joinToString(" • "))
            }
        }
    }
    Secondary("Snapshot hash ${report.contentHash.take(12)}")
}
