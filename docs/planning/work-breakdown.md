# Work breakdown and delivery board

The unit of work is a reviewable outcome. This is a proposed local planning structure for Qualivern. No person is assigned, issue published or task marked complete. One student may perform multiple development roles. An author cannot provide their own independent review.

## Academic work packages

The lead column identifies who would prepare the evidence. Approval authority follows the [decision log](../requirements/open-decisions.md). WP01–WP11 have an illustrative [capacity allocation](project-schedule.md). Acceptance requires evidence for the actual delivered scope.

| Package | Proposed lead | Predecessor or input | Deliverable and completion check |
|---|---|---|---|
| WP01 Scope and evidence | Student analyst | Proposal, handoffs, workshop and literature | Reconcile the proposal with all 17 modules and both platforms. Record initial academic priorities, decisions still open, source access limits, objectives and an evaluation rubric. Request academic review of changes. |
| WP02 Elicitation | Student analyst | Target-user hypotheses and approved contact process | Prepare neutral instruments and consent material. Only after clearance, collect actual responses and trace anonymized findings to proposed requirements. Report recruitment gaps. Instrument preparation alone does not complete data collection. |
| WP03 Mid-defense package | Student presenter | WP01 and current WP02 status | Map the overview, evidence, objectives, practical gap, feasibility, WBS, schedule, elicitation, SRS, UML and references to the current template. Rehearse the change example. Flag missing evidence and confirm the required format. |
| WP04 Architecture and setup | Developer | WP01 scope hypotheses for comparison, agreed scope and authorization for setup | Compare technologies, document decisions and specify shared API, data model, permission tests and both client layouts. Once authorized, demonstrate repeatable builds, isolated local setup, migration and restore checks. |
| WP05 Project and requirement revision | Developer | WP04 and relevant D1, D2, D4, D9 decisions | M01 and M02 on both clients. Show a protected project, editable draft, clarification, independent revision decision, concurrent save conflict and shared profile choices. Verify that a denied user cannot retrieve the project. |
| WP06 Generation and checking | Developer | WP05, applicable D3 terms and rule definitions | M03 and M04. Trace approved text to structured cases and assertion findings. Verify malformed output, boundaries and ambiguous clauses. Demonstrate permitted model generation separately from fixture-based checks. |
| WP07 Review and impact | Developer with independent reviewer | WP06, D2 and D3 | M05 and M06. Retrieve, edit, reject and approve cases with reasons. Show a stale assertion after a revision, an unaffected sibling and a denied self-approval. Check cross-client evidence after reload. |
| WP08 Quality verification | Tester | Checks start with WP04 and close against WP05–WP07 | Collect unit, integration, system and acceptance evidence. Repeat positive, alternate and denied workflows on both clients, test accessibility and recovery, and classify defects and unrun cases. |
| WP09 Pilot and study freeze | Research coordinator | Protocol drafted with WP01, reviewer availability, WP07 and approved study process before runs | Calibrate on material excluded from the holdout. Check label independence, cost, timing and data sufficiency. Version the corpus, prompts, rules, analysis and assignment plan before evaluation. |
| WP10 Comparative evaluation | Researcher and independent assessors | WP09 freeze and stable tested build from WP08 | Compare direct and grounded prompts with hybrid checking. Preserve raw, automatic and independently reviewed outcomes. Record missing evidence, disagreement and limits. If infeasible, submit a deviation report for review and leave the comparison open. |
| WP11 Final-defense package | Student presenter | WP08 evidence, WP10 status and agreed academic scope | Reconcile delivered scope, tests, AI disclosures, source versions, findings and limitations. Replay the demonstration using permitted data and verify that the examiner can distinguish live, recorded and illustrative evidence. |

## Product work beyond the core allocation

Retain these packages in the backlog. Each covers responsive web, native Android and a shared backend. Scheduling needs additional capacity or a separately agreed change. No target date follows from the existence of a design.

| Package | Proposed lead | Dependencies | Demonstrable result |
|---|---|---|---|
| WP12 Manual evidence | Tester and developer | WP07 and D4 | M07 records actual outcomes. M09 links a defect to a failed step and requires confirmation. Show failed upload recovery and no premature filing. |
| WP13 Execution services | Worker operator and developer | WP07, D4 and D6 | Isolated M08 browser and M11 API work, bounded M14 checks, masked inputs and verified cancellation or recovery. Test each permitted target independently. |
| WP14 Android lab | Lab operator | Approved worker contract, D4, D6 and D8 | M17 reserves a permitted device, runs an authorized build and protects screenshots and logs. Deny an expired reservation. This package is independent of building the Android client. |
| WP15 Change and repair | Reviewer and developer | WP07 and relevant run history, M08 failures for M13 | M12 records reviewed selection and baseline comparison. M13 verifies a proposed locator repair separately with unchanged assertions. |
| WP16 Delivery and reports | Integrator, release reviewer and analyst | Build or evidence records and D5–D7 per action | M15 associates authenticated events with a build. M10 shows evidence and policy status. M16 previews source-linked snapshots. Demonstrate denial of disabled scoring, overrides and restricted exports. |
| WP17 Production readiness | Operations owner | Product acceptance and release authority | Test controlled deployment and rollback, both complete client matrices, restore, monitoring, maintenance and distribution procedures. Record a release decision separately from academic assessment. |

## Kanban structure

| Column | Entry rule | Move when |
|---|---|---|
| Backlog | Package and intended outcome identified | Select one independently verifiable action with an assigned task ID. |
| Ready | Source, scope, allowed files, decisions and acceptance examples recorded | A responsible contributor accepts the work with the required authorization. |
| In progress | Work has begun within those boundaries | Implementation or documentation, self-check and diff are available for review. |
| Review | Evidence and reviewer request recorded | Relevant reviewer accepts it or returns specific corrections. AI review alone cannot close human approval. |
| Verification | Acceptance checks identified | Record the actual test environment and outcomes. Return failures to work in progress. |
| Done | Applicable evidence and approvals attached, commit and handover recorded | Reopen on a changed requirement, invalidated evidence or regression. |

Use a blocked flag on the existing card. Log the reason, decision owner, affected scope, next check and safe work that can continue. Start with one active implementation card per developer to limit context switching. During each weekly review, examine waiting time, unresolved decisions and the remaining effort forecast. Split a card when one dependency holds up unrelated work.

Each card should identify the package, task ID, objective, requirement and acceptance IDs from the [traceability matrix](../requirements/requirements-traceability-matrix.md), actor, web and Android impact, API impact, decision dependencies, effort estimate, actual hours, reviewers, redacted evidence, Git reference and next action. No external board or remote issue is required to use this structure.
