# Qualivern • Software requirements specification

QV-001 • Candidate for review • Daffodil International University, Software Engineering, SQA and Testing. Structured around purpose, context, interfaces, behavior, quality constraints and verification per [29148 overview](../research/references.md) R24. No certification claimed.

## Purpose and scope

Students and junior developers convert prose into reviewed test cases saved by project. Analysts, testers, reviewers and operators trace changes through execution and reporting. The owner controls product scope and academic reviewers assess the defence. The 17 headings are confirmed owner scope on both clients. Detailed flows are proposals including where derived from static designs. C means confirmed by owner, P proposed, U unresolved in [decision log](open-decisions.md). No academic endorsement inferred. Historical aliases such as Automated Web Testing Engine, Explainable Release Readiness and Mobile App Testing Studio retain module numbers. Preserve 33 desktop and 43 Android module views as design baselines.

## Functional contracts

All actors require project permission except initial authentication. Successful mutations persist within the selected project. Read operations leave records unchanged. Alternatives require the same authorization checks and exceptions preserve prior confirmed state. Acceptance includes the stated main outcome and the additional check in each entry. See [permissions](permission-matrix.md) and [verification matrix](requirements-traceability-matrix.md).

### M01 - Project Workspace and Authentication

**FR-M01 · Proposed · UC-M01**
Precondition and actor — Member with identity. The system shall allow the actor to authenticate, list memberships and open project settings and dashboard. Alternative — create a project. Exception — expired session requires sign-in.
Postcondition and acceptance — another member’s private project is absent and direct access denied.

### M02 - Requirement Intelligence

**FR-M02 · Proposed · UC-M02**
Precondition and actor — Author with story. The system shall allow the actor to save text, analyze ambiguity, clarify and submit an immutable revision for independent approval. Alternative — return with questions. Exception — conflicting save preserves draft.
Postcondition and acceptance — two revisions retain different text and only approved text enters generation.

### M03 - Hybrid Test Generator

**FR-M03 · Proposed · UC-M03**
Precondition and actor — Author with approved revision. The system shall allow the actor to generate functional, negative, boundary and edge cases with title, type, priority, preconditions, steps, atomic expectations and source links. Alternative — edit or archive a draft. Exception — malformed output stays quarantined.
Postcondition and acceptance — reopen project and recover every saved field and generation evidence.

### M04 - AI Validation Engine

**FR-M04 · Proposed · UC-M04**
Precondition and actor — Reviewer with draft. The system shall allow the actor to validate structure and compare expectations to cited rules, recording blocking and advisory findings. Alternative — correct and revalidate. Exception — validator outage leaves pending.
Postcondition and acceptance — refund fixture below yields contradiction with clause and no execution.

### M05 - Human-in-the-Loop Review

**FR-M05 · Proposed · UC-M05**
Precondition and actor — Independent reviewer with queue. The system shall allow the actor to compare edits and evidence, record reason and approve eligible revision. Alternative — reject or request edits. Exception — self-approval denied.
Postcondition and acceptance — edit after approval invalidates eligibility and preserves decision history.

### M06 - Requirement Traceability

**FR-M06 · Proposed · UC-M06**
Precondition and actor — Analyst with baseline. The system shall allow the actor to filter links by revision, show uncovered, blocked and stale items and linked evidence and defects. Alternative — compare revisions. Exception — missing lineage routes to review.
Postcondition and acceptance — changed refund result flagged and unrelated sibling preserved.

### M07 - Manual Testing

**FR-M07 · Proposed · UC-M07**
Precondition and actor — Tester with approved suite. The system shall allow the actor to filter library, assign a run, record step actuals against expected values and attach evidence. Alternative — mark blocked or skip. Exception — failed upload remains pending.
Postcondition and acceptance — failed step opens linked defect draft and prior run remains readable.

### M08 - Web Automation

**FR-M08 · Proposed · UC-M08**
Precondition and actor — Operator with approved browser fixture. The system shall allow the actor to select environment and queue browser run, inspect progress and failure artifacts. Alternative — cancel queued run. Exception — worker loss marks interrupted.
Postcondition and acceptance — failed check links run and screenshot without changing expected value.

### M09 - Bug Reporter

