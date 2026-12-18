# Qualivern • Software requirements specification

QV-001A • Refinement of QV-001 • Candidate for review • Daffodil International University, Software Engineering, SQA and Testing. Structured around purpose, context, interfaces, behavior, quality constraints and verification per [29148 overview](../research/references.md) R24. No certification claimed.

## Purpose and scope

Students and junior developers convert prose into reviewed test cases saved by project. Analysts, testers, reviewers and operators trace changes through execution and reporting. The owner controls product scope and academic reviewers assess the defence. The 17 headings are confirmed owner scope on both clients. Detailed flows are proposals including where derived from static designs. C means confirmed by owner, P proposed, U unresolved in [decision log](open-decisions.md). No academic endorsement inferred. Historical aliases such as Automated Web Testing Engine, Explainable Release Readiness and Mobile App Testing Studio retain module numbers. Preserve 33 desktop and 43 Android module views as design baselines.

## Functional contracts

Project operations require a current role. Sign-in precedes membership, account settings use account ownership and creating a project requires a separate entitlement. Successful mutations persist within the selected project. Read operations leave records unchanged. Alternatives require the same authorization checks and exceptions preserve prior confirmed state. Acceptance includes the stated main outcome and the additional check in each entry. See [permissions](permission-matrix.md) and [verification matrix](requirements-traceability-matrix.md).

### How to read the child contracts

The original FR and QR identifiers remain stable as parent goals. Child rows refine the parent summaries and control acceptance where the earlier wording was broader. The [traceability matrix](requirements-traceability-matrix.md) binds every child to its parent, source, approvals, diagram and planned tests. All functional children are **P** on responsive web and native Android. They inherit the named module, parent sources, dependencies, policy gates and permission matrix. A named actor is the minimum proposed grant, checked server-side at the time of the operation. A service acting for that actor cannot add authority. Credentials, policies and resources must be valid for the selected project. Dependencies on optional downstream records apply only when displaying those records.

Read each row as a Given/When/Then test. Given the actor and state, when the trigger occurs, the system **SHALL** perform the specified action under its stated constraints. The last cell is the observable postcondition. Repeat each alternate and exception as a separate test variation. A denied or invalid action preserves prior authorized state and returns the indicated error or restriction. For a failed attempt, pending record or denial event, only that explicitly identified record may change. Deny direct API bypasses and retest after role revocation. Read-only views do not imply write capabilities.

### M01 - Project Workspace and Authentication

**FR-M01 · Proposed · UC-M01**
Precondition and actor — User with identity. The system shall authenticate the user and show authorized memberships, settings and dashboard. Alternative — separately entitled user creates a project. Exception — expired session requires sign-in.
Postcondition and acceptance — another member’s private project is absent and direct access denied.

Dependencies — Identity service and creation policy. Decisions — D2 D9. Activity — A01.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M01.01 | User with sign-in details | Submit sign-in | authenticate through the configured identity service | Expired session requires new sign-in | Invalid credentials yield generic denial | Only valid credentials yield a usable session |
| FR-M01.02 | Authenticated user | Open workspace picker | list current memberships | Search within memberships | Failed lookup shows unavailable | No memberships yields an empty list, never sample data |
| FR-M01.03 | Member with selected project | Open dashboard or settings | load permitted project state keyed to that membership | Show unevaluated state for a new project | Revoked access denies direct URL or app link | Changing project changes the visible ID and removes prior project results |
| FR-M01.04 | Project creator with creation entitlement | Submit name, optional description and governance choice | create a workspace under the authorized policy | Cancel leaves no project | Blank name, unsupported governance or conflict retains draft | One project ID and audit event exist after retry, with no implicit approval |
| FR-M01.05 | Project administrator with current membership record | Submit role change | apply only an allowed membership change | Withdraw a grant | Unconfigured role or self-escalation denied | Next protected request reflects the new effective grants |
| FR-M01.06 | Project administrator with current settings | Save project details | update allowed descriptive fields | Discard edits | Attempted baseline or governance bypass denied | Reopen shows only authorized changes |
| FR-M01.07 | Authenticated user | Sign out | terminate active session and clear visible account data | On expiry show sign-in | Offline logout clears local access and signals pending server revocation | Second account cannot recover first account's drafts or preferences |

### M02 - Requirement Intelligence

**FR-M02 · Proposed · UC-M02**
Precondition and actor — Author with story. The system shall allow the actor to save text, analyze ambiguity, clarify and submit an immutable revision for independent approval. Alternative — return with questions. Exception — conflicting save preserves draft.
Postcondition and acceptance — two revisions retain different text and only approved text enters generation.

Dependencies — M01, source text and approved AI processing for analysis. Decisions — D1 D2 D3. Activity — A02.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M02.01 | Author with project | Filter requirement inventory | return matching ID, revision, type, priority and review state | Clear filters | Load failure preserves query | Empty matches are distinct from failure |
| FR-M02.02 | Author with story, feature or requirement | Save draft or edit | assign a source ID and revision with title, type, priority, text, source and criteria | New edit links predecessor | Missing title or text, invalid type or stale edit retains draft | Prior approved text remains readable and new revision is unapproved |
| FR-M02.03 | Author with selected revision | Request analysis | identify actor, conditions, inputs, expected behavior and candidate ambiguities in a versioned result | Mark insufficient source | Denied model route or timeout leaves revision intact | An omitted limit yields a question and no invented threshold |
| FR-M02.04 | Author with open question | Supply clarification | record response and cited source in a successor revision | Defer question with hold | Blank response cannot close an issue | Reanalysis uses the clarification and preserves original wording |
| FR-M02.05 | Author with analyzed text | Submit for review | freeze ordered clause IDs, exact spans and proposed rule mappings | Submit text with informal clauses marked for human evaluation | Unresolved required clarification prevents submission | Reviewer receives a fixed content hash and no generation approval |
| FR-M02.06 | Independent reviewer assigned to frozen requirement | Confirm rule mapping | bind condition, units, comparator, threshold and consequence to the reviewed clause | Classify as informal | Incomplete or conflicting mapping cannot be executable | Only explicit confirmed conditions enter deterministic checks |
| FR-M02.07 | Independent reviewer with frozen revision | Decide baseline | record reason and activate the approved revision atomically | Return for clarification or reject with reason | Self-review, stale revision or missing rationale denied | Only the current approved revision is eligible. A pending edit does not replace it. Approval of its successor triggers M06 review |

