package com.qualivern.app

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.time.ZoneId
import java.time.format.DateTimeFormatter

@Composable
internal fun Workspace(state: WorkspaceState, model: WorkspaceModel) {
    var help by remember { mutableStateOf(false) }
    var discard by remember(state.screen, state.session?.userId) { mutableStateOf<(() -> Unit)?>(null) }
    val leave: (() -> Unit) -> Unit = { next ->
        if (state.dirty || state.uncertain) discard = next else next()
    }
    val back: () -> Unit = {
        if (!state.busy) {
            if (state.provider != null) model.cancelBrowser() else leave(model::back)
        }
    }
    BackHandler(state.screen != Screen.Projects || state.provider != null) { back() }
    val signedIn = state.session != null
    var requested by remember(signedIn) { mutableStateOf(false) }
    LaunchedEffect(signedIn, state.busy) {
        if (!signedIn && !state.busy && !requested && state.providers == null) {
            requested = true
            model.providers()
        }
    }
    if (help) AlertDialog(
        onDismissRequest = { help = false },
        title = { Text("Access assistance") },
        text = { Text("Use your provisioned work email and password. An administrator can help with access or a reset. Link a provider under Sign-in methods before using it to sign in.") },
        confirmButton = { TextButton(onClick = { help = false }) { Text("Close") } },
    )
    discard?.let { next ->
        AlertDialog(
            onDismissRequest = { discard = null },
            title = { Text(if (state.uncertain) "Leave without confirmation?" else "Discard changes?") },
            text = { Text(if (state.uncertain) "This change may already be saved. Check the server before resubmitting." else "Your unsaved edits will be lost.") },
            confirmButton = { TextButton(onClick = { discard = null; next() }) { Text("Leave") } },
            dismissButton = { TextButton(onClick = { discard = null }) { Text("Stay") } },
        )
    }

    val colors = MaterialTheme.colorScheme
    BoxWithConstraints(
        Modifier.fillMaxSize().background(colors.background)
            .windowInsetsPadding(WindowInsets.safeDrawing),
        contentAlignment = Alignment.TopCenter,
    ) {
        val largeText = LocalDensity.current.fontScale > 1.3f
        val pinned = maxHeight >= 560.dp && !largeText
        val preview = signedIn && state.screen == Screen.Appearance && state.appearance != null
        Column(Modifier.widthIn(max = 720.dp).fillMaxSize()) {
            Header(state, model, back, { help = true }, leave)
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (preview && pinned) {
                Box(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) { AppearancePreview(state) }
            }
            key(state.session?.userId, state.screen, state.projectId, state.requirementId, state.caseId, state.provider, state.awaitingCode) {
                LazyColumn(
                    Modifier.weight(1f).fillMaxWidth(),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 20.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    if (!preview) item { Title(state) }
                    if (preview && !pinned) item { AppearancePreview(state) }
                    item { Feedback(state, model) }
                    when {
                        state.provider != null -> item { BrowserStep(state, model) }
                        !signedIn -> item { PasswordLogin(state, model, { help = true }) }
                        state.screen == Screen.Projects -> projectList(state, model)
                        state.screen == Screen.Members -> memberList(state, model)
                        state.screen == Screen.Dashboard -> item { DashboardDetails(state) }
                        state.screen == Screen.Create || state.screen == Screen.Settings ->
                            item { ProjectDetails(state, model, leave) }
                        state.screen == Screen.Access -> item { AccessChoices(state, model) }
                        state.screen == Screen.Appearance -> item { AppearanceForm(state, model) }
                        state.screen == Screen.Account -> item { ProviderChoices(state, model) }
                        state.screen == Screen.Requirements -> requirementList(state, model)
                        state.screen == Screen.Requirement -> item { RequirementDetails(state, model) }
                        state.screen == Screen.RequirementEdit -> item { RequirementEditor(state, model) }
                        state.screen == Screen.Cases -> caseList(state, model)
                        state.screen == Screen.Case -> item { CaseDetails(state, model) }
                        state.screen == Screen.CaseEdit -> item { CaseEditor(state, model) }
                        state.screen == Screen.Reviews -> reviewList(state, model)
                        state.screen == Screen.Review -> item { ReviewDetails(state, model) }
                        state.screen == Screen.Trace -> traceList(state, model)
                        state.screen == Screen.BaselineImpact -> baselineImpactList(state, model)
                        state.screen == Screen.Impact -> item { ImpactDetails(state, model) }
                        state.screen == Screen.Runs -> runList(state, model)
                        state.screen == Screen.Run -> item { RunDetails(state, model) }
                        state.screen == Screen.Defects -> defectList(state, model)
                        state.screen == Screen.Defect -> item { DefectDetails(state, model) }
                        state.screen == Screen.Regression -> regressionList(state, model)
                        state.screen == Screen.Scope -> item { ScopeDetails(state, model) }
                        state.screen == Screen.Readiness -> readinessList(state, model)
                        state.screen == Screen.Execution -> executionList(state, model)
                        state.screen == Screen.Reports -> reportList(state, model)
                        state.screen == Screen.Report -> item { ReportDetails(state, model) }
                    }
                    if (!pinned && signedIn) item { ScreenActions(state, model, back, leave) }
                }
            }
            if (pinned && signedIn) ScreenActions(state, model, back, leave)
        }
    }
}

