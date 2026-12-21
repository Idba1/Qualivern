package com.qualivern.app

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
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

// FR-M12.01 to FR-M12.04 on the manual channel. An independent reviewer freezes which approved revisions
// to rerun after a baseline change. Testers run exactly that scope. Selection never creates a pass.

@Serializable
data class RegressionBaseline(val id: String, val sequence: Int)

@Serializable
data class AffectedCase(
    val caseId: String, val caseCode: String, val caseVersionId: String, val revision: Int, val title: String,
    val requirementCode: String, val changedOutcomes: Int, val rank: Int, val reasons: List<String>,
)

@Serializable
data class UnaffectedCase(
    val caseId: String, val caseCode: String, val caseVersionId: String, val revision: Int, val title: String,
    val requirementCode: String, val changedOutcomes: Int,
)

@Serializable
data class UnresolvedCase(val caseId: String, val caseCode: String, val requirementCode: String)

@Serializable
data class SelectViewer(val canSelect: Boolean)

@Serializable
data class RegressionCandidates(
    val baseline: RegressionBaseline, val changedRequirements: Int, val affected: List<AffectedCase>,
    val unaffected: List<UnaffectedCase>, val unresolved: List<UnresolvedCase>, val viewer: SelectViewer,
)

@Serializable
data class ScopeSummary(
    val id: String, val code: String, val rationale: String, val included: Int, val current: Boolean, val createdAt: String,
)

@Serializable
data class ScopeBaseline(val id: String, val sequence: Int, val current: Boolean)

@Serializable
data class ScopeItem(
    val caseId: String, val caseCode: String, val caseVersionId: String, val revision: Int, val title: String,
    val decision: String, val basis: String, val rank: Int?, val reason: String?,
)

@Serializable
data class ScopeRun(val id: String, val code: String, val state: String, val outcome: String?)

@Serializable
data class Observation(val runId: String, val runCode: String, val caseVersionId: String, val outcome: String)

@Serializable
data class ComparisonRow(val caseId: String, val current: Observation?, val previous: Observation?, val change: String)

@Serializable
data class ComparisonTotals(
    val included: Int, val observed: Int, val passed: Int, val failed: Int, val incomplete: Int, val unobserved: Int,
    val regressed: Int, val fixed: Int, val new: Int,
)

@Serializable
data class Comparison(val items: List<ComparisonRow>, val totals: ComparisonTotals)

@Serializable
data class ScopeViewer(val canRun: Boolean)

@Serializable
data class RegressionScope(
    val id: String, val code: String, val rationale: String, val scopeHash: String, val baseline: ScopeBaseline,
    val reviewer: RunPerson, val createdAt: String, val items: List<ScopeItem>, val runs: List<ScopeRun>,
    val comparison: Comparison, val viewer: ScopeViewer,
)

@Serializable
data class ScopeChoice(val caseVersionId: String, val reason: String?)

@Serializable
data class ScopeInput(val rationale: String, val included: List<ScopeChoice>, val excluded: List<ScopeChoice>) {
    val valid get() = rationale.isNotBlank() && rationale.length <= 2000 && included.isNotEmpty() &&
        (included + excluded).map { it.caseVersionId }.toSet().size == included.size + excluded.size &&
        (included + excluded).all { it.reason == null || (it.reason.isNotBlank() && it.reason.length <= 2000) }
}

private fun String.reasonText() = when (this) {
    "requirement_added" -> "New requirement"
    "requirement_changed" -> "Requirement changed"
    else -> "Expected outcome changed"
}

internal fun String.changeText() = when (this) {
    "unobserved" -> "Not run yet"; "new" -> "No earlier result"; "regressed" -> "Regressed"; "fixed" -> "Fixed"
    "same" -> "Same as before"; else -> "Changed"
}

/** Every affected case starts included. Unaffected cases need a reason to join; exclusions need a reason. */
internal fun scopeInput(candidates: RegressionCandidates, rationale: String, excluded: Map<String, String>,
                        added: Map<String, String>) = ScopeInput(
    rationale.trim(),
    candidates.affected.filter { it.caseVersionId !in excluded }.map { ScopeChoice(it.caseVersionId, null) } +
        candidates.unaffected.filter { it.caseVersionId in added }.map { ScopeChoice(it.caseVersionId, added.getValue(it.caseVersionId).trim()) },
    candidates.affected.filter { it.caseVersionId in excluded }.map { ScopeChoice(it.caseVersionId, excluded.getValue(it.caseVersionId).trim()) },
)

internal fun LazyListScope.regressionList(state: WorkspaceState, model: WorkspaceModel) {
    state.candidates?.let { item { CandidatesPanel(state, model, it) } }
    val scopes = state.scopes ?: return
    item { Text("Frozen scopes", style = MaterialTheme.typography.titleMedium) }
    if (scopes.items.isEmpty()) item { Secondary("No scopes. An independent reviewer freezes a scope after a baseline change.") }
    items(scopes.items, key = { it.id }) { scope ->
        Entry("${scope.code} • ${if (scope.current) "Current" else "Invalidated"}",
            "${scope.rationale} • ${scope.included} case(s)", state.mayEdit) { model.openScope(scope.id) }
    }
}

