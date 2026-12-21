package com.qualivern.app

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

// FR-M06.03 to FR-M06.05. Comparisons are immutable. Reconciliation never restores eligibility.

@Serializable
data class ImpactTruth(val `class`: String, val reason: String)

@Serializable
data class ImpactReconciliationSummary(
    val decision: String, val reason: String, val disposition: String?, val reviewerName: String?, val createdAt: String,
)

@Serializable
data class ImpactSummary(
    val id: String, val baselineId: String, val previousBaselineId: String, val requirementId: String,
    val requirementCode: String, val oldRevision: Int, val newRevision: Int, val newVersionId: String,
    val caseId: String, val caseCode: String, val caseTitle: String, val caseRevision: Int, val step: Int,
    val assertionId: String, val method: String, val prior: ImpactTruth, val current: ImpactTruth?,
    val disposition: String, val outcome: String, val state: String,
    val latestReconciliation: ImpactReconciliationSummary?, val canReconcile: Boolean, val createdAt: String,
)

@Serializable
data class ImpactLink(
    val oldClauseId: String, val oldText: String?, val newClauseId: String?, val newText: String?,
    val relation: String, val reconciliationId: String?,
)

@Serializable
data class ImpactReconciliation(
    val id: String, val decision: String, val reason: String, val disposition: String?, val current: ImpactTruth?,
    val evidence: JsonObject, val reviewerName: String?, val createdAt: String,
)

@Serializable
data class Impact(
    val id: String, val baselineId: String, val previousBaselineId: String, val requirementId: String,
    val requirementCode: String, val oldRevision: Int, val newRevision: Int, val newVersionId: String,
    val caseId: String, val caseCode: String, val caseTitle: String, val caseRevision: Int, val step: Int,
    val assertionId: String, val method: String, val prior: ImpactTruth, val current: ImpactTruth?,
    val disposition: String, val outcome: String, val state: String,
    val latestReconciliation: ImpactReconciliationSummary?, val canReconcile: Boolean, val createdAt: String,
    val evidence: JsonObject, val evidenceHash: String, val links: List<ImpactLink>,
    val reconciliations: List<ImpactReconciliation>,
)

@Serializable
data class ImpactBaseline(val id: String, val sequence: Int, val current: Boolean, val previousBaselineId: String?,
                          val createdAt: String)

@Serializable
data class ImpactClause(val id: String, val ordinal: Int, val text: String)

@Serializable
data class ImpactRequirement(val requirementId: String, val code: String, val newVersionId: String, val newRevision: Int,
                             val clauses: List<ImpactClause>)

@Serializable
data class ImpactTotals(val equivalent: Int, val changed: Int, val indeterminate: Int, val removed: Int, val unmapped: Int,
                        val clarificationRequested: Int)

@Serializable
data class BaselineImpact(val baseline: ImpactBaseline, val totals: ImpactTotals,
                          val requirements: List<ImpactRequirement>, val items: List<ImpactSummary>)

@Serializable
data class ClauseMapping(val oldClauseId: String, val newClauseId: String?)

@Serializable
data class ReconciliationInput(val decision: String, val reason: String, val mappings: List<ClauseMapping> = emptyList()) {
    fun validFor(impact: Impact) = reason.isNotBlank() && reason.length <= 2000 && when (decision) {
        "clarify" -> mappings.isEmpty()
        "map" -> mappings.map { it.oldClauseId }.toSet() ==
            impact.links.filter { it.relation == "unmapped" }.map { it.oldClauseId }.toSet()
        else -> false
    }
}

data class ImpactCommand(val impactId: String, val input: ReconciliationInput)

@Serializable
data class RebaseInput(val caseVersionId: String)

private val outcomeLabels = mapOf(
    "equivalent" to "Unchanged", "changed" to "Changed", "indeterminate" to "Needs interpretation",
    "removed" to "Source removed", "unmapped" to "Needs reconciliation",
)
private val stateLabels = mapOf(
    "compared" to "Compared automatically", "needs_reconciliation" to "Waiting for an independent reviewer",
    "clarification_requested" to "Clarification requested", "reconciled" to "Reconciled",
)

private fun ImpactTruth?.text() = this?.let { "${it.`class`.display()}: ${it.reason.display().lowercase()}" } ?: "Not compared"

internal fun LazyListScope.baselineImpactList(state: WorkspaceState, model: WorkspaceModel) {
    val data = state.baselineImpact ?: return
    item {
        Panel("Baseline ${data.baseline.sequence}" + if (data.baseline.current) " • current" else " • superseded") {
            Secondary("Each assertion of a case left on the replaced revision, compared for the same input. Nothing here " +
                "restores approval. Cases need a rebase, fresh validation and fresh review.")
            val t = data.totals
            Secondary("Unchanged ${t.equivalent} • Changed ${t.changed} • Needs interpretation ${t.indeterminate}")
            Secondary("Source removed ${t.removed} • Needs reconciliation ${t.unmapped} • Clarification requested ${t.clarificationRequested}")
        }
    }
    if (data.items.isEmpty()) item { Secondary("No case was on a replaced revision, so nothing was compared.") }
    items(data.items, key = { it.id }) { item ->
        Entry("${item.caseCode} step ${item.step} • ${outcomeLabels[item.outcome] ?: item.outcome.display()}",
            "${item.requirementCode} revision ${item.oldRevision} to ${item.newRevision} • ${stateLabels[item.state] ?: item.state}",
            state.mayEdit) { model.openImpact(item.id) }
    }
}