### M03 - Hybrid Test Generator

**FR-M03 · Proposed · UC-M03**
Precondition and actor — Author with approved revision. The system shall allow the actor to generate functional, negative, boundary and edge cases with ID, title, type, optional editable priority, preconditions, ordered steps, applicable test data, atomic expectations and source links. Alternative — edit or archive a draft. Exception — malformed output stays quarantined.
Postcondition and acceptance — reopen project and recover every saved field and generation evidence.

Dependencies — M02 current approved revision and permitted generation route. Decisions — D2 D3. Activity — A03.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M03.01 | Author with approved source | Select target and categories | prepare a request for applicable functional, negative, boundary and edge cases | Limit request to selected categories | Unapproved or superseded source rejected | Request records target and source revision without starting execution |
| FR-M03.02 | Author with valid request | Generate suggestions | obtain model proposals from permitted minimized inputs | Retry a confirmed failure within policy | Report timeout as unknown pending reconciliation and denied permission as unsent | Attempt metadata distinguishes failure from an empty successful response |
| FR-M03.03 | Author with confirmed discrete bound | Request rule examples | derive boundary and partition examples only for supported rules | Skip inapplicable partition with reason | Missing unit or step holds derivation | For whole BDT cap 5000 record examples 4999, 5000 and 5001 |
| FR-M03.04 | Author with generation response | Assemble draft | validate response field types and combine suggestions with rule examples, retaining origin per case | Flag duplicate suggestions for comparison | Malformed output quarantined before use | Draft IDs, source, type, title, preconditions, ordered steps, applicable data and atomic expectations survive reload |
| FR-M03.05 | Author with saved draft | Edit steps, inputs or outcome | create a successor with exact source references | Set editable priority when permitted | Invalid step order or missing applicable data prevents validation submission | Edited revision loses prior eligibility and original remains intact |
| FR-M03.06 | Author with project cases | Open results and generation evidence | retrieve saved fields, category coverage, provenance and review state | Filter by revision | Unauthorized case ID denied | Generated coverage never counts as execution or approval |
| FR-M03.07 | Author with obsolete draft | Request removal | archive draft with its references intact | Cancel removal | Approved baseline cannot be erased | Archived item leaves active results and remains in history |

### M04 - AI Validation Engine

**FR-M04 · Proposed · UC-M04**
Precondition and actor — Author with draft. The system shall validate structure and compare expectations to cited rules on request. The independent reviewer inspects the findings. Alternative — correct and revalidate. Exception — validator outage leaves pending.
Postcondition and acceptance — refund fixture below yields contradiction with clause and no execution.

Dependencies — M03 exact case revision, M02 baseline and QR-06. Decisions — D2 D3. Activity — A04.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M04.01 | Author with draft | Request validation | check required fields, types and step-to-result mapping against the case schema | Revalidate corrected revision | Unavailable validator records pending | A missing result produces a structural blocker without a run |
| FR-M04.02 | Author with structurally valid case | Check a citation | resolve each expected result to clause spans and revision hashes | Retain several supporting clauses | Missing support blocks the assertion, wrong revision goes on hold | A settlement promise without any supporting text cannot clear |
| FR-M04.03 | Author with grounded assertion | Evaluate predicate | compare input and expected outcome under the confirmed rule | Record supported agreement | Contradiction blocks, indeterminate conditions go to M05 | The 6000 approval fixture is contradicted under V1 with cited rule and input |
| FR-M04.04 | Author with ambiguous evidence | Assess unverifiable outcome | hold for independent interpretation with linked context | Request clarification in M02 | Conflicting clauses cannot be cleared by model confidence | Held item is visible in review but ineligible for approval |
| FR-M04.05 | Independent reviewer with assigned result | Inspect findings | separate deterministic evidence, model advice and unresolved issues by assertion | Inspect an older validation attempt | Stale attempt cannot clear a newer draft | Formatting advice alone cannot block and no finding grants approval |
| FR-M04.06 | Author with completed validation | Submit reviewable item | route a fixed validation snapshot to M05 | Send uncertainty for adjudication only | Hard blocker returns item for correction | Queue references exact case revision, rule set and baseline |

### M05 - Human-in-the-Loop Review

**FR-M05 · Proposed · UC-M05**
Precondition and actor — Independent reviewer with queue. The system shall allow the actor to compare edits and evidence, record reason and approve eligible revision. Alternative — reject or request edits. Exception — self-approval denied.
Postcondition and acceptance — edit after approval invalidates eligibility and preserves decision history.