**FR-M09 · Proposed · UC-M09**
Precondition and actor — Tester with failure. The system shall allow the actor to filter triage, draft expected and actual behavior with evidence, severity and priority and confirm defect. Alternative — review AI wording. Exception — missing source prevents confirmation.
Postcondition and acceptance — no defect is filed before confirmation.

### M10 - Release Readiness

**FR-M10 · Proposed · UC-M10**
Precondition and actor — Release reviewer with baseline. The system shall allow the actor to inspect gate evidence, blockers and freshness with QRS unavailable. Alternative — inspect historical decision. Exception — missing policy prevents decision.
Postcondition and acceptance — score, override and release request remain disabled.

### M11 - API Testing

**FR-M11 · Proposed · UC-M11**
Precondition and actor — Operator with authorized endpoint. The system shall allow the actor to configure method, request and secret reference, queue and compare response, status and timing against linked checks. Alternative — inspect redacted response. Exception — timeout recorded as incomplete.
Postcondition and acceptance — failed assertion retains clause and masked request.

### M12 - Regression Testing

**FR-M12 · Proposed · UC-M12**
Precondition and actor — Reviewer with change set. The system shall allow the actor to rank impacted tests, review selection and compare results to baseline. Alternative — add unaffected test with reason. Exception — changed baseline invalidates selection.
Postcondition and acceptance — selected IDs match submitted scope.

### M13 - Self-Healing

**FR-M13 · Proposed · UC-M13**
Precondition and actor — Reviewer with locator failure. The system shall allow the actor to compare candidate locator evidence and approve a repair for separate verification. Alternative — reject candidate. Exception — assertion change refused.
Postcondition and acceptance — repair retains assertion hash and original failure.

### M14 - Non-Functional Testing

**FR-M14 · Proposed · UC-M14**
Precondition and actor — Operator with approved limits. The system shall allow the actor to select performance, accessibility or defensive posture checks and compare measurements with thresholds. Alternative — inspect findings. Exception — missing limit prevents run.
Postcondition and acceptance — over-limit fixture records measurement and finding.

### M15 - DevOps and CI/CD

**FR-M15 · Proposed · UC-M15**
Precondition and actor — Integrator with authorized repository. The system shall allow the actor to bind branch, commit and build to reviewed pipeline and show gate status. Alternative — inspect retry history. Exception — revoked credential blocks dispatch.
Postcondition and acceptance — duplicate event creates one job.

### M16 - Report Generation

**FR-M16 · Proposed · UC-M16**
Precondition and actor — Analyst with baseline. The system shall allow the actor to choose among four design templates and preview evidence with source links and freshness. Alternative — switch to Test Summary. Exception — missing evidence marked unavailable.
Postcondition and acceptance — stale section labelled and export and publication unavailable.

### M17 - Mobile App Testing

**FR-M17 · Proposed · UC-M17**
Precondition and actor — Operator with authorized Android build and device. The system shall allow the actor to reserve target, queue lab run and inspect step screenshots, redacted logs and history. Alternative — open defect draft. Exception — expired reservation stops dispatch.
Postcondition and acceptance — unauthorized device denied and client phone never selected implicitly.

## Shared requirements

- **QR-01 · C** Both clients shall expose M01–M17 through shared identity, project data, authorization and business logic. Exclude demonstration switches. Verify — Repeat each module test across clients, compare saved IDs and denials and inspect shipped controls.
- **QR-02 · C** Web shall reflow at mobile, tablet, laptop and desktop widths. Native Android shall preserve permitted work independently of M17. Verify — At proposed 360, 768, 1366 and 1920 CSS px verify reachable actions without page overflow. Allow table-local scrolling. Repeat on phone and tablet with rotation.
- **QR-03 · C** Persist personal System, Light or Dark mode, Indigo, Blue, Teal, Forest, Plum, Rose, Amber or Slate accent and Default, Soft Tint or Minimal surface. Preserve semantic colors. Verify — Save every combination, reopen and compare choices. Toggle OS brightness and check only System follows it. Status labels and role tokens remain independent.
- **QR-04 · C** Only authorized backend workers shall execute heavy tests and automation. Verify — Disconnect client and reconnect to same job. Reject direct unapproved dispatch.
- **QR-05 · C** Keep unsupported QRS scoring and overrides disabled. Verify — Verify no score or override via UI, API or report with absent policy.
- **QR-06 · P** Enforce the verification procedure below on each assertion revision. Verify — Replay refund, missing evidence, ambiguity and unchanged sibling examples and inspect decision log.
- **QR-07 · P** Apply data, audit and recovery contracts below. Verify — Replay stale writes, duplicate submissions, cross-project artifact reads and lost connections. Verify one accepted event per successful mutation and no secret leakage.
- **QR-08 · P** Support keyboard navigation, visible focus, labelled Android controls and announced validation errors. Verify — Complete M02–M05 by keyboard and Android screen reader without color-only instructions.
- **QR-09 · P** Keep personal preview separate from saved choices. Offer reset, discard, retry and optional device palette with manual fallback. Verify — Reset to System, Indigo, Default and device color off. Cancel without saving. Simulate unavailable palette and failed save, retain draft and previous profile.

