# Qualivern research decision

**Verdict — Partially Supported.** The literature supports investigating the cost and accuracy of selective revalidation. The benefits of the proposed workflow remain unmeasured.

## Project gap

The project brief identifies software engineering students and junior developers who must turn prose into structured test cases. Consider a draft with a correct link to a refund story, an incorrect decision for an amount above the cap and an invented promise about when funds arrive. The author needs to know which result the story actually supports. After a cap change the reviewer needs to find the decision that changed without losing evidence for unaffected checks.

This is a plausible workflow problem. GuideGen (R26) documents the challenge of aligning multiple acceptance tests after edits, and Katalon (R19) warns authors to check generated results. Neither establishes local prevalence among DIU students. Verify the need by observing how participants justify an outcome, locate affected tests after a revision and reconcile missing information. Record effective existing practices and examples where no assistance is needed.

Existing workflows already generate linked drafts (R19), control approvals (R15), allow criterion edits (R17) and flag affected relationships (R22). The [comparison](competitor-analysis.md) records limitations such as selected-field triggers and replacement of edited criteria on regeneration. Qualivern proposes showing the effective clause, rule, revision difference and review decision next to the individual expectation. The practical test is whether this helps the intended users make better decisions at reasonable cost. Module count provides no evidence of research novelty.

## Research gap

**Version-Aware Assertion-Level Verification of AI-Generated Software Test Cases Using Requirement-Grounded Rules and Independent Human Review.**

A test can cite the right story and still predict the wrong outcome. A later edit can reverse only one of several expectations. Whole-test flags leave reviewers to locate that change. The question is whether comparing the truth of each atomic expectation under two approved rule versions reduces unnecessary review while preserving detection of stale and contradictory outcomes.

## Proposed contribution

Evaluate version-aware assertion verification for AI-generated acceptance tests under reviewer-approved, single-currency inclusive bounds. M02 records the decision table and exact clause revision. M03 generates examples and boundaries. M04 checks each atomic outcome, M05 adjudicates uncertainty independently and M06 compares old and new obligations with retained evidence. See [SRS](../requirements/SRS.md).

The [literature](literature-review.md) already covers oracle prediction and critique (R5, R8), interactive validation (R9), use-case change impact (R4), variable-level change analysis (R25) and guidance for adapting acceptance tests (R26). Later work addresses business-rule oracles (R27) and verifies generated tests against a reference implementation (R28). The narrow contribution is a paired evaluation of selective, pre-execution review against both case-level flags and clause links alone. The review does not establish worldwide priority.

### Worked test of the proposed distinction

Assume a reviewer confirms a complete rule for otherwise eligible refunds. Approve if and only if the amount is at most the cap. V1 sets BDT 5,000 and V2 sets BDT 10,000. A second unchanged clause requires a receipt. These are synthetic examples.

| Expected result | V1 assessment | V2 treatment |
|---|---|---|
| Approve BDT 6,000 | Contradicted by the cap rule. | Now consistent. Keep the original finding and require fresh review of the changed draft. |
| Reject BDT 6,000 | Supported. | Stale and contradicted. Hold the case and route this expectation for correction and independent reapproval. |
| Approve BDT 4,000 | Supported. | Same clause changed but truth did not. Retain a comparison record under the new revision. |
| Issue a receipt | Supported by the separate clause. | Unaffected sibling. Preserve the link. |
| Settle within one day | Unsupported because neither clause covers timing. | No new support. Request a source or remove the claim. |

If the rule says only that refunds are “normally allowed”, abstain and request clarification. A reviewer may discover missing eligibility conditions. An erroneous canonical rule can systematically block good outcomes or miss contradictions. The [protocol](evaluation-plan.md) scores both errors against independently annotated prose and reports holds separately. A stale flag is a temporal finding and can coexist with a contradiction.

| Question | Objective |
|---|---|
| RQ1 Does verification reduce unsupported outcomes versus direct and grounded generation? | Estimate paired error and coverage changes before human edits. |
| RQ2 Does revision-aware checking isolate changed truth values? | Compare stale recall, missed contradictions, false blocks and unnecessary flags against case and clause controls. |
| RQ3 What does independent review add? | Measure residual errors, time and fault detection after review. |

## Defence statement

I investigate whether locating the exact expectation whose truth changed saves reviewer effort without hiding obsolete tests. My contribution is a controlled comparison and auditable decision procedure for a limited rule family. Ambiguous prose, incomplete links and incorrect formalization can defeat it. A null result remains informative. See the [protocol](evaluation-plan.md).
