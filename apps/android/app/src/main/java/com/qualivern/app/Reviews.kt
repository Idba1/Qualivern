package com.qualivern.app

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.jsonPrimitive

@Serializable
data class ReviewQueue(val items: List<CaseReview>, val total: Int, val nextCursor: String?)

@Serializable
data class CaseReview(
    val id: String, val caseId: String, val caseCode: String, val title: String, val caseVersionId: String,
    val caseRevision: Int, val contentHash: String, val validationId: String, val baselineId: String,
    val validationOutcome: String, val snapshotHash: String, val current: Boolean, val submittedByName: String,
    val submittedAt: String, val state: String, val decision: CaseDecision?,
)

@Serializable
data class CaseDecision(val outcome: String, val reason: String, val reviewerName: String, val decidedAt: String)

@Serializable
data class Assessment(
    val findingOrdinal: Int, val interpretation: String, val evidence: String, val reason: String,
    val reviewerName: String, val createdAt: String,
)

@Serializable
data class CaseReviewDetail(
    val review: CaseReview, val proposed: CaseRevision, val previous: CaseRevision?, val generationMethod: String,
    val validation: Validation, val evidenceComplete: Boolean, val canReview: Boolean, val canApprove: Boolean,
    val assessments: List<Assessment>,
) {
    val remaining get() = if (!evidenceComplete) emptyList() else validation.findings.orEmpty().filter { finding ->
        finding.classification == "held" && assessments.none { it.findingOrdinal == finding.ordinal }
    }
    val eligible get() = evidenceComplete && canApprove && validation.current && validation.outcome == "clear"
}

private fun String.validReason() = isNotBlank() && length <= 2000

@Serializable
data class AssessmentInput(val findingOrdinal: Int, val interpretation: String, val evidence: String, val reason: String) {
    val valid get() = interpretation.validReason() && evidence.validReason() && reason.validReason()
}

@Serializable
data class CaseDecisionInput(val outcome: String, val reason: String, val confirmedReason: String? = null) {
    fun validFor(detail: CaseReviewDetail) = reason.validReason() && when (outcome) {
        "approved" -> detail.eligible && confirmedReason == reason
        "returned", "rejected" -> confirmedReason == null
        else -> false
    }
}

sealed interface ReviewCommand {
    data class Submit(val validationId: String, val caseVersionId: String) : ReviewCommand
    data class Assess(val reviewId: String, val input: AssessmentInput) : ReviewCommand
    data class Decide(val reviewId: String, val input: CaseDecisionInput) : ReviewCommand
}

private val filters = mapOf(null to "All pending", "clear" to "Ready for review", "held" to "Assessment only")
private val choices = mapOf("returned" to "Request changes", "rejected" to "Reject", "approved" to "Approve")
private fun String.timestamp() = take(16).replace('T', ' ') + " UTC"

internal fun LazyListScope.reviewList(state: WorkspaceState, model: WorkspaceModel) {
    item {
        Secondary("Pending submissions you can review. Cases you contributed to are excluded.")
        Column(Modifier.selectableGroup()) {
            filters.forEach { (filter, title) ->
                Option(title, state.reviewFilter == filter, state.mayEdit) { model.reviews(filter) }
            }
        }
    }
    val page = state.queue ?: return
    item {
        Text(if (page.total == 1) "1 pending review" else "${page.total} pending reviews",
            style = MaterialTheme.typography.titleMedium)
        if (page.items.isEmpty()) Secondary("No pending cases match this view.")
    }
    items(page.items, key = { it.id }) { item ->
        Entry("${item.caseCode} • ${item.title}",
            "Revision ${item.caseRevision} • ${filters[item.validationOutcome]} • ${item.submittedByName} • ${item.submittedAt.timestamp()}",
            state.mayEdit) { model.openReview(item.id) }
    }
    if (page.nextCursor != null) item { Action("Load more reviews", state.mayEdit, model::more, secondary = true) }
}

@Composable
private fun CompareRevision(title: String, value: CaseRevision, previous: CaseRevision? = null) {
    Panel("$title • revision ${value.revision}") {
        Text(value.title, style = MaterialTheme.typography.titleMedium)
        Secondary("${value.origin.display()} • ${value.category.display()} • Source revision ${value.sourceRevision}")
        Secondary("Priority ${value.priority ?: "not set"} • Preconditions ${value.preconditions ?: "none"}")
        value.steps.forEachIndexed { index, step ->
            HorizontalDivider()
            val before = previous?.steps?.getOrNull(index)
            if (previous != null && before != step) Secondary(if (before == null) "Added" else "Changed")
            Text("${step.ordinal}. ${step.action}", style = MaterialTheme.typography.titleSmall)
            step.testData.forEach { Secondary("${it.name} • ${it.value}") }
            Text("Expected • ${step.assertion.expected}")
            step.assertion.predicate?.get("expects")?.jsonPrimitive?.content?.let { Secondary("Claim • ${it.display()}") }
            step.assertion.sources.forEach { Secondary("“${it.text}” • ${it.kind.display()} • span ${it.start}–${it.end}") }
        }
    }
}