Dependencies — M04 findings and assigned independent reviewer. Decisions — D2 D3. Activity — A05.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M05.01 | Independent reviewer with assignments | Open queue | return permitted items and count using the same filter | Show no assignments | Self-authored subject excluded from action | Visible total reconciles with paged items |
| FR-M05.02 | Independent reviewer with queued snapshot | Open comparison | show prior and proposed content with citations, findings and provenance | Inspect first revision without predecessor | Missing evidence holds decision | Changed outcomes and source spans are identifiable |
| FR-M05.03 | Independent reviewer with uncertain outcome | Record assessment | retain interpretation, evidence and rationale separately from automated findings | Return for clarification | Missing support or hard contradiction cannot be waived | A resolved informal finding is attributed to a human, never a machine pass |
| FR-M05.04 | Independent reviewer with reviewed item | Reject or request changes | store selected disposition with reason | Cancel decision before submission | No reason leaves decision unsaved | Submission grants no approval and history distinguishes return from rejection. Cancellation preserves prior state |
| FR-M05.05 | Independent reviewer with eligible revision | Confirm approval | bind the explicit decision and rationale to current case hash, validation and baseline | Changed rationale requires reconfirmation | Self-approval, stale source, unresolved hold or blocker denied | Only a confirmed eligible revision enters the approved library |
| FR-M05.06 | Independent reviewer with past decision | Open history | retrieve prior decisions and revisions in order | Compare after editing | Missing current approval cannot inherit an old one | An edited case needs fresh validation and review |

### M06 - Requirement Traceability

**FR-M06 · Proposed · UC-M06**
Precondition and actor — Analyst with baseline. The system shall allow the analyst to filter links by revision and inspect uncovered, blocked and stale items with linked evidence and defects. Only independent reviewers may reconcile links. Alternative — compare revisions. Exception — missing lineage routes to review.
Postcondition and acceptance — changed refund result flagged and unrelated sibling preserved.

Dependencies — M02 baselines, M03–M05 eligibility, optional evidence from downstream modules. Decisions — D2 D3 D7. Activity — A06.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M06.01 | Analyst with selected baseline | Filter trace matrix | return requirement, clause, assertion, case, validation and approval links | Include uncovered clauses | Dangling links marked unresolved | Blocked, stale and uncovered items remain distinct with explicit totals |
| FR-M06.02 | Analyst with linked case | Open downstream evidence | resolve run and defect references within the same project | Show no run | Expired evidence marked unavailable | Planned or missing evidence never appears as a pass |
| FR-M06.03 | Independent reviewer activating replacement baseline | Commit baseline change | hold potentially affected cases and traverse links for edits, removals and replacements | Leave unrelated assertions unchanged | Missing lineage holds affected scope for reconciliation | No affected case is dispatchable during incomplete comparison |
| FR-M06.04 | Independent reviewer with comparable rules | Compare identical inputs across baselines | record old and new truth with rule and clause evidence | Record equivalence with new evidence | Indeterminate comparison remains on hold | V1 rejection at 6000 is stale under V2 and unrelated receipt check is unchanged |
| FR-M06.05 | Independent reviewer with uncertain mapping | Reconcile linkage | record proposed replacement clause and route affected cases for revalidation | Request source clarification | Unresolved link remains held | Correction cannot restore eligibility without M04 and fresh M05 approval |
| FR-M06.06 | Analyst with trace matrix | Request export | enforce the D7 distribution restriction | Continue in authorized matrix view | Direct export call denied | No downloadable trace artifact exists under current policy |

### M07 - Manual Testing

**FR-M07 · Proposed · UC-M07**
Precondition and actor — Tester with approved suite. The system shall allow the actor to filter library, assign a run, record step actuals against expected values and attach evidence. Alternative — mark blocked or skip. Exception — failed upload remains pending.
Postcondition and acceptance — tester can open a linked defect draft from a failed step and prior run remains readable.

Dependencies — M05 approved library, M06 eligibility and QR-07 evidence. Decisions — D2 D4. Activity — A07.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M07.01 | Tester with library access | Filter suite | list approved cases by suite and assignment | Show empty results | Stale revision excluded from new assignment | Planned suite counts exclude historical executions |
| FR-M07.02 | Tester with current suite | Assign run | bind allowed assignee and exact case versions to a run | Reassign before start with audit | Invalid assignee or stale revision refused | Only the eligible assignee may record steps |
| FR-M07.03 | Assigned tester with open run | Record step | store expected snapshot, actual result and pass or fail status | Mark blocked or skipped with reason | Missing actual for executed step refused | Blocked and skipped steps never count as passed |
| FR-M07.04 | Assigned tester with recorded step | Attach evidence | link a permitted redacted artifact to the step | Retry failed upload | Unsafe evidence quarantined | Failed upload remains pending without a false attachment link |
| FR-M07.05 | Assigned tester with recorded outcomes | Finish run | store a summary of outcomes with unresolved items identified | Refer failed step to M09 | Unrecorded steps prevent a complete pass | History retains prior runs and source for any defect draft |

### M08 - Web Automation

**FR-M08 · Proposed · UC-M08**
Precondition and actor — Operator with approved browser fixture. The system shall allow the actor to select environment and queue browser run, inspect progress and failure artifacts. Alternative — cancel queued run. Exception — worker loss marks interrupted.
Postcondition and acceptance — failed check links run and screenshot without changing expected value.

Dependencies — M05 eligible case, authorized browser fixture, QR-04 and QR-07. Decisions — D4 D6. Activity — A07.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M08.01 | Operator with permitted browser profile | Choose target | constrain browser and environment to owned approved fixtures | Select another permitted profile | Arbitrary address denied | Only authorized target IDs appear in job configuration |
| FR-M08.02 | Operator with valid configuration | Queue web run | submit exact approved checks to a scoped worker | Cancel while queued | Lost target permission prevents dispatch | One job references the expected browser, environment and immutable case |
| FR-M08.03 | Operator with job access | Inspect status and failure | show attempt progress, failure details and permitted screenshot | Refer failure to tester | Worker loss yields interrupted state | Original expected result survives failure and artifact references retain attempt ID |

