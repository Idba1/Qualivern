package com.qualivern.app

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp

@Composable
internal fun ScreenActions(
    state: WorkspaceState, model: WorkspaceModel, back: () -> Unit, leave: (() -> Unit) -> Unit,
) {
    if (state.provider != null || state.screen in setOf(Screen.Members, Screen.Account)) return
    var confirmRevocation by remember(state.screen, state.memberId) { mutableStateOf(false) }
    if (confirmRevocation) AlertDialog(
        onDismissRequest = { confirmRevocation = false },
        title = { Text("Revoke project access?") },
        text = { Text("${state.member?.value?.displayName} will lose project access. Only an operator can reassign a revoked member.") },
        confirmButton = { TextButton(onClick = { confirmRevocation = false; model.save() }) { Text("Revoke") } },
        dismissButton = { TextButton(onClick = { confirmRevocation = false }) { Text("Cancel") } },
    )
    Surface(color = MaterialTheme.colorScheme.surface) {
        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            when (state.screen) {
                Screen.Projects -> {
                    if (state.session?.creationAllowed == true) {
                        Action("Create project", state.mayEdit && !state.offline, model::create)
                    }
                    Action("Appearance", state.mayEdit, model::appearance, secondary = true)
                }
                Screen.Dashboard -> {
                    if (state.project != null) Action("Requirements", state.mayEdit, model::requirements)
                    if (state.project != null) Action("Test cases", state.mayEdit, model::cases, secondary = true)
                    if (state.project != null) Action("Traceability", state.mayEdit, { model.trace() }, secondary = true)
                    if (state.project != null) Action("Manual runs", state.mayEdit, model::runs, secondary = true)
                    if (state.project != null) Action("Defects", state.mayEdit, model::defects, secondary = true)
                    if (state.project != null) Action("Regression", state.mayEdit, model::regression, secondary = true)
                    if (state.project != null) Action("Release readiness", state.mayEdit, model::readiness, secondary = true)
                    if (state.project != null) Action("Execution", state.mayEdit, model::execution, secondary = true)
                    if (state.project != null) Action("Reports", state.mayEdit, model::reports, secondary = true)
                if (state.reviewer) Action("Case reviews", state.mayEdit, { model.reviews() }, secondary = true)
                    if (state.project != null) Action("Project settings", state.mayEdit, model::settings, secondary = true)
                    Action("Switch project", state.mayEdit, model::projects, secondary = true)
                }
                Screen.Access -> {
                    if (state.member?.value?.state == "active") {
                        Action("Save access", state.maySave, {
                            if (state.access == GrantChange.revoked) confirmRevocation = true else model.save()
                        })
                    }
                    Action("Back to members", !state.busy, back, secondary = true)
                }
                Screen.Appearance -> {
                    Action("Save preferences", state.maySave && state.appearance != null, model::save)
                    Action("Reset to default", state.mayEdit && state.appearance != null,
                        { model.preview(Appearance()) }, secondary = true)
                }
                Screen.Create, Screen.Settings -> {
                    val create = state.screen == Screen.Create
                    if (create || (state.project?.administrator == true && state.settings != null)) {
                        val enabled = state.maySave && state.details.name.isNotBlank() &&
                            (!create || state.policy in state.session!!.governancePolicyIds)
                        Action(if (create) "Create project" else "Save changes", enabled, model::save)
                    }
                    if (create) Action("Cancel", !state.busy, back, secondary = true)
                    else Action("Sign out", !state.busy, { leave(model::signOut) }, secondary = true)
                }
                Screen.Requirements -> {
                    if (state.author) Action("New requirement", state.mayEdit && !state.offline, model::newRequirement)
                    Action("Back to dashboard", !state.busy, back, secondary = true)
                }
                Screen.Requirement -> {
                    val value = state.requirement?.value
                    if (state.author && value != null && value.head.state == "draft") {
                        val writable = state.mayEdit && !state.offline
                        Action("Submit for review", writable && value.submittable, model::submit)
                        Action(if (value.analysis == null) "Analyze" else "Analyze again", writable, model::analyze, secondary = true)
                    }
                    if (state.author && value != null) Action("Edit", state.mayEdit && !state.offline, model::editRequirement, secondary = true)
                    Action("Back to requirements", !state.busy, back, secondary = true)
                }
                Screen.Cases, Screen.Reviews, Screen.Trace, Screen.Readiness, Screen.Execution, Screen.Reports -> Action("Back to dashboard", !state.busy, back, secondary = true)
                Screen.BaselineImpact -> Action("Back to traceability", !state.busy, back, secondary = true)
                Screen.Impact -> Action("Back to baseline impact", !state.busy, back, secondary = true)
                Screen.Review -> Action(if (state.fromQueue && state.reviewer) "Back to case reviews" else "Back to test case",
                    !state.busy, back, secondary = true)
                Screen.Case -> {
                    val value = state.testCase?.value
                    if (state.author && value != null && value.archivedAt == null)
                        Action("Edit", state.mayEdit && !state.offline, model::editCase)
                    Action("Back to test cases", !state.busy, back, secondary = true)
                }
                Screen.CaseEdit -> {
                    val draft = state.caseDraft
                    Action("Save revision", state.maySave && draft != null && draft.title.isNotBlank() &&
                        draft.steps.all { it.action.isNotBlank() && it.expected.isNotBlank() }, model::save)
                    Action("Cancel", !state.busy, back, secondary = true)
                }
                Screen.RequirementEdit -> {
                    val draft = state.draft
                    Action(if (state.requirementId == null) "Create requirement" else "Save revision",
                        state.maySave && draft.title.isNotBlank() && draft.body.isNotBlank(), model::save)
                    Action("Cancel", !state.busy, back, secondary = true)
                }
                else -> Unit
            }
        }
    }
}

