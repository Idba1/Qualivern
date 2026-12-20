package com.qualivern.app

import android.os.Bundle
import android.content.ActivityNotFoundException
import android.content.Intent
import androidx.core.net.toUri
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.luminance
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory

class MainActivity : ComponentActivity() {
    private val model by viewModels<WorkspaceModel> {
        viewModelFactory {
            initializer { WorkspaceModel(WorkspaceRepository(workspaceApi()), LocalAppearance(applicationContext)) }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val state by model.state.collectAsStateWithLifecycle()
            val tokens = rememberTheme(state.saved)
            LaunchedEffect(tokens.scheme.surface) {
                val transparent = android.graphics.Color.TRANSPARENT
                val style = if (tokens.scheme.surface.luminance() < .5f) SystemBarStyle.dark(transparent)
                    else SystemBarStyle.light(transparent, android.graphics.Color.BLACK)
                enableEdgeToEdge(style, style)
            }
            LaunchedEffect(state.launchUrl) {
                val url = state.launchUrl ?: return@LaunchedEffect
                model.browserOpened()
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, url.toUri()).addCategory(Intent.CATEGORY_BROWSABLE))
                } catch (_: ActivityNotFoundException) {
                    model.cancelBrowser("A web browser is required. Install or enable your browser.")
                } catch (_: SecurityException) {
                    model.cancelBrowser("Your device prevented opening the browser.")
                }
            }
            QualivernTheme(tokens) {
                Workspace(state, model)
            }
        }
    }

    override fun onResume() {
        super.onResume()
        model.resume()
    }
}