### M09 - Bug Reporter

**FR-M09 · Proposed · UC-M09**
Precondition and actor — Tester with failure. The system shall allow the actor to filter triage, draft expected and actual behavior with evidence, severity and priority and confirm defect. Alternative — review AI wording. Exception — missing source prevents confirmation.
Postcondition and acceptance — no defect is filed before confirmation.

Dependencies — M07 or authorized worker outcome and QR-07 evidence. Decisions — D2 D3 D4. Activity — A08.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M09.01 | Tester with assigned evidence | Filter triage | show accessible drafts and confirmed defects by status | Clear filters | Cross-project lookup denied | Results contain only permitted defect IDs |
| FR-M09.02 | Tester with failed outcome | Create draft | link source, reproduction steps, expected and actual behavior, severity and priority | Edit draft before confirmation | Missing evidence prevents confirmation | Draft retains exact run and step and remains unfiled |
| FR-M09.03 | Tester with permitted suggestion | Review suggested wording | keep suggestion separate until accepted by tester | Discard and edit manually | AI failure leaves manual draft available | AI cannot file or overwrite confirmed evidence |
| FR-M09.04 | Tester with complete draft | Confirm defect | recheck source and access then record human confirmation | Withdraw before confirmation | Changed or inaccessible source blocks filing | Single confirmed defect links to original failure and confirmer |

### M10 - Release Readiness

**FR-M10 · Proposed · UC-M10**
Precondition and actor — Release reviewer with baseline. The system shall allow the actor to inspect gate evidence, blockers and freshness with QRS unavailable. Alternative — inspect historical decision. Exception — missing policy prevents decision.
Postcondition and acceptance — score, override and release request remain disabled.

Dependencies — M06 baseline, gate evidence when available and QR-05. Decisions — D5. Activity — A09.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M10.01 | Release reviewer with baseline | Inspect readiness | show available gate references, blockers, policy identity and freshness | Open historical decision | Missing policy or evidence yields unavailable status | No unknown gate is represented as passed |
| FR-M10.02 | Release reviewer with displayed gate | Open supporting details | show source time and relevant evidence | Show unavailable or stale reason | Inaccessible source remains protected | Reviewer can distinguish a stale result from a failed gate |
| FR-M10.03 | Release reviewer without approved policy | Attempt release action | withhold decision and override capability | Continue read-only review | Direct write denied | No release event, invented QRS or override can be produced |

### M11 - API Testing

**FR-M11 · Proposed · UC-M11**
Precondition and actor — Operator with authorized endpoint. The system shall allow the actor to configure method, request and secret reference, queue and compare response, status and timing against linked checks. Alternative — inspect redacted response. Exception — timeout recorded as incomplete.
Postcondition and acceptance — failed assertion retains clause and masked request.

Dependencies — M05 checks, authorized endpoint and vault, QR-04 and QR-07. Decisions — D4 D6. Activity — A07.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M11.01 | Operator with endpoint grant | Prepare API request | validate method, environment, request shape and credential reference | Save draft without sending | Forbidden endpoint or embedded secret rejected | Preview shows masked configuration and no traffic |
| FR-M11.02 | Operator with approved checks | Submit API job | queue authorized request with current limits | Cancel before dispatch | Timeout records incomplete outcome | Worker attempt identifies endpoint and case without raw credentials |
| FR-M11.03 | Operator with completed attempt | Inspect response | show redacted status, payload and timing separately from linked assertions | View unasserted observations | Unspecified HTTP code cannot become a required result | Failed check links its clause and masked request |

### M12 - Regression Testing

**FR-M12 · Proposed · UC-M12**
Precondition and actor — Independent reviewer with change set. The system shall allow the actor to rank impacted tests, review selection and compare results to baseline. Alternative — add unaffected test with reason. Exception — changed baseline invalidates selection.
Postcondition and acceptance — selected IDs match submitted scope.

Dependencies — M06 impact, approved cases and authorized execution channel. Decisions — D2 D3 D4. Activity — A06 A07.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M12.01 | Independent reviewer with change set | Open impact selection | rank directly affected cases with reasons | Include unaffected case with explanation | Unresolved cases excluded from execution | Reviewer can distinguish impact evidence from discretionary additions |
| FR-M12.02 | Independent reviewer with candidate list | Confirm selection | freeze exact case IDs, revisions, baseline and rationale | Remove a proposed case with reason | Changed baseline invalidates selection | Selected count reconciles with full ID list across pages |
| FR-M12.03 | Operator with confirmed scope | Submit regression run | queue only selected current cases under original channel restrictions | Cancel queued job | Extra or stale case invalidates submission | Dispatched IDs match approved scope exactly |
| FR-M12.04 | Independent reviewer with results | Compare to baseline | present comparable outcomes and differences by case | Mark new or removed cases | Missing run remains unobserved | Selection alone never creates a regression pass |

### M13 - Self-Healing

**FR-M13 · Proposed · UC-M13**
Precondition and actor — Independent reviewer with locator failure. The system shall allow the actor to compare candidate locator evidence and approve a repair for separate verification. Alternative — reject candidate. Exception — assertion change refused.
Postcondition and acceptance — repair retains assertion hash and original failure.

Dependencies — M08 locator failure and current case assertions. Decisions — D2 D4 D6. Activity — A07.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M13.01 | Independent reviewer with locator candidate | Open comparison | show original failure, proposed locator and fixture match evidence | Inspect unchanged locator | Assertion failure cannot be treated as locator failure | Candidate and original remain distinguishable |
| FR-M13.02 | Independent reviewer with unchanged assertion hash | Decide repair proposal | record explicit decision and rationale on locator-only change | Reject candidate | Changed assertion or self-review denied | Approval leaves verification pending with original hash intact |
| FR-M13.03 | Operator with approved candidate | Request verification | queue separate check on authorized fixture | Cancel pending check | Failure retains prior evidence without claiming repair | Verification attempt ID differs from initial failure and no approval alone constitutes a pass |