@Composable
internal fun ImpactDetails(state: WorkspaceState, model: WorkspaceModel) {
    val impact = state.impact ?: return
    Column {
        Panel("${impact.caseCode} step ${impact.step} • ${outcomeLabels[impact.outcome] ?: impact.outcome.display()}") {
            Secondary("${impact.requirementCode} revision ${impact.oldRevision} replaced by revision ${impact.newRevision}")
            Secondary(stateLabels[impact.state] ?: impact.state)
            Text("Before, under revision ${impact.oldRevision}: ${impact.prior.text()}")
            Text("After, under revision ${impact.newRevision}: ${impact.current.text()}")
            Secondary("A changed outcome is never reapproved automatically.")
        }
        Panel("Cited clauses") {
            // A reviewer mapping supersedes the activation's unmapped link for the same old clause.
            impact.links.filter { link -> link.relation != "unmapped" ||
                impact.links.none { it.reconciliationId != null && it.oldClauseId == link.oldClauseId } }.forEach { link ->
                HorizontalDivider()
                Text(link.relation.display(), style = MaterialTheme.typography.titleSmall)
                Text("Old: ${link.oldText ?: "Unavailable"}")
                if (link.newText != null) Text("New: ${link.newText}")
            }
        }
        impact.reconciliations.forEach {
            Panel(if (it.decision == "map") "Mapped by ${it.reviewerName ?: "a reviewer"}" else "Clarification requested") {
                Text(it.reason)
                Secondary(it.createdAt.take(16).replace('T', ' ') + " UTC")
            }
        }
        if (impact.canReconcile) ReconcileForm(impact, state, model)
        Action("Open ${impact.caseCode}", state.mayEdit, { model.openCase(impact.caseId) }, secondary = true)
    }
}

@Composable
private fun ReconcileForm(impact: Impact, state: WorkspaceState, model: WorkspaceModel) {
    val choices = state.impactClauses
    val unmapped = impact.links.filter { it.relation == "unmapped" }
    var decision by remember(impact.id) { mutableStateOf("map") }
    var reason by remember(impact.id) { mutableStateOf("") }
    val targets = remember(impact.id) { mutableStateMapOf<String, String>() }
    val enabled = state.mayEdit && !state.offline
    Panel("Reconcile") {
        Secondary("Map each changed clause to its replacement, or to none if it was removed. The outcome is recomputed " +
            "for the same input. The case still needs a rebase, fresh validation and fresh review.")
        Column(Modifier.selectableGroup()) {
            Option("Map to the new revision", decision == "map", enabled) { decision = "map" }
            Option("Request clarification", decision == "clarify", enabled) { decision = "clarify" }
        }
        if (decision == "map") unmapped.forEach { link ->
            Text("Old clause: ${link.oldText ?: "Unavailable"}", style = MaterialTheme.typography.titleSmall)
            Column(Modifier.selectableGroup()) {
                choices.forEach { clause ->
                    Option("Clause ${clause.ordinal}: ${clause.text}", targets[link.oldClauseId] == clause.id, enabled) {
                        targets[link.oldClauseId] = clause.id
                    }
                }
                Option("No replacement (removed)", targets[link.oldClauseId] == "", enabled) { targets[link.oldClauseId] = "" }
            }
        }
        ReviewField("Reason", reason, enabled) { reason = it }
        val input = ReconciliationInput(decision, reason.trim(),
            if (decision == "map") unmapped.mapNotNull { link ->
                targets[link.oldClauseId]?.let { ClauseMapping(link.oldClauseId, it.ifEmpty { null }) }
            } else emptyList())
        Action(if (decision == "map") "Record mapping" else "Request clarification", enabled && input.validFor(impact),
            { model.reconcile(ImpactCommand(impact.id, input)) })
    }
}

@Composable
internal fun RebasePanel(state: WorkspaceState, model: WorkspaceModel, case: TestCase) {
    val approved = case.approvedSourceRevision ?: return
    if (approved == case.head.sourceRevision) return
    Panel("Out of date") {
        Text("This case cites ${case.requirementCode} revision ${case.head.sourceRevision}, but revision $approved is now " +
            "approved. Its validation and approval no longer count.")
        if (state.author && case.archivedAt == null) {
            Secondary("Rebasing creates a new revision that cites the approved revision. Changed clauses move only after " +
                "an independent reviewer reconciles them. Validate and submit it again afterwards.")
            Action("Rebase onto revision $approved", state.mayEdit && !state.offline, model::rebaseCase)
        }
    }
}
