package com.qualivern.app

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp

@Composable
private fun Password(
    value: String, enabled: Boolean, onChange: (String) -> Unit, submit: () -> Unit,
) {
    OutlinedTextField(
        value, onChange, Modifier.fillMaxWidth(), enabled = enabled, singleLine = true,
        label = { Text("Password") }, visualTransformation = PasswordVisualTransformation(),
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
        keyboardActions = KeyboardActions(onDone = { submit() }),
    )
}

@Composable
internal fun PasswordLogin(state: WorkspaceState, model: WorkspaceModel, help: () -> Unit) {
    // Credentials never enter saved instance state, preferences or navigation arguments.
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    val focus = LocalFocusManager.current
    val canLogin = email.isNotBlank() && password.isNotEmpty() && !state.busy
    val submit: () -> Unit = {
        if (canLogin) {
            focus.clearFocus()
            model.login(email, password)
            password = ""
        }
    }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Panel("Work email") {
            OutlinedTextField(
                email, { email = it }, Modifier.fillMaxWidth(), enabled = !state.busy,
                isError = state.field == "/email", singleLine = true,
                label = { Text("Email address") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
            )
            Password(password, !state.busy, { password = it }, submit)
            Action("Sign in", canLogin, submit)
        }
        ProviderChoices(state, model)
        Panel("Account access") {
            Secondary("Contact your organization administrator for access or a password reset.")
            Action("Access assistance", true, help, secondary = true)
        }
    }
}

@Composable
internal fun ProviderChoices(state: WorkspaceState, model: WorkspaceModel) {
    val linking = state.session != null
    Panel(if (linking) "Linked accounts" else "Other sign-in methods") {
        Secondary(if (linking) "Confirm your password and authorize the provider in your browser. Linking keeps your current access."
            else "Use an account you previously linked in Sign-in methods.")
        for (provider in Provider.entries) {
            val enabled = state.providers?.get(provider) == true
            val linked = state.linked?.get(provider) == true
            val label = when {
                linked -> "${provider.label} linked"
                linking -> "Link ${provider.label}"
                else -> "Continue with ${provider.label}"
            }
            OutlinedButton(
                onClick = { model.choose(provider) }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                enabled = enabled && !state.busy && (!linking || (state.linked != null && !linked)),
                shape = MaterialTheme.shapes.small,
            ) {
                val icon = if (provider == Provider.Google) R.drawable.google else R.drawable.github
                Image(painterResource(icon), contentDescription = null, modifier = Modifier.size(24.dp).background(Color.White))
                Spacer(Modifier.width(10.dp))
                Text(label)
            }
        }
        if (state.providers == null) {
            if (!state.busy) Action("Retry sign-in options", true, model::providers, secondary = true)
        } else {
            val unavailable = Provider.entries.filter { !state.providers[it] }
            if (unavailable.isNotEmpty()) {
                Secondary("Unavailable until configured: ${unavailable.joinToString(" and ") { it.label }}.")
            }
        }
    }
}

@Composable
internal fun BrowserStep(state: WorkspaceState, model: WorkspaceModel) {
    var value by remember { mutableStateOf("") }
    val focus = LocalFocusManager.current
    val linking = state.session != null
    val valid = if (state.awaitingCode) value.matches(Regex("[A-Z2-9]{12}")) else value.isNotEmpty()
    val submit: () -> Unit = {
        if (valid && !state.busy) {
            focus.clearFocus()
            if (state.awaitingCode) model.completeBrowser(value) else model.startBrowser(value)
            value = ""
        }
    }
    Panel(if (state.awaitingCode) "Finish authorization" else "Confirm your account") {
        if (state.awaitingCode) {
            Secondary("Complete authorization in your browser. Paste the 12-character code here. Only use a code from the browser you just opened.")
            OutlinedTextField(
                value, { value = it.filterNot(Char::isWhitespace).uppercase() }, Modifier.fillMaxWidth(),
                label = { Text("One-time code") }, singleLine = true, enabled = !state.busy,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Ascii, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { submit() }),
            )
            Action(if (linking) "Confirm link" else "Finish sign-in", valid && !state.busy, submit)
        } else if (linking) {
            Secondary("Enter your Qualivern password to link this sign-in method to ${state.session.displayName}.")
            Password(value, !state.busy, { value = it }, submit)
            Action("Continue in browser", valid && !state.busy, submit)
        } else {
            Secondary("Opening your browser…")
        }
        Action("Cancel", !state.busy, { model.cancelBrowser() }, secondary = true)
    }
}