### M14 - Non-Functional Testing

**FR-M14 · Proposed · UC-M14**
Precondition and actor — Operator with approved limits. The system shall allow the actor to select performance, accessibility or defensive posture checks and compare measurements with thresholds. Alternative — inspect findings. Exception — missing limit prevents run.
Postcondition and acceptance — over-limit fixture records measurement and finding.

Dependencies — Bounded authorized fixture, approved threshold set and QR-04. Decisions — D4 D6. Activity — A07.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M14.01 | Operator with authorized profile | Select check type | load performance, accessibility or defensive posture profile | Inspect thresholds without running | Unapproved threshold edit rejected | Profile shows version and measurement unit or qualitative rule |
| FR-M14.02 | Operator with approved limits | Submit bounded check | queue permitted profile on authorized worker | Cancel queued attempt | Missing bounds or target grant prevents dispatch | No job starts without current policy and target |
| FR-M14.03 | Operator with completed measurements | Compare to profile | show measured result and finding against exact threshold or rule | Inspect a compliant sample | Unavailable measurement remains unknown | A breached limit produces a linked finding for the correct profile |

### M15 - DevOps and CI/CD

**FR-M15 · Proposed · UC-M15**
Precondition and actor — Integrator with authorized repository. The system shall allow the actor to bind branch, commit and build to reviewed pipeline and show gate status. Alternative — inspect retry history. Exception — revoked credential blocks dispatch.
Postcondition and acceptance — duplicate event creates one job.

Dependencies — Authorized provider, reviewed pipeline and QR-04. Decisions — D4 D6. Use case — UC-OPS. A07 covers downstream execution only.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M15.01 | Integrator with repository grant | Configure connector | bind permitted repository, branch and secret reference | Inspect masked connector state | Revoked credential prevents activation | Reopen shows allowed scope without credential values |
| FR-M15.02 | Integrator with reviewed pipeline | Receive verified build event | associate provider event, branch, commit and build with permitted job | Return prior reference on replay | Invalid event or unapproved branch denied | Repeated delivery of one event leads to one logical job |
| FR-M15.03 | Integrator with pipeline history | Inspect attempts | show gate dependency, failure and retry history | Request permitted retry after reconciliation | Revoked authorization or unknown prior completion blocks retry | New attempt keeps original build identity and cannot override release policy |

### M16 - Report Generation

**FR-M16 · Proposed · UC-M16**
Precondition and actor — Analyst with baseline. The system shall allow the actor to choose among four design templates and preview evidence with source links and freshness. Alternative — switch to Test Summary. Exception — missing evidence marked unavailable.
Postcondition and acceptance — stale section labelled and export and publication unavailable.

Dependencies — M06 evidence, M09 or M10 data where referenced and QR-05. Decisions — D5 D7. Activity — A09.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M16.01 | Analyst with baseline | Select report | bind a preview to Test Summary, Defects, Requirement Coverage or Release Readiness | Switch template | Invalid baseline prevents assembly | Preview identifies exact baseline and template |
| FR-M16.02 | Analyst with report access | Open preview or history | show provenance, separate planned and executed totals, source links and freshness | Reopen prior snapshot | Missing or stale source explicitly labelled | Prior snapshot retains its time and no score is inferred |
| FR-M16.03 | Analyst without approved distribution policy | Request export or publication | keep reports within protected preview | Continue browsing permitted sections | Direct download or publication denied | No published artifact, file or public link is produced |

### M17 - Mobile App Testing

**FR-M17 · Proposed · UC-M17**
Precondition and actor — Operator with authorized Android build and device. The system shall allow the actor to reserve target, queue lab run and inspect step screenshots, redacted logs and history. Alternative — refer failure to a tester for a defect draft. Exception — expired reservation stops dispatch.
Postcondition and acceptance — unauthorized device denied and client phone never selected implicitly.

Dependencies — Approved Android build, lab inventory, QR-04 and QR-07. Decisions — D4 D8. Activity — A10.

| Child ID | Given actor and state | When | System SHALL | Alternative | Exception or validation | Then |
|---|---|---|---|---|---|---|
| FR-M17.01 | Operator with lab access | Select target | present explicitly authorized devices or emulators and approved build identities | Choose another available target | Unlisted build or device denied | Client phone is never implicitly selected |
| FR-M17.02 | Operator with eligible device | Reserve target | bind an exclusive session to operator, project, target and expiry | Release unused reservation | Concurrent reservation denied | Only session owner can use the active lease |
| FR-M17.03 | Operator with valid lease and case | Start remote test | submit build and case to authorized lab worker | Cancel before start | Expired lease stops dispatch | Attempt links build digest, target ID and case version |
| FR-M17.04 | Operator with attempt access | Inspect history | show permitted step screenshots, redacted logs and outcomes | Refer failure to assigned tester | Lost session records interruption and suppresses incomplete pass | A failure retains its step ID without exposing raw logs |
| FR-M17.05 | Operator ending session | Close lab work | release reservation after authorized cleanup confirmation | Quarantine target if cleanup is uncertain | Unauthorized reset refused | No new session can use an uncleared target |

## Shared requirements

