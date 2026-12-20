package com.qualivern.app

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp

// M02 requirement screens. The server decides every permission. The client only hides
// actions that would be denied and never shows an approval or generation control (D2, D3).

internal fun String.reviewLabel() = when (this) {
    "awaiting_review" -> "Awaiting review"
    "submitted" -> "Submitted"
    else -> "Draft"
}

private fun Question.statusLabel() = when (status) {
    "answered" -> "Answered"
    "deferred" -> "Deferred"
    else -> "Open"
} + if (required) " • required" else " • advisory"

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Choices(label: String, values: List<String>, selected: String?, enabled: Boolean,
                    any: Boolean, choose: (String?) -> Unit) {
    Text(label, style = MaterialTheme.typography.titleSmall)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (any) FilterChip(selected == null, { choose(null) }, { Text("Any") }, enabled = enabled)
        values.forEach { value ->
            FilterChip(selected == value, { choose(value) }, { Text(value.reviewLabelOr()) }, enabled = enabled)
        }
    }
}

private fun String.reviewLabelOr() = if (this == "submitted" || this == "draft") reviewLabel() else display()

@Composable
private fun RequirementSearch(state: WorkspaceState, model: WorkspaceModel) {
    val focus = LocalFocusManager.current
    val filter = state.requirementFilter
    var query by remember(filter.query) { mutableStateOf(filter.query.orEmpty()) }
    fun apply(next: RequirementFilter) {
        focus.clearFocus()
        model.filterRequirements(next.copy(query = query.trim().ifEmpty { null }))
    }
    Panel("Find requirements") {
        OutlinedTextField(
            query, { query = it }, Modifier.fillMaxWidth(), label = { Text("ID or title") },
            enabled = state.mayEdit, singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { apply(filter) }),
        )
        Choices("Type", RequirementInput.kinds, filter.kind, state.mayEdit, true) { apply(filter.copy(kind = it)) }
        Choices("Priority", RequirementInput.priorities, filter.priority, state.mayEdit, true) { apply(filter.copy(priority = it)) }
        Choices("State", listOf("draft", "submitted"), filter.state, state.mayEdit, true) { apply(filter.copy(state = it)) }
        Action("Search", state.mayEdit, { apply(filter) })
    }
}

internal fun LazyListScope.requirementList(state: WorkspaceState, model: WorkspaceModel) {
    item { RequirementSearch(state, model) }
    val page = state.requirements ?: return
    val filtered = state.requirementFilter != RequirementFilter()
    if (page.items.isEmpty()) item {
        Panel(if (filtered) "No matching requirements" else "No requirements yet") {
            Secondary(when {
                filtered -> "Change or clear the filters."
                state.author -> "Create the first requirement for this project."
                else -> "Authors have not added requirements to this project."
            })
        }
    }
    items(page.items, key = { it.id }) { item ->
        Entry("${item.code} • ${item.title}",
            "Revision ${item.revision} • ${item.kind.display()} • ${item.priority.display()} • ${item.reviewState.reviewLabel()}",
            state.mayEdit) { model.openRequirement(item.id) }
    }
    if (page.nextCursor != null) item { Action("Load more requirements", state.mayEdit, model::more, secondary = true) }
}

@Composable
internal fun RequirementDetails(state: WorkspaceState, model: WorkspaceModel) {
    val value = state.requirement?.value ?: return
    val head = value.head
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Panel("${value.code} • ${head.title}") {
            Secondary("Revision ${head.revision} • ${head.kind.display()} • ${head.priority.display()} priority")
            Text(value.reviewState.reviewLabel(), style = MaterialTheme.typography.titleSmall)
            Secondary("No approved revision. Approval needs an eligible independent reviewer under an approved review policy. Test generation stays unavailable until then.")
        }
        Panel("Requirement text") {
            Text(head.body)
            if (head.criteria.isNotEmpty()) {
                Text("Acceptance criteria", style = MaterialTheme.typography.titleSmall)
                head.criteria.forEachIndexed { index, item -> Text("${index + 1}. $item") }
            }
            Secondary("Source  ${head.sourceRef ?: "Not recorded"}")
            Text("Content hash  ${head.contentHash.take(16)}", style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace)
        }
        AnalysisPanel(state, model, value)
        Panel("Revision history") {
            value.revisions.forEach { item ->
                Text("Revision ${item.revision} • ${item.title}")
                Secondary("${item.state.reviewLabel()} • ${item.createdAt.take(16).replace('T', ' ')} UTC")
            }
        }
    }
}

