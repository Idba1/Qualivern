# Qualivern • Mid-defense content notes

Use with the [workshop crosswalk](workshop-compliance.md). This is a speaker and evidence guide for the standard committee template. Historical proposals retain the name TestPilot. The current product is Qualivern. Dates and deliverables below describe a proposed study.

## Overview, problem and proposed solution • p. 3

A student receives the story “refund requests within the limit may be approved.” What is the limit? Does eligibility guarantee approval? A test that predicts approval might look complete while silently answering both questions. After a policy change, the student must identify which expected results still hold.

The submitted proposal (§§1, 3, 5.2) identifies students learning testing and junior developers who translate short requirements into preconditions, inputs, steps and outcomes. It anticipates omissions of invalid and boundary cases and difficulty keeping reviewable records. R3 documents indicators of problematic wording. R8 gives evidence of wrong generated oracles in a different, code-based setting. These motivate investigation. They do not measure prevalence or effort among DIU students. Test those assumptions through [elicitation](../requirements/elicitation-plan.md).

The proposed workflow asks the author to clarify missing conditions and obtain a baseline. It combines model suggestions with explicit boundary examples, keeps each expected result linked to its source and records the reason for a human decision. A changed baseline triggers a comparison and appropriate reapproval. The purpose is to make test design reviewable and reusable within the project.

## Objectives and evidence • p. 4

**General objective.** Design, implement and evaluate a supervised workflow that converts short functional requirements into structured, traceable tests, with both responsive web and native Android clients.

| ID | Specific objective | Verification method and evidence expected |
|---|---|---|
| O1 | Define and check the input, scenario and case schema against target users' tasks. | Map document and consented observations to fields, report unresolved conflicts and count valid, invalid and missing-field fixtures accepted or rejected. FR-M02–M04. |
| O2 | Preserve projects, revisions and approved cases on both clients. | Perform paired create, edit, save, reopen, deny and offline scenarios. Compare stored identifiers, order, review status and failed access attempts. FR-M01, FR-M05 and QR-01. |
| O3 | Generate applicable scenarios without fabricating unspecified conditions. | Compare same-model direct and grounded drafts on field completeness, checklist coverage by category, unsupported outcomes, duplicate proportion, retries and omissions. FR-M02–M04. |
| O4 | Evaluate clause-level contradiction and change detection. | Replay identical labeled assertions and paired revisions. Measure precision, recall, F1, missed contradictions, false blocks, stale recall and unnecessary flags against blanket review. FR-M04, FR-M06, QR-06. |
| O5 | Quantify the contribution and cost of independent review. | Compare unchanged raw, automatically retained and human-reviewed snapshots, reporting residual errors, abstentions, reviewer minutes, task completion and retrieval difficulties. FR-M05. |
| O6 | Demonstrate reproducibility and disclose limitations. | Reconcile each claimed feature to a test result or explicit gap. Supply schema, source revision, reproducible inputs, model settings, cost and failure records, evaluation report and demo. Mutation outcomes only if separately authorized. |

Count a complete case only when every applicable field has a usable value. Mark required fields before scoring. Duplicate review groups equivalent preconditions, input partitions, actions and outcomes within a requirement. Count repeats after the first, divide by total cases and adjudicate disagreements. For usefulness, distinguish independent completion, assisted completion and inability to complete a review/edit/retrieval task. Keep elicitation separate from post-implementation evaluation.

## Project gap • p. 5

The practical question for a learner is “How do I justify this expected result today and find it again when the rule changes?” Existing tools address parts of this task. Use the [comparison and its dates](../research/competitor-analysis.md) and [source register](../research/references.md) for the claim boundaries.

| Documented capability | Remaining question for this audience | Proposed response |
|---|---|---|
| BrowserStack accepts additional generation inputs (R13) and PractiTest supports refinement (R15). | Can a novice distinguish a plausible guess from a specified outcome? The release notes do not measure this task. | Display the exact clause, revision and unresolved assumption beside each outcome. |
| mabl allows editing visual assertion criteria (R17). | Can the reviewer justify a business-rule value separately from screen appearance? Visual criteria alone do not answer this. | Compare input and outcome to a confirmed predicate, retain the reason and support manual review. |
| Jama Connect supports suspect links (R22) and Xray summarizes coverage (R23). | How many linked expectations genuinely require attention after a rule edit? Trace status alone does not give a measured answer for these examples. | Separate stale, uncertain and unaffected expectations and measure the review burden. |

No inference of product absence follows from documentation silence. The workflow's value to these users remains a hypothesis. Do not present the module count as novelty.

## Research gap • p. 5 speaker notes

**Version-Aware Assertion-Level Verification of AI-Generated Software Test Cases Using Requirement-Grounded Rules and Independent Human Review.**

The [research question](../research/research-gap.md) is narrower than the product goal. For reviewer-confirmed, bounded rules, does selective checking reduce unnecessary review without missing changed outcomes? Compare direct generation, structured grounding and hybrid verification. Separate machine findings from human corrections and include a case-level change control. Prior traceability, impact, generation and oracle work make a broad invention claim untenable. Verdict **Partially Supported**. The [protocol](../research/evaluation-plan.md) includes adverse outcomes and inconclusive results.

## Scope, feasibility and schedule • pp. 6–9

Explain the [proposal-to-product delta](scope-reconciliation.md). Start with the shared workspace and M02–M06. Contrast the full two-client design with the proposed assessed subset. Present the [cost assumptions](../planning/feasibility-study.md), [work packages](../planning/work-breakdown.md) and [relative schedule](../planning/project-schedule.md). Explain how a missing reviewer, unavailable device or model outage alters the plan. Do not date milestones from idea selection.

## Users and elicitation • pp. 10–12

Present the [primary groups and secondary hypotheses](../requirements/target-users.md). Show one neutral incident question and the document-to-requirement trail. Until genuine evidence is collected, report first-round fieldwork as outstanding. Later add recruitment method, actual counts, conflicting observations and resulting changes without personal identifiers.

## Functional requirements and design • pp. 13–16

Show a linked example from the [SRS](../requirements/SRS.md) and [UML index](../diagrams/README.md). The author cannot grant independent approval. A passing format check cannot authorize execution.

1. The reviewer confirms an illustrative rule. Assuming all other conditions hold, a positive whole-BDT refund is approved **if and only if** it is at most BDT 5,000. Show 4,999, 5,000 and 5,001.
2. A draft expects approval at 6,000. M04 reports contradiction. A claim about settlement time has no supporting clause. An ambiguous exception goes to clarification.
3. The author corrects the result to rejection. A separate reviewer checks evidence. M06 records the source. V2 raises the inclusive cap to 10,000. The same rejection is now stale. Preserve an unrelated receipt assertion.
4. Show the blocked current case, the original historical decision, the proposed correction and fresh approval path. No live test execution is implied.

## Evidence and close • pp. 17–19

Cite the submitted proposal §§3–7, applicable design handoffs, workshop, academic sources and product records used on the slides. Provide the AI work log with human review status. Expected outputs are a tested prototype within the agreed scope, an auditable requirements-to-test dataset, an evaluation report and explicit limitations. Neither the illustrative example nor these documents are experimental results. Close by seeking a decision on the assessed scope and acceptable evidence for the review study.