- **QR-01 · C** Both clients shall expose M01–M17 through shared identity, project data, authorization and business logic. Exclude demonstration switches. Verify — Repeat each module test across clients, compare saved IDs and denials and inspect shipped controls.
- **QR-02 · C** Web shall reflow at mobile, tablet, laptop and desktop widths. Native Android shall preserve permitted work independently of M17. Verify — At proposed 360, 768, 1366 and 1920 CSS px verify reachable actions without page overflow. Allow table-local scrolling. Repeat on phone and tablet with rotation.
- **QR-03 · C** Persist personal System, Light or Dark mode, Indigo, Blue, Teal, Forest, Plum, Rose, Amber or Slate accent and Default, Soft Tint or Minimal surface. Preserve semantic colors. Verify — Save every combination, reopen and compare choices. Toggle OS brightness and check only System follows it. Status labels and role tokens remain independent.
- **QR-04 · C** Only authorized backend workers shall execute heavy tests and automation. Verify — Disconnect client and reconnect to same job. Reject direct unapproved dispatch.
- **QR-05 · C** Keep unsupported QRS scoring and overrides disabled. Verify — Confirm no score or override via UI, API or report with absent policy.
- **QR-06 · P** Enforce the verification procedure below on each assertion revision. Verify — Replay refund, missing evidence, ambiguity and unchanged sibling examples and inspect decision log.
- **QR-07 · P** Apply data, audit and recovery contracts below. Verify — Replay stale writes, duplicate submissions, cross-project artifact reads and lost connections. Verify one accepted event per successful mutation and no secret leakage.
- **QR-08 · P** Support keyboard navigation, visible focus, labelled Android controls and announced validation errors. Verify — Complete M02–M05 by keyboard and Android screen reader without color-only instructions.
- **QR-09 · P** Keep personal preview separate from saved choices. Offer reset, discard, retry and optional device palette with manual fallback. Verify — Reset to System, Indigo, Default and device color off. Cancel without saving. Simulate unavailable palette and failed save, retain draft and previous profile.

### Shared acceptance detail

The following rows inherit the parent status, sources and both-client scope, with platform-specific interactions checked on the named platform. C applies to the owner constraint. Individual test procedures and mechanisms remain proposed. Shared service checks use requests from both clients. No infrastructure tests have run.

### QR-01 • Both clients and shared API • C

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-01.01 | Access parity | SHALL enforce the same operation grants and shared project identifiers on both clients. | Given the same member, when each module action is repeated, then state and denial results agree. |
| QR-01.02 | Production controls | SHALL exclude all demonstration state switchers from operational builds. | Given production configuration, when views and routes are inspected, then no simulation control can change a result or permission. |

### QR-02 • Both clients with platform-specific checks • C

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-02.01 | Responsive layout | SHALL reflow browser controls without whole-page horizontal overflow. | Given the width samples above, when labels enlarge, then actions remain reachable and only wide tables scroll locally. |
| QR-02.02 | Native continuity | SHALL retain native Android navigation and safe draft state through rotation. | Given a partly edited draft, when the device rotates, then fields remain editable without duplicate submission. M17 remains an explicit lab selection. |

### QR-03 • Authenticated account and profile • C

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-03.01 | Mode resolution | SHALL follow OS brightness only in System mode. | Given each mode, when brightness changes, then explicit Light and Dark stay fixed. |
| QR-03.02 | Preference persistence | SHALL save selected mode, manual accent and background for that account. | Given every combination, when the same account reopens, then the three choices match the last successful save. |
| QR-03.03 | Semantic tokens | SHALL retain independent status labels and colors. | Given each preset, when a failure and pass appear, then status roles keep their defined tokens within the mode. |

### QR-04 • Backend worker and dispatch service • C

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-04.01 | Execution boundary | SHALL dispatch heavy workloads only to authorized backend workers. | Given either client, when a dispatch lacks a scoped worker, then no local execution or fallback occurs. |
| QR-04.02 | Job continuity | SHALL expose the same server job to authorized users after reconnect. | Given a running job, when the requesting client reconnects, then the existing ID and authoritative state return. |

### QR-05 • M10, M16 and all score surfaces • C

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-05.01 | Scoring | SHALL suppress QRS computation until a policy is approved. | Given no policy, when opening dashboard, report or API, then score is unavailable, never zero or simulated. |
| QR-05.02 | Override | SHALL deny release overrides while authority or policy is missing. | Given any role, when an override is submitted, then no release state changes. |

### QR-06 • M02–M06 assertion verification • P

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-06.01 | Evidence classification | SHALL apply the decision procedure independently to every atomic expected result. | Given a mix of correct, contradictory, ambiguous and unsupported assertions, when validated, then each keeps a distinct finding and origin. |
| QR-06.02 | Temporal comparison | SHALL compare a previously supported result to its replacement rule on the same input. | Given the V1 and V2 fixture, when V2 becomes current, then 6000 rejection loses eligibility, 4000 approval remains supported and the receipt clause is unaffected. |
| QR-06.03 | Approval integrity | SHALL bind clearance to exact current content and decision evidence. | Given an edit between validation and confirmation, when a reviewer approves, then the obsolete submission is denied. |

