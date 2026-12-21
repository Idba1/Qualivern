package com.qualivern.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.unit.dp

// M03 rule-based generation and case review. No model is called until D3.

internal fun String.originLabel() = when (this) {
    "rule_example" -> "Rule example"
    "criterion" -> "Acceptance criterion"
    else -> "Edited by author"
}

private fun GenerationSkip.text(rule: (String?) -> String) = when (reason) {
    "step_required" -> "Held: \"${rule(clauseId)}\" needs a step size before examples can be derived."
    "model_route_required" -> "${category?.display() ?: "Model"} cases need an approved model route (D3). None were requested."
    "duplicate" -> "Already exists as ${caseCode ?: "an active case"}."
    else -> "${category?.display() ?: "A category"} does not apply to \"${rule(clauseId)}\"."
}

/** FR-M03.01–04 on the requirement screen. Generation reads only the approved revision. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun GeneratePanel(state: WorkspaceState, model: WorkspaceModel, value: Requirement) {
    val approved = value.approvedRevision ?: return
    val source = if (approved == value.head.revision) value.head else state.approvedSource ?: return
    val rules = source.frozenClauses.filter { it.ruleDecision?.decision == "confirmed" }
    var categories by remember(source.id) { mutableStateOf(setOf("functional", "negative", "boundary")) }
    val steps = remember(source.id) { mutableStateMapOf<String, String>() }
    val writable = state.mayEdit && !state.offline && state.author
    Panel("Generate test cases") {
        Secondary("Cases come from revision ${source.revision} only: rule examples from confirmed rules and functional cases from acceptance criteria. No AI model is used, so edge cases stay unavailable.")
        if (!state.author) { Secondary("Only authors can generate cases."); return@Panel }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            GenerationInput.categories.forEach { category ->
                FilterChip(category in categories, {
                    categories = if (category in categories) categories - category else categories + category
                }, { Text(category.display()) }, enabled = writable)
            }
        }
        rules.forEach { clause ->
            val rule = checkNotNull(clause.ruleDecision)
            OutlinedTextField(steps[clause.id].orEmpty(), { steps[clause.id] = it }, Modifier.fillMaxWidth(),
                enabled = writable, singleLine = true, isError = state.field == "/steps",
                label = { Text("Step size for \"${rule.condition} ${rule.comparator} ${rule.threshold} ${rule.unit}\"") },
                supportingText = { Text("The smallest meaningful change, for example 1 for whole units. Without it, this rule is held.") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
        }
        Action("Generate", writable && categories.isNotEmpty(), { model.generate(categories.toList(), steps.toMap()) })
    }
    state.generation?.takeIf { it.versionId == source.id }?.let { result ->
        val ruleText = { id: String? ->
            source.frozenClauses.firstOrNull { it.id == id }?.let(source::clauseText) ?: "rule"
        }
        Panel("Generation ${result.createdAt.take(16).replace('T', ' ')} UTC") {
            Secondary(result.coverage.entries.joinToString("   ") { "${it.key.display()} ${it.value}" })
            result.skipped.forEach { Secondary(it.text(ruleText)) }
        }
        result.cases.forEach { case ->
            Entry("${case.code} • ${case.title}", "${case.category.display()} • ${case.origin.originLabel()}",
                state.mayEdit) { model.openCase(case.id) }
        }
    }
}

internal fun LazyListScope.caseList(state: WorkspaceState, model: WorkspaceModel) {
    item { CaseFilters(state, model) }
    val page = state.cases ?: return
    val filtered = state.caseFilter != CaseFilter()
    if (page.items.isEmpty()) item {
        Panel(if (filtered) "No matching test cases" else "No test cases yet") {
            Secondary(if (filtered) "Change or clear the filters."
                else "Generate cases from an approved requirement revision.")
        }
    }
    items(page.items, key = { it.id }) { item ->
        Entry("${item.code} • ${item.title}",
            "${item.requirementCode} • ${item.category.display()} • ${item.origin.originLabel()} • Revision ${item.revision}" +
                if (item.archived) " • Archived" else "",
            state.mayEdit) { model.openCase(item.id) }
    }
    if (page.nextCursor != null) item { Action("Load more test cases", state.mayEdit, model::more, secondary = true) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CaseFilters(state: WorkspaceState, model: WorkspaceModel) {
    val filter = state.caseFilter
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text("Category", style = MaterialTheme.typography.titleSmall)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(filter.category == null, { model.filterCases(filter.copy(category = null)) }, { Text("Any") },
                enabled = state.mayEdit)
            GenerationInput.categories.forEach { value ->
                FilterChip(filter.category == value, { model.filterCases(filter.copy(category = value)) },
                    { Text(value.display()) }, enabled = state.mayEdit)
            }
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(filter.approvedOnly, { model.filterCases(filter.copy(approvedOnly = !filter.approvedOnly, archived = false)) },
                { Text("Approved only") }, enabled = state.mayEdit)
            FilterChip(filter.archived, { model.filterCases(filter.copy(archived = !filter.archived, approvedOnly = false)) },
                { Text("Show archived") }, enabled = state.mayEdit)
        }
    }
}

@Composable
internal fun CaseDetails(state: WorkspaceState, model: WorkspaceModel) {
    val value = state.testCase?.value ?: return
    val head = value.head
    var confirm by remember(value.id) { mutableStateOf(false) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Panel("${value.code} • ${head.title}") {
            Secondary("Revision ${head.revision} • ${head.category.display()} • ${head.origin.originLabel()} • from ${value.requirementCode} revision ${head.sourceRevision}")
            Text(if (value.archivedAt != null) "Archived" else value.reviewState.display(), style = MaterialTheme.typography.titleSmall)
            Secondary("Generated by ${value.generation.method} without a model. No execution recorded.")
            Secondary("Priority ${head.priority?.display() ?: "not set"} • Preconditions ${head.preconditions ?: "none"}")
        }
        head.steps.forEach { step ->
            Panel("${step.ordinal}. ${step.action}") {
                step.testData.forEach { Text("${it.name}: ${it.value}") }
                Text("Expected: ${step.assertion.expected}")
                step.assertion.sources.forEach { Secondary("Source: \"${it.text}\" (${it.kind})") }
            }
        }
        RebasePanel(state, model, value)
        ValidationPanel(state, model, value)
        if (value.reviews.isNotEmpty()) Panel("Review history") {
            value.reviews.forEach { item ->
                Entry("Revision ${item.caseRevision} • ${item.state.display()}" + if (item.current) "" else " • Historical",
                    item.decision?.let { "${it.reviewerName} • ${it.reason}" } ?: "Submitted by ${item.submittedByName}",
                    state.mayEdit) { model.openReview(item.id) }
            }
        }
        Panel("Revision history") {
            value.revisions.forEach { Secondary("Revision ${it.revision} • ${it.title} • ${it.origin.originLabel()}") }
        }
        if (state.author && value.archivedAt == null) {
            Action("Archive case", state.mayEdit && !state.offline, { confirm = true }, secondary = true)
        }
    }
    if (confirm) AlertDialog(
        onDismissRequest = { confirm = false },
        title = { Text("Archive ${value.code}?") },
        text = { Text("It leaves the active list. Every revision and citation stays in history.") },
        confirmButton = { TextButton({ confirm = false; model.archiveCase() }) { Text("Archive") } },
        dismissButton = { TextButton({ confirm = false }) { Text("Cancel") } },
    )
}

@Composable
internal fun CaseEditor(state: WorkspaceState, model: WorkspaceModel) {
    val draft = state.caseDraft ?: return
    val writable = state.mayEdit && !state.offline
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(draft.title, { model.editCaseDraft(draft.copy(title = it)) }, Modifier.fillMaxWidth(),
            enabled = writable, label = { Text("Title") }, isError = state.field == "/title")
        OutlinedTextField(draft.preconditions.orEmpty(), { model.editCaseDraft(draft.copy(preconditions = it)) },
            Modifier.fillMaxWidth(), enabled = writable, label = { Text("Preconditions") }, minLines = 2)
        draft.steps.forEachIndexed { index, step ->
            fun update(next: CaseStepInput) =
                model.editCaseDraft(draft.copy(steps = draft.steps.toMutableList().also { it[index] = next }))
            Panel("Step ${index + 1}") {
                OutlinedTextField(step.action, { update(step.copy(action = it)) }, Modifier.fillMaxWidth(),
                    enabled = writable, label = { Text("Action") })
                step.testData.forEachIndexed { at, item ->
                    OutlinedTextField(item.value, { value ->
                        update(step.copy(claim = null, testData = step.testData.toMutableList().also { it[at] = item.copy(value = value) }))
                    }, Modifier.fillMaxWidth(), enabled = writable, label = { Text(item.name) }, singleLine = true)
                }
                OutlinedTextField(step.expected, { update(step.copy(expected = it, claim = null)) }, Modifier.fillMaxWidth(),
                    enabled = writable, label = { Text("Expected result") })
                ClaimEditor(step, writable) { update(step.copy(claim = it)) }
                Secondary("Cites ${step.sourceClauseIds.size} source clause(s) from the approved revision.")
            }
        }
    }
}