@Composable
private fun CandidatesPanel(state: WorkspaceState, model: WorkspaceModel, candidates: RegressionCandidates) {
    val excluded = remember(candidates) { mutableStateMapOf<String, String>() }
    val added = remember(candidates) { mutableStateMapOf<String, String>() }
    var rationale by remember(candidates) { mutableStateOf("") }
    val enabled = state.mayEdit && !state.offline && candidates.viewer.canSelect
    Panel("Candidates on baseline ${candidates.baseline.sequence}") {
        Secondary("${candidates.changedRequirements} requirement(s) changed. Affected cases are ranked by changed expected outcomes.")
        if (candidates.unresolved.isNotEmpty())
            Secondary("Not approved on this baseline, so they cannot run: ${candidates.unresolved.joinToString { it.caseCode }}.")
        candidates.affected.forEach { case ->
            Text("${case.rank}. ${case.caseCode} • ${case.title}", style = MaterialTheme.typography.titleSmall)
            Secondary(case.reasons.joinToString(" • ") { it.reasonText() })
            if (candidates.viewer.canSelect) {
                val out = case.caseVersionId in excluded
                Column(Modifier.selectableGroup()) {
                    Option("Include ${case.caseCode}", !out, enabled) { excluded.remove(case.caseVersionId) }
                    Option("Exclude ${case.caseCode}", out, enabled) { excluded[case.caseVersionId] = "" }
                }
                if (out) ReviewField("Reason to exclude ${case.caseCode}", excluded.getValue(case.caseVersionId), enabled) {
                    excluded[case.caseVersionId] = it
                }
            }
        }
        if (candidates.viewer.canSelect) {
            candidates.unaffected.forEach { case ->
                val chosen = case.caseVersionId in added
                Option("Add ${case.caseCode} • ${case.title}", chosen, enabled) {
                    if (chosen) added.remove(case.caseVersionId) else added[case.caseVersionId] = ""
                }
                if (chosen) ReviewField("Reason to add ${case.caseCode}", added.getValue(case.caseVersionId), enabled) {
                    added[case.caseVersionId] = it
                }
            }
            ReviewField("Rationale", rationale, enabled) { rationale = it }
            val input = scopeInput(candidates, rationale, excluded, added)
            val reasons = (excluded.values + added.values).all { it.isNotBlank() }
            Action("Freeze scope (${input.included.size})", enabled && reasons && input.valid, { model.freezeScope(input) })
        } else {
            Secondary("Only an independent reviewer who did not write the changed requirements can freeze a scope.")
        }
    }
}

@Composable
internal fun ScopeDetails(state: WorkspaceState, model: WorkspaceModel) {
    val scope = state.scope?.value ?: return
    val rows = scope.comparison.items.associateBy { it.caseId }
    Panel("${scope.code} • ${if (scope.baseline.current) "Current" else "Invalidated"}") {
        Text(scope.rationale)
        Secondary("Frozen by ${scope.reviewer.displayName ?: "former member"} on baseline ${scope.baseline.sequence}." +
            if (!scope.baseline.current) " A newer baseline replaced it, so it can no longer run." else "")
        with(scope.comparison.totals) {
            Secondary("$included included • $observed observed • $passed passed • $failed failed • $incomplete incomplete • " +
                "$unobserved not run • $regressed regressed • $fixed fixed")
        }
    }
    Panel("Selection") {
        scope.items.forEach { item ->
            val row = rows[item.caseId]
            Text("${item.caseCode} • ${item.title} (revision ${item.revision})", style = MaterialTheme.typography.titleSmall)
            Secondary(listOfNotNull(
                when { item.decision == "excluded" -> "Excluded"; item.basis == "impact" -> "Affected, rank ${item.rank}"; else -> "Added" },
                item.reason,
                row?.previous?.let { "before: ${it.outcome.outcomeText().lowercase()} in ${it.runCode}" },
                row?.current?.let { "now: ${it.outcome.outcomeText().lowercase()} in ${it.runCode}" },
                row?.change?.changeText(),
            ).joinToString(" • "))
        }
    }
    scope.runs.takeIf { it.isNotEmpty() }?.let { runs ->
        Panel("Runs") {
            runs.forEach { run ->
                Entry(run.code, run.outcome?.outcomeText() ?: "Not finished", state.mayEdit) { model.openRun(run.id) }
            }
        }
    }
    if (scope.viewer.canRun) {
        var assignee by remember(scope.id) { mutableStateOf<String?>(null) }
        val enabled = state.mayEdit && !state.offline
        Panel("Run this scope") {
            Column(Modifier.selectableGroup()) {
                state.testers.forEach { person ->
                    Option(person.displayName ?: "Former member", assignee == person.membershipId, enabled) {
                        assignee = person.membershipId
                    }
                }
            }
            Action("Create regression run", enabled && assignee != null, {
                assignee?.let { tester ->
                    model.runCommand(RunCommand.Create(ManualRunInput(tester,
                        scope.items.filter { it.decision == "included" }.map { it.caseVersionId }, scope.id)))
                }
            })
        }
    }
}