### QR-07 • Shared services, all writes and protected reads • P

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-07.01 | Security | SHALL enforce project, object and action grants on every protected request over an encrypted channel. | Given revoked or cross-project access, when a direct request is replayed, then it discloses no protected content and changes no project state. |
| QR-07.02 | Concurrency | SHALL reject writes with a superseded revision. | Given two editors, when the second saves stale content, then the newer value survives and comparison is offered. |
| QR-07.03 | Reliability | SHALL deduplicate repeated writes for the same actor, project, operation key and payload. | Given a lost response, when retried, then one committed effect exists. Reusing the key with different content is refused. |
| QR-07.04 | Auditability | SHALL commit a protected decision event with every accepted mutation. | Given event storage failure, when a write is attempted, then neither the business mutation nor a partial success is returned. Denials produce distinct restricted events. |
| QR-07.05 | Privacy | SHALL minimize model inputs and remove secrets and personal content from diagnostics. | Given synthetic canary data, when processing is forbidden, then no model request leaves the system. No canary appears in diagnostic output. |
| QR-07.06 | Artifact integrity | SHALL gate retrieval by grant, digest, expiry and redaction state. | Given expired, mismatched or quarantined evidence, when downloaded, then no bytes are returned and the reason is recorded. |
| QR-07.07 | Worker recovery | SHALL distinguish interrupted and indeterminate jobs from success. | Given worker loss after dispatch, when reconnecting, then no pass or automatic duplicate attempt appears. |
| QR-07.08 | Cancellation | SHALL prevent dispatch of a job cancelled while queued. | Given an authorized cancellation before claim, when the worker polls, then the job is terminal and no command starts. |
| QR-07.09 | Maintainability | SHALL keep a versioned shared decision contract for both clients. | Given a changed rule version, when both clients replay identical fixtures, then they report identical coded outcomes and prior evidence retains its original version. |
| QR-07.10 | Scalability | SHALL enforce configured admission limits without discarding accepted jobs. | Given a full configured queue, when another job arrives, then it receives an explicit retryable refusal and existing IDs remain recoverable. |
| QR-07.11 | Performance | SHALL make service duration and queue delay independently measurable without content logging. | Given a completed synthetic worker job, when timing records are inspected, then receipt, dispatch and completion are correlated and ordered. A missing timestamp fails the check. |
| QR-07.12 | Recovery | SHALL preserve referential integrity in an authorized restoration test. | Given a known-good synthetic backup, when restored in isolation, then all revision links, audit events and artifact digests reconcile. Separately, an injected mismatch must prevent acceptance of the restore. |

### QR-08 • All interactive flows • P

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-08.01 | Accessibility | SHALL expose meaningful focus order, labels and selected state to platform accessibility tools. | Given keyboard on web or TalkBack on Android, when traversing core tasks, then every required action has a reachable named control with perceivable focus. |
| QR-08.02 | Usability | SHALL identify invalid fields and preserve valid draft entries on recoverable failure. | Given incomplete input, when submitted, then users can locate the announced error and correct it without repeating valid fields. |
| QR-08.03 | Compatibility | SHALL preserve required operations across the approved browser and Android support matrix. | Given each agreed configuration, when the same core workflow runs, then all applicable checks complete or a compatibility defect is recorded. A defect fails acceptance. |

### QR-09 • Personal preferences, independent of project administration • P

| Child ID | Concern | Requirement | Acceptance scenario |
|---|---|---|---|
| QR-09.01 | Preview | SHALL isolate preview, reset and discard from active settings until Save. | Given an edited preview, when reset then discarded, then saved choices remain unchanged and preview controls cannot execute business actions. |
| QR-09.02 | Palette fallback | SHALL use the manual preset when device color is unavailable or fails the handoff contrast checks. | Given an unsupported palette, when resuming, then fallback is explained and the saved device-color request persists without synchronizing device colors. |
| QR-09.03 | Save recovery | SHALL preserve unsaved personal choices on failed save. | Given an interrupted save, when retrying, then the confirmed profile changes only after acknowledgment and other accounts remain unaffected. |

### Measurement plan separate from acceptance policy

| Quality | Proposed evidence under a recorded workload | Policy still needed |
|---|---|---|
| Performance and scalability | Record model and non-model request median and p95 latency separately, queue delay, concurrent users, completed jobs per unit time and rejected jobs at increasing load on a controlled fixture. | D4 and D9 load profile, capacity, tail budgets and stop conditions |
| Reliability and audit | Count duplicate effects, lost accepted jobs, incomplete events, restore duration and recovered data window after injected interruptions. | D4 recovery time and loss objectives, lease and retention periods |
| Security and privacy | Enumerate allowed and denied role scenarios, secret-canary exposures and redaction failures by surface. | D2 and D4 access review, retention and handling policy |
| Accessibility, usability and compatibility | Record unlabelled actions, focus traps, task completion, time, assistance and errors by platform and assistive technology. | D9 support versions and usability acceptance levels |
| Maintainability | Count divergent contract results and identify files and fixtures affected by a rule change. | D3 and D9 version support and change budget |

TP-DES-003 specifies 48 dp Android targets and device-color checks of at least 4.5 to 1 for text and 3 to 1 for meaningful boundaries. Use these as design checks pending D9. They do not establish compliance. No measured performance targets are implied. On sign-out clear the active profile. Save the user's device-color request separately from manual choice and never synchronize resolved OS brightness.

## QR procedure for semantic verification (P, QR-06)

For each atomic expectation store input, expected predicate and one or more exact clause spans with revision and hash. Require an independently confirmed rule with explicit condition, unit, comparator, threshold and consequence before deterministic evaluation. Missing evidence means unsupported. Incompatible explicit consequence means contradicted. Conflicting sources, ambiguous wording and nonrepresentable rules require human adjudication. A model suggestion cannot approve a result. Block contradictions and missing support until corrected. Record reasoning and supporting text for adjudication. A formatting advisory alone does not block. Never infer rejection solely from permission below a cap.

Fixture assumes all other eligibility conditions hold and approval occurs if and only if amount is at most the cap. V1 cap BDT 5,000 contradicts approval of 6,000. Equality passes. V2 cap 10,000 makes the former 6,000 rejection stale. With only “refunds normally allowed” defer. A claim about settlement time without a clause lacks support.

