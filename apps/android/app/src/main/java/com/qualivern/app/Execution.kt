package com.qualivern.app

import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Image
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.material3.OutlinedTextField
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.graphics.asImageBitmap
import kotlinx.serialization.Serializable

@Serializable data class JobInput(val action: String, val profile: String? = null, val caseVersionId: String? = null,
    val jobId: String? = null, val reason: String? = null)
@Serializable data class JobReceipt(val id: String)
@Serializable data class JobPicture(val png: String)
@Serializable data class JobChoice(val id: String, val label: String)
@Serializable data class JobRow(val id: String, val title: String, val state: String, val tag: String,
    val lines: List<String>, val actions: List<String>, val pictures: List<String>)
@Serializable data class JobBoard(val projectId: String, val profiles: List<JobChoice>, val cases: List<JobChoice>,
    val jobs: List<JobRow>) {
    fun permits(profile: String, version: String) = profiles.any { it.id == profile } && cases.any { it.id == version }
}

internal fun LazyListScope.executionList(state: WorkspaceState, model: WorkspaceModel) {
    val board = state.board ?: return
    val enabled = state.mayEdit && !state.offline
    item { Action("Refresh jobs", !state.busy, model::refresh, secondary = true) }
    if (board.profiles.isNotEmpty()) item {
        var profile by remember { mutableStateOf("") }
        var version by remember { mutableStateOf("") }
        Panel("Local profile") {
            board.profiles.forEach { Option(it.label, profile == it.id, enabled) { profile = it.id } }
            Text("Approved case")
            if (board.cases.isEmpty()) Secondary("No eligible case. This fixture checks “Confirmation shows the order number”.")
            board.cases.forEach { Option(it.label, version == it.id, enabled) { version = it.id } }
            Action("Queue run", enabled && board.permits(profile, version), { model.execute(JobInput("queue", profile, version)) })
        }
    }
    if (board.jobs.isEmpty()) item { Secondary("No jobs yet.") }
    items(board.jobs, key = { it.id }) { job ->
        Panel(job.title) {
            Text(job.state)
            Secondary(job.id)
            job.lines.forEach { Text(it) }
            var reason by remember(job.tag) { mutableStateOf("") }
            val deciding = "approve" in job.actions
            if (deciding) OutlinedTextField(reason, { reason = it.take(500) }, label = { Text("Review rationale") })
            job.actions.forEach { action ->
                Action(action.replaceFirstChar { it.uppercase() }, enabled && (!deciding || reason.isNotBlank()),
                    { model.execute(JobInput(action, jobId = job.id, reason = reason.takeIf { deciding }), job.tag.takeIf { it.isNotEmpty() }) }, secondary = true)
            }
            job.pictures.forEach { id ->
                val picture = state.picture?.takeIf { it.first == id }?.second
                if (picture != null) {
                    val image = remember(picture) {
                        val bytes = Base64.decode(picture.png, Base64.DEFAULT)
                        BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
                    }
                    image?.let { Image(it, "Failed checkout step") }
                } else Action("View screenshot", enabled, { model.picture(id) }, secondary = true)
            }
        }
    }
}