@Composable
internal fun ReviewDetails(state: WorkspaceState, model: WorkspaceModel) {
    val saved = state.review ?: return
    val detail = saved.value
    val review = detail.review
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Panel("${review.caseCode} • ${review.state.display()}") {
            Secondary("Submitted by ${review.submittedByName} • ${review.submittedAt.timestamp()}")
            Secondary("Generation ${detail.generationMethod} • Baseline ${review.baselineId.take(12)}")
            Secondary("Snapshot ${review.snapshotHash.take(16)}")
            if (!review.current) Text("Historical review. The case or baseline changed.")
            if (!detail.evidenceComplete) Text("Incomplete evidence. Approval is unavailable.")
            review.decision?.let {
                Text("${it.outcome.display()} by ${it.reviewerName} • ${it.decidedAt.timestamp()}")
                Text(it.reason)
            }
            if (state.fromQueue) Action("Open test case", state.mayEdit, { model.openCase(review.caseId) }, secondary = true)
        }
        if (detail.previous == null) Secondary("This is the first revision.")
        else CompareRevision("Previous", detail.previous)
        CompareRevision("Submitted", detail.proposed, detail.previous)
        Panel("Validation evidence") {
            val result = detail.validation
            Text("Attempt ${result.attempt} • ${result.label}")
            Secondary("${result.method} • ${result.requestedByName.orEmpty()} • ${result.createdAt.timestamp()}")
            result.findings.orEmpty().forEach { FindingDetails(it) }
            Secondary("AI advice is disabled until a model route is approved.")
        }
        detail.assessments.forEach {
            Panel("Human assessment • finding ${it.findingOrdinal}") {
                Secondary("${it.reviewerName} • ${it.createdAt.timestamp()}")
                Text("Interpretation • ${it.interpretation}")
                Text("Evidence • ${it.evidence}")
                Text("Reason • ${it.reason}")
            }
        }
        if (detail.canReview && state.reviewer) key(saved.tag) {
            if (review.validationOutcome == "held") Secondary("Assessment only. A human note cannot clear a hold.")
            if (detail.remaining.isNotEmpty()) AssessmentForm(detail.remaining, state.canReview, model)
            DecisionForm(detail, state.canReview, model)
        }
    }
}

@Composable
internal fun ReviewField(title: String, value: String, enabled: Boolean, update: (String) -> Unit) {
    OutlinedTextField(value, { if (it.length <= 2000) update(it) }, Modifier.fillMaxWidth(),
        enabled = enabled, label = { Text(title) }, minLines = 2)
}

@Composable
private fun AssessmentForm(findings: List<Finding>, enabled: Boolean, model: WorkspaceModel) {
    var ordinal by remember { mutableIntStateOf(findings.first().ordinal) }
    var note by remember(ordinal) { mutableStateOf(AssessmentInput(ordinal, "", "", "")) }
    Panel("Assess a held finding") {
        Column(Modifier.selectableGroup()) {
            findings.forEach {
                Option("Step ${it.step} • ${it.reasonCode.display()}", ordinal == it.ordinal, enabled) { ordinal = it.ordinal }
            }
        }
        ReviewField("Interpretation", note.interpretation, enabled) { note = note.copy(interpretation = it) }
        ReviewField("Evidence", note.evidence, enabled) { note = note.copy(evidence = it) }
        ReviewField("Assessment reason", note.reason, enabled) { note = note.copy(reason = it) }
        Action("Record assessment", enabled && note.valid, { model.assess(note) }, secondary = true)
    }
}

@Composable
private fun DecisionForm(detail: CaseReviewDetail, enabled: Boolean, model: WorkspaceModel) {
    var reason by remember { mutableStateOf("") }
    var confirm by remember(reason) { mutableStateOf<String?>(null) }
    Panel("Review decision") {
        ReviewField("Decision reason", reason, enabled) { reason = it }
        choices.forEach { (outcome, label) ->
            Action(label, enabled && reason.validReason() && (outcome != "approved" || detail.eligible),
                { confirm = outcome }, secondary = outcome != "approved")
        }
    }
    confirm?.let { outcome ->
        val review = detail.review
        val input = CaseDecisionInput(outcome, reason.trim(), reason.trim().takeIf { outcome == "approved" })
        AlertDialog(
            onDismissRequest = { confirm = null },
            title = { Text("${choices[outcome]} • ${review.caseCode} revision ${review.caseRevision}?") },
            text = { Text(input.reason, Modifier.verticalScroll(rememberScrollState())) },
            confirmButton = { TextButton({ confirm = null; model.decideCase(input) },
                enabled = enabled && input.validFor(detail)) { Text("Confirm") } },
            dismissButton = { TextButton({ confirm = null }) { Text("Cancel") } },
        )
    }
}
