package com.qualivern.app

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class ValidationInput(val caseVersionId: String)

@Serializable
data class ValidationList(val items: List<Validation>)

// Case detail and history return summaries. Only the create and detail endpoints include findings.
@Serializable
data class Validation(
    val id: String, val caseId: String, val caseVersionId: String, val attempt: Int, val caseRevision: Int,
    val sourceVersionId: String, val baselineId: String, val method: String, val origin: String, val outcome: String,
    val inputHash: String, val current: Boolean, val requestedByName: String?, val createdAt: String,
    val caseCode: String? = null, val findings: List<Finding>? = null, val advice: Advice? = null,
) {
    val label get() = when (outcome) {
        "clear" -> "No blocking findings"
        "blocked" -> "Blocked"
        "held" -> "Held for a person"
        else -> outcome.display()
    }

    fun requireDetail() {
        if (caseCode == null || findings.isNullOrEmpty() || origin != "deterministic" ||
            advice?.status != "disabled" || advice.items.isNotEmpty()) throw ApiError(502)
    }
}

@Serializable
data class Advice(val status: String, val reason: String, val items: List<JsonObject>)

@Serializable
data class Finding(
    val ordinal: Int, val step: Int?, val assertionId: String?, val clauseId: String?, val origin: String,
    @SerialName("class") val classification: String, val reasonCode: String, val blocking: Boolean,
    val evidence: FindingEvidence,
)

@Serializable
data class FindingEvidence(
    val expected: String? = null, val claim: Claim? = null, val sources: List<Citation> = emptyList(),
    val rules: List<FindingRule> = emptyList(), val values: List<String> = emptyList(),
    val testData: List<DataItem> = emptyList(),
    val sourceVersionId: String? = null, val approvedVersionId: String? = null, val ordinals: List<Int>? = null,
)

@Serializable
data class Citation(
    val clauseId: String, val kind: String, val text: String, val start: Int? = null, val end: Int? = null,
)

@Serializable
data class FindingRule(
    val id: String, val clauseId: String, val condition: String, val comparator: String, val threshold: String,
    val unit: String, val consequence: String, val otherwise: String?, val holds: Boolean? = null, val verdict: String? = null,
)

@Serializable
data class Claim(val value: String, val unit: String, val expects: String)

private val outcomes = mapOf(
    "consequence" to "Expect the consequence",
    "otherwise" to "Expect the alternative outcome",
    "not_consequence" to "Do not expect the consequence",
)

private val measuredInput = Regex("""(-?[0-9]{1,12}(?:\.[0-9]{1,6})?)\s+(.{1,40})""")

internal fun CaseStepInput.measuredValue() =
    testData.singleOrNull()?.let { measuredInput.matchEntire(it.value.trim())?.destructured }

@Composable
internal fun ClaimEditor(step: CaseStepInput, enabled: Boolean, change: (Claim?) -> Unit) {
    if (step.testData.size != 1) return
    val (value, unit) = step.measuredValue() ?: return Secondary("Use a number and unit, such as 3 seconds, to check a rule outcome.")
    Text("Rule outcome for $value $unit", style = MaterialTheme.typography.titleSmall)
    Secondary("Choose the outcome stated in your expected result. Without a new claim, changing the input or result removes the previous claim.")
    Column(Modifier.selectableGroup()) {
        Option("No new claim", step.claim == null, enabled) { change(null) }
        outcomes.forEach { (expects, label) ->
            Option(label, step.claim?.expects == expects, enabled) { change(Claim(value, unit, expects)) }
        }
    }
}

private fun Finding.reason() = when (reasonCode) {
    "validation_pending" -> "Validation pending. The verifier was unavailable. Run validation again before review."
    "no_steps" -> "The case has no steps."
    "step_order" -> "The step numbers are out of order."
    "missing_expected" -> "The step has no expected result."
    "missing_source" -> "The expected result cites no clause."
    "invalid_claim" -> "The claimed input value is not a number."
    "citation_mismatch" -> "The cited text or span no longer matches the frozen clause."
    "value_not_in_source" -> "The expected result uses a value missing from the cited evidence."
    "no_alternative_outcome" -> "The rule states no alternative outcome."
    "rule_contradicts" -> "The confirmed rule gives a different outcome for this input."
    "stale_source" -> "The case cites a revision that is no longer approved."
    "one_way_rule" -> "The rule states no outcome when the condition fails. A person must interpret it."
    "rule_not_confirmed" -> "The cited clause has no confirmed rule. A person must interpret it."
    "unit_mismatch" -> "The claimed unit differs from the rule unit. Values are never converted."
    "input_mismatch" -> "The claim needs one matching value and unit in the test data."
    "conflicting_sources" -> "The cited rules disagree for this input."
    "not_representable" -> "This expected result has no checkable claim. A person must interpret it."
    "rule_agrees" -> "The confirmed rule gives this outcome for this input."
    "verbatim_criterion" -> "The expected result repeats the cited acceptance criterion."
    else -> reasonCode.display()
}