@Composable
private fun AnalysisPanel(state: WorkspaceState, model: WorkspaceModel, value: Requirement) {
    val analysis = value.analysis
    val writable = state.author && state.mayEdit && !state.offline
    Panel("Analysis") {
        Secondary("Rule-based analysis of the exact wording. No AI model is used and no limit is invented. A missing or vague limit becomes a question for the author.")
        if (analysis == null) {
            Text("This revision has not been analyzed.")
            return@Panel
        }
        if (analysis.insufficientSource) Text("The source is too short to analyze. Add the actor, behavior and limits.",
            color = LocalStatus.current.warning)
        listOf("Actors" to analysis.actors, "Conditions" to analysis.conditions, "Inputs" to analysis.inputs,
            "Expected behavior" to analysis.expectedBehavior).forEach { (label, items) ->
            Text(label, style = MaterialTheme.typography.titleSmall)
            Secondary(items.joinToString("; ").ifEmpty { "None found" })
        }
        Text("Clauses", style = MaterialTheme.typography.titleSmall)
        analysis.clauses.forEach { clause ->
            Text(clause.text)
            Secondary(clause.proposal?.let { "Proposed rule: ${it.comparator} ${it.bound} ${it.unit}" }
                ?: "Informal, needs human evaluation")
        }
        if (analysis.questions.isNotEmpty()) Text("Questions", style = MaterialTheme.typography.titleSmall)
        analysis.questions.forEach { question ->
            QuestionCard(question, writable && value.head.state == "draft", model)
        }
    }
    if (state.author && value.head.state == "draft") {
        Secondary(if (value.submittable) "Ready to submit for independent review."
            else "Submission needs a current analysis and an answer to every required question.")
    } else if (value.head.state == "submitted") {
        Secondary("${value.head.frozenClauses.size} frozen clauses (${value.head.frozenClauses.count { it.proposal != null }} with proposed rules). Rule confirmation belongs to an independent reviewer.")
    }
}

@Composable
private fun QuestionCard(question: Question, writable: Boolean, model: WorkspaceModel) {
    var response by remember(question.id) { mutableStateOf("") }
    var source by remember(question.id) { mutableStateOf("") }
    Panel(question.prompt) {
        Text(question.statusLabel(), style = MaterialTheme.typography.labelLarge,
            color = if (question.blocking) LocalStatus.current.warning else MaterialTheme.colorScheme.primary)
        question.response?.let { Text("Answer: $it") }
        if (writable && question.status != "answered") {
            OutlinedTextField(response, { response = it }, Modifier.fillMaxWidth(),
                label = { Text("Clarification") }, minLines = 2)
            OutlinedTextField(source, { source = it }, Modifier.fillMaxWidth(),
                label = { Text("Source (optional)") }, singleLine = true)
            Action("Answer", response.isNotBlank(), { model.answer(question.id, response, source) })
            if (question.status == "open") Action("Defer", true, { model.defer(question.id) }, secondary = true)
        }
    }
}

@Composable
internal fun RequirementEditor(state: WorkspaceState, model: WorkspaceModel) {
    val draft = state.draft
    val enabled = state.mayEdit
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Secondary(if (state.requirementId == null) "Saved text becomes draft revision 1. It is not approved."
            else "Saving creates a new draft revision. Earlier revisions stay readable.")
        Panel("Title") {
            OutlinedTextField(draft.title, { model.editDraft(draft.copy(title = it)) }, Modifier.fillMaxWidth(),
                enabled = enabled, singleLine = true, label = { Text("Title") }, isError = state.field == "/title")
        }
        Panel("Type") {
            Column(Modifier.selectableGroup()) {
                RequirementInput.kinds.forEach { kind ->
                    Option(kind.display(), draft.kind == kind, enabled) { model.editDraft(draft.copy(kind = kind)) }
                }
            }
        }
        Panel("Priority") {
            Column(Modifier.selectableGroup()) {
                RequirementInput.priorities.forEach { priority ->
                    Option(priority.display(), draft.priority == priority, enabled) {
                        model.editDraft(draft.copy(priority = priority))
                    }
                }
            }
        }
        Panel("Requirement text") {
            OutlinedTextField(draft.body, { model.editDraft(draft.copy(body = it)) }, Modifier.fillMaxWidth(),
                enabled = enabled, minLines = 4, label = { Text("Text") }, isError = state.field == "/body")
        }
        Panel("Acceptance criteria") {
            OutlinedTextField(draft.criteria.joinToString("\n"),
                { model.editDraft(draft.copy(criteria = it.split("\n"))) }, Modifier.fillMaxWidth(),
                enabled = enabled, minLines = 3, label = { Text("One criterion per line") })
        }
        Panel("Source") {
            OutlinedTextField(draft.sourceRef.orEmpty(), { model.editDraft(draft.copy(sourceRef = it)) },
                Modifier.fillMaxWidth(), enabled = enabled, singleLine = true,
                label = { Text("Meeting, document or ticket (optional)") })
        }
    }
}
