package com.qualivern.app

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.serialization.Serializable

// FR-M06.01 and FR-M06.06. Read-only. Approval counts only on the current baseline.

@Serializable
data class TraceBaseline(val id: String, val sequence: Int, val current: Boolean, val createdAt: String)

@Serializable
data class TraceValidation(val id: String, val outcome: String, val current: Boolean)

@Serializable
data class TraceCase(
    val id: String, val code: String, val title: String, val category: String, val revision: Int,
    val sourceRevision: Int, val state: String, val reason: String, val validation: TraceValidation?,
    val run: TraceRun?, val automation: List<String> = emptyList(),
)

// FR-M06.02. The newest manual run of this exact revision. Open runs carry no outcome.
@Serializable
data class TraceRun(val id: String, val code: String, val state: String, val outcome: String?, val defects: List<DefectLink>)

@Serializable
data class TraceLink(val caseId: String, val caseCode: String, val state: String, val steps: List<Int>)

@Serializable
data class TraceClause(
    val id: String, val ordinal: Int, val source: String, val text: String, val rule: String?,
    val covered: Boolean, val cases: List<TraceLink>,
)

@Serializable
data class TraceUnresolved(val caseCode: String, val step: Int, val clauseId: String)

@Serializable
data class TraceRequirement(
    val requirementId: String, val code: String, val title: String, val versionId: String, val revision: Int,
    val clauses: List<TraceClause>, val cases: List<TraceCase>, val unresolved: List<TraceUnresolved>,
)

@Serializable
data class TraceTotals(
    val requirements: Int, val clauses: Int, val uncovered: Int, val cases: Int, val unresolved: Int,
    val approved: Int, val blocked: Int, val stale: Int, val pending: Int,
)

@Serializable
data class TraceExport(val status: String, val reason: String)

@Serializable
data class Trace(
    val baseline: TraceBaseline?, val baselines: List<TraceBaseline>, val totals: TraceTotals,
    val requirements: List<TraceRequirement>, val export: TraceExport,
)

data class TraceFilter(val baselineId: String? = null, val state: String? = null)

private val stateLabels = linkedMapOf(
    "approved" to "Approved", "pending" to "Pending", "blocked" to "Blocked", "stale" to "Stale",
)

private fun String.reasonText() = when (this) {
    "independent_approval" -> "Approved by an independent reviewer on the current baseline."
    "reconciliation_required" -> "Cites a changed clause. An independent reviewer must reconcile it before the case can be rebased."
    "source_not_in_baseline" -> "Cites a revision that is not in this baseline. Needs fresh validation and review."
    "not_validated" -> "Not validated yet."
    "validation_outdated" -> "The latest validation no longer matches the case, its source or its rules."
    "validation_blocked" -> "Validation found a blocking issue."
    "validated_held" -> "Validated. An expected result is held for a person."
    "validated_clear" -> "Validated with no blocking findings. Not yet submitted for review."
    "review_awaiting_review" -> "Submitted. Awaiting an independent reviewer."
    "review_returned" -> "Returned to the author for changes."
    "review_rejected" -> "Rejected by an independent reviewer."
    "review_approved" -> "Approved, but not on the selected baseline."
    else -> display()
}

