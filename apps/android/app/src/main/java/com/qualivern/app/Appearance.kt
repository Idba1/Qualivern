package com.qualivern.app

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

internal fun String.display() = split("_").joinToString(" ") { it.replaceFirstChar(Char::uppercaseChar) }

internal fun Appearance.summary() = listOf(mode, accent, background).joinToString("   /   ") { it.display() } +
    if (deviceColor) "   /   Device color" else ""

@Composable
internal fun AppearancePreview(state: WorkspaceState) {
    val tokens = rememberTheme(state.preview)
    QualivernTheme(tokens) {
        Surface(
            color = tokens.scheme.background, contentColor = tokens.scheme.onBackground,
            shape = MaterialTheme.shapes.large, border = BorderStroke(1.dp, tokens.scheme.outlineVariant),
        ) {
            Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Live preview", style = MaterialTheme.typography.titleSmall)
                Surface(
                    color = tokens.scheme.surface, shape = MaterialTheme.shapes.large,
                    border = BorderStroke(1.dp, tokens.scheme.outlineVariant),
                ) {
                    Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(state.project?.name?.take(60) ?: "Project workspace", style = MaterialTheme.typography.titleMedium)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                            Text("Passed", color = tokens.status.pass, style = MaterialTheme.typography.labelLarge)
                            Text("Pending", color = tokens.status.pending, style = MaterialTheme.typography.labelLarge)
                            Text("Failed", color = tokens.status.fail, style = MaterialTheme.typography.labelLarge)
                        }
                        Text(
                            "View results", Modifier.fillMaxWidth().background(tokens.scheme.primary, MaterialTheme.shapes.small)
                                .padding(8.dp), textAlign = TextAlign.Center, color = tokens.scheme.onPrimary,
                            style = MaterialTheme.typography.titleSmall,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun Segments(values: List<String>, current: String, enabled: Boolean, change: (String) -> Unit) {
    @Composable fun Choice(value: String, modifier: Modifier) {
        val selected = current == value
        val colors = MaterialTheme.colorScheme
        Box(
            modifier.heightIn(min = 48.dp)
                .background(if (selected) colors.primary else colors.surfaceVariant, MaterialTheme.shapes.medium)
                .selectable(selected, enabled, Role.RadioButton, onClick = { change(value) }),
            contentAlignment = Alignment.Center,
        ) {
            Text(value.display(), Modifier.padding(4.dp), style = MaterialTheme.typography.labelLarge,
                textAlign = TextAlign.Center, color = if (selected) colors.onPrimary else colors.onSurface)
        }
    }
    if (LocalDensity.current.fontScale > 1.35f) {
        Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            values.forEach { Choice(it, Modifier.fillMaxWidth()) }
        }
    } else {
        Row(Modifier.selectableGroup(), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
            values.forEach { Choice(it, Modifier.weight(1f)) }
        }
    }
}

@Composable
internal fun AppearanceForm(state: WorkspaceState, model: WorkspaceModel) {
    if (state.appearance == null) return
    val draft = state.preview
    val tokens = rememberTheme(draft)
    val night = draft.night(androidx.compose.foundation.isSystemInDarkTheme())
    val enabled = state.mayEdit
    Panel("Theme mode") {
        Segments(listOf("system", "light", "dark"), draft.mode, enabled) { model.preview(draft.copy(mode = it)) }
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp)
                .toggleable(draft.deviceColor, enabled, Role.Switch, onValueChange = {
                    model.preview(draft.copy(deviceColor = it))
                }),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Device color", Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
            Switch(draft.deviceColor, onCheckedChange = null, enabled = enabled)
        }
        Secondary(if (tokens.fallback) "Device color is unavailable or has insufficient contrast. Using your selected accent."
            else "Use supported device colors. Your accent stays as the fallback.")
        Text("Accent color", style = MaterialTheme.typography.titleMedium)
        val columns = if (LocalDensity.current.fontScale > 1.3f) 1 else 2
        Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            presets.keys.chunked(columns).forEach { pair ->
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    pair.forEach { name ->
                        val selected = name == draft.accent
                        val colors = MaterialTheme.colorScheme
                        Surface(
                            Modifier.weight(1f).selectable(selected, enabled, Role.RadioButton,
                                onClick = { model.preview(draft.copy(accent = name)) }),
                            shape = MaterialTheme.shapes.medium, color = colors.surface,
                            border = BorderStroke(if (selected) 2.dp else 1.dp,
                                if (selected) colors.primary else colors.outline),
                        ) {
                            Row(Modifier.heightIn(min = 48.dp).padding(horizontal = 10.dp),
                                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Box(Modifier.size(24.dp).background(presets.getValue(name).base(night), CircleShape),
                                    contentAlignment = Alignment.Center) {
                                    if (selected) Text("✓", color = tokens.scheme.onPrimary, style = MaterialTheme.typography.titleSmall)
                                }
                                Text(name.display(), style = MaterialTheme.typography.titleSmall)
                            }
                        }
                    }
                }
            }
        }
        Text("Background", style = MaterialTheme.typography.titleMedium)
        Segments(listOf("default", "soft_tint", "minimal"), draft.background, enabled) {
            model.preview(draft.copy(background = it))
        }
        Secondary("These preferences apply across your projects.")
        if (state.dirty) TextButton({ model.preview(state.saved) }, enabled = enabled) { Text("Discard changes") }
    }
}