On baseline approval traverse reverse links for changed, removed and replaced clauses. Recompute old and new outcomes. Mark changed truth stale and withdraw current eligibility. Queue unknown mappings and unlinked cases for manual reconciliation. For equivalent results record comparison and new evidence. Until D3 explicitly permits carry-forward, retain the prior decision only as history and require independent confirmation for changed links. Preserve unrelated checks such as receipt format. Require fresh independent approval for affected cases before reuse. Bind decisions to exact content and reject concurrent baseline changes.

### Decision rules and counterexamples for the proposed research subset

For a confirmed clause use a positive whole-number input in BDT, an inclusive upper cap in the same unit and a two-way decision that specifies both acceptance and rejection. Compare integers exactly. Do not round, convert currencies, reverse an implication or interpret unstated exceptions. Select relevant supporting clauses by subject and condition before comparing any values. If several applicable clauses jointly govern a decision, require all necessary conditions to be explicit and consistent. Keep individual findings separate from the permission to use the whole case.

| Priority | Condition evaluated on the fixed draft | Disposition and next step |
|---|---|---|
| 1 | Missing required case fields or invalid field type | Structural blocker. Return to author. A malformed response never becomes a usable case. |
| 2 | No relevant source for the claimed consequence | Unsupported. Cite a source or remove the claim and submit a new revision. |
| 3 | Wrong revision, digest mismatch or unmapped clause replacement | Hold for M06 reconciliation. Do not test a different clause silently. |
| 4 | Ambiguous or conflicting source, missing eligibility fact, currency mismatch, non-integer input or unsupported rule form | Indeterminate. Hold for clarification or evidence-based human interpretation. Record the automated abstention permanently. |
| 5 | Applicable confirmed rule entails the opposite of the expected outcome | Contradicted. Block use until corrected and revalidated. |
| 6 | Applicable confirmed rule agrees with the expected outcome | Supported by this rule. Proceed to independent review, subject to other findings. |

A stale result is an additional temporal label for a previously supported assertion whose outcome no longer holds. Missing evidence alone is insufficient to establish changed truth. Preserve old snapshots, even when the current case is held. New clauses without tests appear as uncovered. The absence of a test produces no assertion-level finding.

## Data and interfaces (P, QR-07)

Project owns memberships, requirements and cases. Each requirement has immutable revisions containing identified clauses. Each case revision owns ordered steps and assertions with many-to-many clause links. A baseline freezes revision IDs. Findings and reviews reference content hash, rule version and baseline. A run references exact approved case versions and owns attempts, step outcomes and artifacts. Defects link outcomes. Reports reference snapshots. Archive instead of destructive removal while referenced.

Both clients use an authenticated encrypted API. Validate identity, membership, action and resource on every request. Return validation errors by field, deny expired sessions, reject revision mismatches and retain unsent edits for comparison. Retry writes with the same operation ID and return the prior result on replay. Offline views show last refresh and cannot approve. On Android resume fetch authoritative progress. Browser device colors can be unavailable. Clear account cache on logout.

AI adapters receive only authorized minimized text, treat content as data and validate structured output before saving. Keep provider credentials in server-side secret storage. Workers accept scoped job references only. A queued attempt may be cancelled before claim or proceed to running. A running attempt may succeed, fail, be interrupted or be cancelled on acknowledgment. Record attempt IDs, require explicit reconciliation before retry after uncertain completion and never interpret missing evidence as a pass. Recheck target scope at dispatch.

Append actor, UTC time, project, action, revision, decision, rationale and correlation ID atomically with mutations. Record access denials separately. Protect history from client modification. Store artifact type, digest, creator, run, redaction state and expiry. Quarantine unredacted uploads, verify digest on retrieval and deny expired links. Exclude secrets and personal data from diagnostics. Retention, backup objectives and performance budgets remain U.

### Proposed interface and recovery checks

| Boundary | Minimum request and response evidence | Failure and resumption |
|---|---|---|
| Client to service | Authenticated subject, project scope where applicable, operation ID, expected revision and typed data. Return resource ID, version, state, correlation ID and permitted next actions. | Reauthenticate expired identity. Reload permissions and resolve conflicts explicitly before a new write. Retry only a known idempotent operation. |
| Analysis and generation | Request records purpose, revision hash, permitted fields, prompt and model versions. Record schema result, attempt, usage if available and draft origins. | Reject disallowed content before transmission. Distinguish a known failure from an unknown outcome. No unbounded retry or logging of raw private inputs. |
| Queue and worker | Authorize job, target, immutable case and policy references. Bind worker claim to attempt ID and lease. Persist step result, times and artifact digests. | Queued jobs may be cancelled directly. Running cancellation awaits worker acknowledgment. Expiry or lost acknowledgment requires reconciliation before any retry. Reject late results from superseded attempts. |
| Integration and lab | Resolve restricted credentials only in the approved execution context. Verify event origin and scope, build digest or device lease as applicable. | Revocation stops new dispatch. Cleanup uncertainty isolates the device. Do not treat a client disconnect as proof of completion. |
| Report and evidence | Store baseline ID, source revision set, status time, visibility scope and artifact references. Authorize each view again. | Mark missing or expired sources. No publication or export while D7 is open. |

A current case may be selected for execution only with a valid human decision, current support for every assertion and applicable channel permission. Recheck at dispatch. An intervening change holds new runs. Preserve completed results against their original baseline. A newly generated draft, a passed validation, an approved case and a successfully executed run are distinct states.

## Dependencies and terminology

Requires identity service, approved AI processing, persistent storage, worker capacity and authorized fixtures. Mobile OS support and provider availability constrain deployment. A clause is a versioned source fragment. An assertion is an atomic expected outcome. An oracle determines correctness. Stale means prior support no longer holds. QRS denotes the unresolved readiness score. M17 tests lab applications independently of client platform.