## QR procedure for semantic verification (P, QR-06)

For each atomic expectation store input, expected predicate and one or more exact clause spans with revision and hash. Require an independently confirmed rule with explicit condition, unit, comparator, threshold and consequence before deterministic evaluation. Missing evidence means unsupported. Incompatible explicit consequence means contradicted. Conflicting sources, ambiguous wording and nonrepresentable rules require human adjudication. A model suggestion cannot approve a result. Block contradictions and missing support until corrected. Record reasoning and supporting text for adjudication. A formatting advisory alone does not block. Never infer rejection solely from permission below a cap.

Fixture assumes all other eligibility conditions hold and approval occurs if and only if amount is at most the cap. V1 cap BDT 5,000 contradicts approval of 6,000. Equality passes. V2 cap 10,000 makes the former 6,000 rejection stale. With only “refunds normally allowed” defer. A claim about settlement time without a clause lacks support.

On baseline approval traverse reverse links for changed, removed and replaced clauses. Recompute old and new outcomes. Mark changed truth stale and withdraw current eligibility. Queue unknown mappings and unlinked cases for manual reconciliation. For equivalent results record comparison and new evidence before carrying forward. Preserve unrelated checks such as receipt format. Require fresh independent approval for affected cases before reuse. Bind decisions to exact content and reject concurrent baseline changes.

## Data and interfaces (P, QR-07)

Project owns memberships, requirements and cases. Each requirement has immutable revisions containing identified clauses. Each case revision owns ordered steps and assertions with many-to-many clause links. A baseline freezes revision IDs. Findings and reviews reference content hash, rule version and baseline. A run references exact approved case versions and owns attempts, step outcomes and artifacts. Defects link outcomes. Reports reference snapshots. Archive instead of destructive removal while referenced.

Both clients use an authenticated encrypted API. Validate identity, membership, action and resource on every request. Return validation errors by field, deny expired sessions, reject revision mismatches and retain unsent edits for comparison. Retry writes with the same operation ID and return the prior result on replay. Offline views show last refresh and cannot approve. On Android resume fetch authoritative progress. Browser device colors can be unavailable. Clear account cache on logout.

AI adapters receive only authorized minimized text, treat content as data and validate structured output before saving. Keep provider credentials in server-side secret storage. Workers accept scoped job references only. Proposed transitions are queued to running to succeeded, failed, interrupted or cancelled. Record attempt IDs, require explicit reconciliation before retry after uncertain completion and never interpret missing evidence as a pass. Recheck target scope at dispatch.

Append actor, UTC time, project, action, revision, decision, rationale and correlation ID atomically with mutations. Record access denials separately. Protect history from client modification. Store artifact type, digest, creator, run, redaction state and expiry. Quarantine unredacted uploads, verify digest on retrieval and deny expired links. Exclude secrets and personal data from diagnostics. Retention, backup objectives and performance budgets remain U.

## Dependencies and terminology

Requires identity service, approved AI processing, persistent storage, worker capacity and authorized fixtures. Mobile OS support and provider availability constrain deployment. A clause is a versioned source fragment. An assertion is an atomic expected outcome. An oracle determines correctness. Stale means prior support no longer holds. QRS denotes the unresolved readiness score. M17 tests lab applications independently of client platform.