@Composable
internal fun FindingDetails(item: Finding) {
    val step = item.step?.let { "Step $it" } ?: "Case structure"
    val evidence = item.evidence
    HorizontalDivider()
    Text("$step • ${item.classification.display()}" + if (item.blocking) " • Blocking" else "",
        style = MaterialTheme.typography.titleSmall)
    Text(item.reason())
    evidence.expected?.let { Text("Expected at validation: $it") }
    evidence.sources.forEach {
        val span = if (it.start != null && it.end != null) " • span ${it.start}–${it.end}" else ""
        Secondary("“${it.text}” • ${it.kind.display()} source$span")
    }
    evidence.claim?.let { Secondary("${it.value} ${it.unit} • ${outcomes[it.expects] ?: it.expects}") }
    evidence.testData.forEach { Secondary("${it.name}: ${it.value}") }
    evidence.rules.forEach {
        Secondary("Rule: ${it.condition} ${it.comparator} ${it.threshold} ${it.unit}, then ${it.consequence}" +
            (it.otherwise?.let { other -> ". Otherwise $other" } ?: ""))
        it.holds?.let { holds -> Secondary(if (holds) "Condition holds" else "Condition does not hold") }
    }
    if (evidence.values.isNotEmpty()) Secondary("Values without a source: ${evidence.values.joinToString()}")
}

@Composable
internal fun ValidationPanel(state: WorkspaceState, model: WorkspaceModel, case: TestCase) {
    val latest = case.latestValidation
    Panel("Validation") {
        Secondary("Checks each expected result against its cited text and confirmed rules. Only independent review can grant approval.")
        if (latest == null) Text("Not validated yet.")
        state.validation?.let { selected ->
            Text("Attempt ${selected.attempt} on revision ${selected.caseRevision} • ${selected.label}",
                style = MaterialTheme.typography.titleMedium)
            Secondary("${selected.method} • ${selected.createdAt.take(16).replace('T', ' ')} UTC" +
                (selected.requestedByName?.let { " • $it" } ?: ""))
            if (!selected.current) Text("This attempt is out of date. It cannot clear the current revision.",
                color = MaterialTheme.colorScheme.error)
            selected.findings.orEmpty().forEach { FindingDetails(it) }
        }
        Secondary("AI advice is disabled until a model route is approved.")
        if (state.author && case.archivedAt == null) {
            Action(if (latest == null) "Validate" else "Validate again", state.canValidate, model::validateCase)
            if (latest?.current == true) Secondary("The latest attempt already covers this revision and its sources.")
            if (latest?.current == true && case.reviewState == "draft" && state.validation?.id == latest.id) {
                when {
                    latest.outcome == "blocked" -> Secondary("Correct the blockers and validate a new revision before submitting.")
                    state.validation.findings.orEmpty().any { it.reasonCode == "stale_source" } ->
                        Secondary("Generate a case from the approved source before submitting.")
                    latest.outcome == "held" -> {
                        Secondary("A reviewer can assess held findings. This revision cannot be approved.")
                        Action("Submit for assessment", state.canSubmitReview, model::submitReview)
                    }
                    else -> Action("Submit for review", state.canSubmitReview, model::submitReview)
                }
            }
        }
        if (latest != null) {
            Action(if (state.attempts == null) "All attempts" else "Hide attempts", state.mayEdit,
                model::toggleAttempts, secondary = true)
            state.attempts?.forEach { item ->
                Action("Attempt ${item.attempt} • revision ${item.caseRevision} • ${item.label}" +
                    if (item.current) "" else " • Out of date",
                    state.mayEdit && state.validation?.id != item.id, { model.selectValidation(item.id) }, secondary = true)
            }
        }
    }
}