@Composable
private fun Search(filter: Filter, label: String, enabled: Boolean, search: (Filter) -> Unit) {
    val focus = LocalFocusManager.current
    var query by remember(filter.text) { mutableStateOf(filter.text) }
    fun apply(newest: Boolean) {
        focus.clearFocus()
        search(Filter(query.trim(), newest))
    }
    Panel(label) {
        OutlinedTextField(
            query, { query = it }, Modifier.fillMaxWidth(),
            label = { Text("Name") }, enabled = enabled, singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { apply(filter.newest) }),
        )
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TextButton({ apply(!filter.newest) }, Modifier.weight(1f), enabled = enabled) {
                Text(if (filter.newest) "Newest first ↓" else "Oldest first ↑")
            }
            Button({ apply(filter.newest) }, Modifier.weight(1f), enabled = enabled,
                shape = MaterialTheme.shapes.small) { Text("Search") }
        }
    }
}

@Composable
internal fun Entry(title: String, description: String, enabled: Boolean, action: () -> Unit) {
    Surface(
        Modifier.fillMaxWidth().clickable(enabled = enabled, role = Role.Button, onClick = action),
        shape = MaterialTheme.shapes.large, color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Row(Modifier.padding(16.dp).heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(title, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
                Secondary(description)
            }
            Text("›", Modifier.padding(start = 12.dp), color = MaterialTheme.colorScheme.primary,
                style = MaterialTheme.typography.headlineSmall)
        }
    }
}

internal fun LazyListScope.projectList(state: WorkspaceState, model: WorkspaceModel) {
    item { Search(state.filter, "Find a project", state.mayEdit, model::search) }
    val projects = state.projects ?: return
    item {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Assigned • ${projects.items.size}${if (projects.nextCursor != null) "+" else ""}",
                Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
            TextButton(model::refresh, enabled = state.mayEdit) { Text("Refresh") }
        }
    }
    if (projects.items.isEmpty()) item {
        Panel(if (state.filter.query == null) "No projects assigned" else "No matching projects") {
            Secondary(if (state.filter.query != null) "Try another name or clear the search."
                else if (state.session?.creationAllowed == true) "Create your first project to open a workspace."
                else "Ask your administrator for project access.")
        }
    }
    items(projects.items, key = { it.id }) { project ->
        Entry(project.name, project.roles.joinToString("  /  ") { it.display() }, state.mayEdit) { model.open(project.id) }
    }
    if (projects.nextCursor != null) item {
        Action("Load more projects", state.mayEdit, model::more, secondary = true)
    }
}

@Composable
internal fun DashboardDetails(state: WorkspaceState) {
    val project = state.project ?: return
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Panel(project.name) {
            project.description?.takeIf { it.isNotBlank() }?.let { Text(it) }
            Text("Project ID  ${project.id}", style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace)
            Secondary(project.roles.joinToString("  /  ") { it.display() })
        }
        val data = state.dashboard ?: return@Column
        Panel("Quality readiness") {
            Text(when (data.evaluationState) {
                "unevaluated" -> "Not evaluated"
                "evidence_available" -> "Evidence available"
                else -> "Evaluation unavailable"
            })
            Secondary("QRS unavailable • Policy pending")
        }
        Panel("Project totals") {
            Text("Requirements    ${data.requirementCount}")
            HorizontalDivider()
            Text("Test cases    ${data.caseCount}")
        }
    }
}

