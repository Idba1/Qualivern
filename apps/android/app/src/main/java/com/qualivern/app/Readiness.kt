package com.qualivern.app

import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonNull

// FR-M10.01 to FR-M10.03, read-only. No release policy is approved (D5), so nothing passes, scores or decides.

@Serializable
data class ReadinessPolicy(val id: JsonNull?, val state: String, val decision: String)

@Serializable
data class ReadinessDecision(val state: String, val reason: String)

@Serializable
data class ReadinessGate(
    val key: String, val label: String, val state: String, val reason: String, val figures: Map<String, Int>,
    val sourceTime: String?, val link: String?, val decisions: List<String>,
)

@Serializable
data class ReadinessBlocker(val kind: String, val count: Int, val link: String)

@Serializable
data class ReadinessViewer(val canDecide: Boolean, val canOverride: Boolean)

@Serializable
data class Readiness(
    val baseline: TraceBaseline?, val baselines: List<TraceBaseline>, val policy: ReadinessPolicy, val score: JsonNull?,
    val decision: ReadinessDecision, val gates: List<ReadinessGate>, val blockers: List<ReadinessBlocker>,
    val viewer: ReadinessViewer,
) {
    // A response that claims a score, decision or passed gate is outside the contract and is rejected.
    val withheld get() = decision.state == "withheld" && !viewer.canDecide && !viewer.canOverride &&
        gates.all { it.state in listOf("available", "stale", "unavailable") }
}

private fun String.gateState() = when (this) { "available" -> "Evidence available"; "stale" -> "Stale"; else -> "Unavailable" }
private fun String.gateReason() = when (this) {
    "derived" -> "Derived from current records."
    "baseline_superseded" -> "From a replaced baseline."
    "baseline_required" -> "No baseline has been approved."
    "no_completed_run" -> "No finished run on this baseline."
    "no_scope" -> "No regression scope on this baseline."
    "no_observed_run" -> "The scope has not been run."
    else -> "Waits for an owner decision."
}
private fun String.blockerText() = when (this) {
    "uncovered_clauses" -> "Clauses without a case"; "cases_not_approved" -> "Cases not approved"
    "unreconciled_impact" -> "Impact checks to reconcile"; "failed_runs" -> "Failed runs"
    "confirmed_defects" -> "Confirmed defects"; "regressions" -> "Regressions"; else -> replace('_', ' ')
}

internal fun LazyListScope.readinessList(state: WorkspaceState, model: WorkspaceModel) {
    val data = state.readiness ?: return
    item { Secondary("Release policy not approved. Score and decision are withheld.") }
    if (data.blockers.isNotEmpty()) item {
        Panel("Blockers") { data.blockers.forEach { Secondary("${it.kind.blockerText()}: ${it.count}") } }
    }
    items(data.gates, key = { it.key }) { gate ->
        Entry("${gate.label} • ${gate.state.gateState()}",
            gate.reason.gateReason() + (if (gate.decisions.isNotEmpty()) " ${gate.decisions.joinToString()}." else "") +
                gate.figures.entries.joinToString("") { " • ${it.key} ${it.value}" }, state.mayEdit) {
            when (gate.link) {
                "execution" -> model.execution()
                "trace" -> model.trace(); "runs" -> model.runs(); "defects" -> model.defects()
                "regression" -> model.regression()
            }
        }
    }
}