@Composable
private fun Header(
    state: WorkspaceState, model: WorkspaceModel, back: () -> Unit, help: () -> Unit,
    leave: (() -> Unit) -> Unit,
) {
    val signedIn = state.session != null
    val top = state.screen == Screen.Projects && state.provider == null
    Row(
        Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surface)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        val label = when { !top -> "Back"; signedIn -> "Account"; else -> "Help" }
        OutlinedButton(
            onClick = { when { !top -> back(); signedIn -> model.account(); else -> help() } },
            modifier = Modifier.heightIn(min = 48.dp), enabled = !state.busy,
            shape = MaterialTheme.shapes.medium, contentPadding = PaddingValues(horizontal = 12.dp),
        ) { Text(label) }
        Text(
            if (state.screen == Screen.Appearance) "Appearance" else "Qualivern",
            modifier = Modifier.weight(1f), fontSize = 20.sp, fontWeight = FontWeight.SemiBold,
            color = if (state.screen == Screen.Appearance) MaterialTheme.colorScheme.onSurface
                else presets.getValue("indigo").base(state.saved.night(androidx.compose.foundation.isSystemInDarkTheme())),
        )
        if (signedIn && state.provider == null) {
            TextButton(
                onClick = { if (top) leave(model::signOut) else model.refresh() },
                enabled = state.mayEdit,
                contentPadding = PaddingValues(horizontal = 4.dp),
            ) { Text(if (top) "Sign out" else "Refresh") }
        }
    }
}

@Composable
private fun Title(state: WorkspaceState) {
    val title = when {
        state.provider != null -> (if (state.session == null) "Sign in with " else "Link ") + state.provider.label
        state.session == null -> "Sign in"
        else -> state.screen.title
    }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(when {
            state.screen.requirementArea -> "M02   /   Requirement Intelligence"
            state.screen.caseArea -> "M03   /   Hybrid Test Generator"
            state.screen == Screen.Reviews || state.screen == Screen.Review -> "M05   /   Independent Review"
            state.screen == Screen.Trace || state.screen == Screen.BaselineImpact || state.screen == Screen.Impact ->
                "M06   /   Requirement Traceability"
            state.screen == Screen.Runs || state.screen == Screen.Run -> "M07   /   Manual Testing"
            state.screen == Screen.Defects || state.screen == Screen.Defect -> "M09   /   Bug Reporter"
            state.screen == Screen.Regression || state.screen == Screen.Scope -> "M12   /   Regression Testing"
            state.screen == Screen.Readiness -> "M10   /   Release Readiness"
            state.screen == Screen.Reports || state.screen == Screen.Report -> "M16   /   Report Generation"
            else -> "M01   /   Project Workspace"
        }, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
        Text(title, Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineMedium)
        val badge = when {
            state.session == null -> "Pre-provisioned"
            state.screen == Screen.Projects -> state.session.displayName
            state.screen == Screen.Create -> "New workspace"
            state.screen == Screen.Account -> state.session.displayName
            (state.screen.requirementArea || state.screen.caseArea) && state.author -> "Author"
            state.reviewer -> "Independent reviewer"
            state.project?.administrator == true -> "Project administrator"
            state.project != null -> "Project member"
            else -> null
        }
        if (badge != null) Surface(
            shape = MaterialTheme.shapes.large, color = MaterialTheme.colorScheme.primaryContainer,
            contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        ) { Text(badge, Modifier.padding(horizontal = 14.dp, vertical = 10.dp), style = MaterialTheme.typography.titleSmall) }
    }
}

@Composable
private fun Feedback(state: WorkspaceState, model: WorkspaceModel) {
    Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        state.notice?.let { Text(it, color = LocalStatus.current.pass) }
        if (state.offline && state.session != null) {
            state.lastRead?.let {
                val time = DateTimeFormatter.ofPattern("MMM d, HH:mm").withZone(ZoneId.systemDefault()).format(it)
                Secondary("Last refreshed $time. Changes cannot be saved offline.")
            }
        }
        if (state.uncertain) {
            Secondary("Save unconfirmed. Retry the same change to check its result.")
            Action("Retry save", !state.busy, model::save)
        } else if (state.conflict && !state.offline) {
            Panel("Review the latest saved version") {
                when (state.screen) {
                    Screen.Settings -> state.settings?.value?.let { Text(it.name); Secondary(it.description.orEmpty()) }
                    Screen.Appearance -> Text(state.saved.summary())
                    Screen.Access -> Text(state.member?.value?.grant?.label().orEmpty())
                    Screen.RequirementEdit -> state.requirement?.value?.head?.let { Text(it.title); Secondary(it.body) }
                    else -> Unit
                }
                Secondary("Your draft is still below. Review it before saving.")
                Action("Keep my draft", !state.busy, { model.resolve(true) })
                Action("Use saved version", !state.busy, { model.resolve(false) }, secondary = true)
            }
        } else if (state.session != null && state.error != null && state.provider == null) {
            Action("Refresh", !state.busy, model::refresh, secondary = true)
        }
    }
}

@Composable
internal fun Panel(title: String, content: @Composable ColumnScope.() -> Unit) {
    Surface(
        modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(14.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
            content()
        }
    }
}

@Composable
internal fun Secondary(value: String) {
    Text(value, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
internal fun Action(label: String, enabled: Boolean, click: () -> Unit, secondary: Boolean = false) {
    val modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
    val shape = MaterialTheme.shapes.small
    if (secondary) OutlinedButton(onClick = click, modifier = modifier, enabled = enabled, shape = shape) { Text(label) }
    else Button(onClick = click, modifier = modifier, enabled = enabled, shape = shape) { Text(label) }
}