@Composable
internal fun ProjectDetails(state: WorkspaceState, model: WorkspaceModel, leave: (() -> Unit) -> Unit) {
    val create = state.screen == Screen.Create
    if (!create && state.settings == null) return
    val writable = create || state.project?.administrator == true
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Panel("Project name") {
            if (writable) OutlinedTextField(
                state.details.name, { model.editDetails(state.details.copy(name = it)) },
                Modifier.fillMaxWidth(), enabled = state.mayEdit, label = { Text("Name") }, singleLine = true,
                isError = state.field == "/name" || state.details.name.let { it.isNotEmpty() && it.isBlank() },
            ) else {
                Text(state.details.name)
                Secondary("Only project administrators can edit these details.")
            }
        }
        Panel("Description") {
            if (writable) OutlinedTextField(
                state.details.description.orEmpty(),
                { model.editDetails(state.details.copy(description = it.takeUnless(String::isEmpty))) },
                Modifier.fillMaxWidth(), enabled = state.mayEdit, label = { Text("Optional description") },
                minLines = 2, maxLines = 6, isError = state.field == "/description",
            ) else Text(state.details.description ?: "No description")
        }
        if (create) {
            Panel("Review policy") {
                Column(Modifier.selectableGroup()) {
                    state.session?.governancePolicyIds?.forEach { id ->
                        val name = if (id == "92f40fc9-ef27-466e-92b3-06a17c3ca3a7") "Independent review" else id
                        Option(name, state.policy == id, state.mayEdit) { model.choosePolicy(id) }
                    }
                }
                Secondary("Creating a workspace grants administrative access. It does not grant approval rights.")
            }
        } else {
            if (state.project?.administrator == true) {
                Entry("Project members", "Manage access, authorship and review", state.mayEdit) { leave(model::members) }
            }
            Text("Personal preferences", style = MaterialTheme.typography.titleSmall)
            Entry("Appearance", state.saved.summary(), state.mayEdit) { leave(model::appearance) }
        }
    }
}

internal fun LazyListScope.memberList(state: WorkspaceState, model: WorkspaceModel) {
    item { Search(state.memberFilter, "Find a project member", state.mayEdit, model::search) }
    val project = state.project ?: return
    val members = state.members ?: return
    val actor = state.session?.userId ?: return
    if (members.items.isEmpty()) item { Secondary("No matching members.") }
    items(members.items, key = { it.id }) { member ->
        val roles = if (member.state == "revoked") "Revoked" else member.roles.joinToString("  /  ") { it.display() }
        if (member.editableBy(project, actor)) {
            Entry(member.displayName, roles, state.mayEdit) { model.access(member.id) }
        } else {
            Panel(member.displayName) {
                Secondary(if (member.userId == actor) "You • $roles" else "$roles • Read only")
            }
        }
    }
    if (members.nextCursor != null) item { Action("Load more members", state.mayEdit, model::more, secondary = true) }
}

internal fun GrantChange.label(): String = when (this) {
    GrantChange.member -> "Member"
    GrantChange.author -> "Member and author"
    GrantChange.reviewer -> "Member and independent reviewer"
    GrantChange.integrator -> "Member and integrator"
    GrantChange.operator -> "Member and operator"
    GrantChange.tester -> "Member and tester"
    GrantChange.revoked -> "Revoke access"
    else -> "Unavailable"
}

@Composable
internal fun Option(label: String, selected: Boolean, enabled: Boolean, choose: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp)
            .selectable(selected, enabled, Role.RadioButton, onClick = choose),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected, null, enabled = enabled)
        Spacer(Modifier.width(12.dp))
        Text(label)
    }
}

@Composable
internal fun AccessChoices(state: WorkspaceState, model: WorkspaceModel) {
    val member = state.member?.value ?: return
    Panel(member.displayName) {
        if (member.state == "revoked") {
            Secondary("Access revoked. Reassignment requires an operator.")
        } else {
            Column(Modifier.selectableGroup()) {
                listOf(GrantChange.member, GrantChange.author, GrantChange.reviewer, GrantChange.tester, GrantChange.operator, GrantChange.integrator, GrantChange.revoked).forEach { choice ->
                    Option(choice.label(), state.access == choice, state.mayEdit) { model.changeAccess(choice) }
                }
            }
            Secondary("Only the selected member’s project access will change.")
        }
    }
}