internal fun LazyListScope.traceList(state: WorkspaceState, model: WorkspaceModel) {
    val data = state.trace
    item {
        Secondary("Links each approved clause to the test cases that cite it. Read-only.")
        Column(Modifier.selectableGroup()) {
            Option("All requirements", state.traceFilter.state == null, state.mayEdit) { model.trace(state.traceFilter.copy(state = null)) }
            Option("With uncovered clauses", state.traceFilter.state == "uncovered", state.mayEdit) {
                model.trace(state.traceFilter.copy(state = "uncovered"))
            }
            stateLabels.forEach { (key, title) ->
                Option("With ${title.lowercase()} cases", state.traceFilter.state == key, state.mayEdit) {
                    model.trace(state.traceFilter.copy(state = key))
                }
            }
        }
        if (data != null && data.baselines.size > 1) Column(Modifier.selectableGroup()) {
            Text("Baseline", style = MaterialTheme.typography.titleSmall)
            Option("Current", state.traceFilter.baselineId == null, state.mayEdit) { model.trace(state.traceFilter.copy(baselineId = null)) }
            data.baselines.filter { !it.current }.forEach { item ->
                Option("Baseline ${item.sequence} (superseded)", state.traceFilter.baselineId == item.id, state.mayEdit) {
                    model.trace(state.traceFilter.copy(baselineId = item.id))
                }
            }
        }
    }
    if (data == null) return
    val baseline = data.baseline
    if (baseline == null) {
        item { Secondary("No requirement has been approved yet, so there is nothing to trace.") }
        return
    }
    item {
        TraceTotalsPanel(baseline, data.totals)
        if (baseline.sequence > 1) Action("What changed in baseline ${baseline.sequence}", state.mayEdit,
            { model.baselineImpact(baseline.id) }, secondary = true)
    }
    if (data.requirements.isEmpty()) item { Secondary("No requirement matches this filter.") }
    items(data.requirements, key = { it.requirementId }) { TraceEntry(it, state, model) }
    item { Secondary("Export is disabled until the data owner approves how trace data may be distributed.") }
}

@Composable
private fun TraceTotalsPanel(baseline: TraceBaseline, totals: TraceTotals) {
    Panel(if (baseline.current) "Baseline ${baseline.sequence} • current" else "Baseline ${baseline.sequence} • superseded") {
        if (!baseline.current) Secondary("Shown as history. No case counts as approved on a superseded baseline.")
        Secondary("Requirements ${totals.requirements} • Clauses ${totals.clauses} • Uncovered ${totals.uncovered}")
        Secondary("Cases ${totals.cases} • Approved ${totals.approved} • Pending ${totals.pending}")
        Secondary("Blocked ${totals.blocked} • Stale ${totals.stale} • Unresolved links ${totals.unresolved}")
    }
}

@Composable
private fun TraceEntry(entry: TraceRequirement, state: WorkspaceState, model: WorkspaceModel) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Panel("${entry.code} • ${entry.title}") {
            Secondary("Revision ${entry.revision}")
            entry.clauses.forEach { clause ->
                HorizontalDivider()
                Text("Clause ${clause.ordinal} • ${if (clause.covered) "Covered" else "Uncovered"}" +
                    (clause.rule?.let { if (it == "confirmed") " • Confirmed rule" else " • Informal" } ?: ""),
                    style = MaterialTheme.typography.titleSmall)
                Text(clause.text)
                if (clause.cases.isNotEmpty()) Secondary("Cited by " + clause.cases.joinToString { link ->
                    "${link.caseCode} (step ${link.steps.joinToString()}, ${stateLabels.getValue(link.state).lowercase()})"
                })
            }
            if (entry.unresolved.isNotEmpty()) Secondary("${entry.unresolved.size} citation(s) point to clauses not in this revision: " +
                entry.unresolved.joinToString { "${it.caseCode} step ${it.step}" } + ". They need reconciliation.")
        }
        if (entry.cases.isEmpty()) Secondary("No active case cites ${entry.code}.")
        entry.cases.forEach { item ->
            Entry("${item.code} • ${stateLabels.getValue(item.state)}",
                "${item.title} • revision ${item.revision} • ${item.reason.reasonText()}" +
                    (item.run?.let { " • ${it.code} ${it.outcome?.outcomeText()?.lowercase() ?: "not finished"}" +
                        it.defects.joinToString("") { defect -> " • ${defect.code} ${defect.state}" } } ?: ""),
                state.mayEdit) { model.openCase(item.id) }
            item.automation.forEach { line -> Entry("Execution", line, state.mayEdit, model::execution) }
        }
    }
}
