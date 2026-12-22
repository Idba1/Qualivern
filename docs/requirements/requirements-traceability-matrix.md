# Requirements traceability matrix

QV-001A keeps all 26 original parent IDs. The W and A identifiers define planned acceptance suites. The 23 December 2026 audit column records the strongest available local observation for each child. Execute W on responsive web and A on native Android. Each test exercises the corresponding SRS main, alternate and exception paths and checks its postcondition after reload. Capture redacted request, decision and resulting state for each. Q = owner QV-001 and QV-001A, D = TP-DES-002 plus REQUIREMENT_COVERAGE, T = TP-DES-003, S = submitted proposal §§5.2–5.4, 5.6, 5.8. C confirmed owner constraint, P proposed behavior.

| Requirement | Source | Status | Use case | Android views | Acceptance tests | Decision dependencies |
|---|---|---|---|---:|---|---|
| FR-M01 | Q D S | P | UC-M01 | 5 | W-M01 / A-M01 | D2 D9 |
| FR-M02 | Q D S | P | UC-M02 | 4 | W-M02 / A-M02 | D1 D2 D3 |
| FR-M03 | Q D S | P | UC-M03 | 4 | W-M03 / A-M03 | D2 D3 |
| FR-M04 | Q D S | P | UC-M04 | 2 | W-M04 / A-M04 | D2 D3 |
| FR-M05 | Q D S | P | UC-M05 | 2 | W-M05 / A-M05 | D2 D3 |
| FR-M06 | Q D S | P | UC-M06 | 2 | W-M06 / A-M06 | D2 D3 D7 |
| FR-M07 | Q D | P | UC-M07 | 3 | W-M07 / A-M07 | D2 D4 |
| FR-M08 | Q D | P | UC-M08 | 2 | W-M08 / A-M08 | D4 D6 |
| FR-M09 | Q D | P | UC-M09 | 2 | W-M09 / A-M09 | D2 D3 D4 |
| FR-M10 | Q D | P | UC-M10 | 2 | W-M10 / A-M10 | D5 |
| FR-M11 | Q D | P | UC-M11 | 2 | W-M11 / A-M11 | D4 D6 |
| FR-M12 | Q D | P | UC-M12 | 2 | W-M12 / A-M12 | D2 D3 D4 |
| FR-M13 | Q D | P | UC-M13 | 2 | W-M13 / A-M13 | D2 D4 D6 |
| FR-M14 | Q D | P | UC-M14 | 2 | W-M14 / A-M14 | D4 D6 |
| FR-M15 | Q D | P | UC-M15 | 2 | W-M15 / A-M15 | D4 D6 |
| FR-M16 | Q D | P | UC-M16 | 2 | W-M16 / A-M16 | D5 D7 |
| FR-M17 | Q D | P | UC-M17 | 3 | W-M17 / A-M17 | D4 D8 |
| QR-01 | Q D | C | shared | — | W-Q1 / A-Q1 | D1 D2 |
| QR-02 | Q D | C | shared | — | W-Q2 / A-Q2 | D9 |
| QR-03 | Q T | C | shared | — | W-Q3 / A-Q3 | D9 |
| QR-04 | Q D | C | shared | — | W-Q4 / A-Q4 | D4 D6 D8 |
| QR-05 | Q | C | shared | — | W-Q5 / A-Q5 | D5 |
| QR-06 | Q | P | shared | — | W-Q6 / A-Q6 | D2 D3 |
| QR-07 | D | P | shared | — | W-Q7 / A-Q7 | D2 D3 D4 D6 |
| QR-08 | T | P | shared | — | W-Q8 / A-Q8 | D9 |
| QR-09 | T | P | shared | — | W-Q9 / A-Q9 | D9 |

## Parent audit and interpretation

The earlier contracts combined several decisions per paragraph. Sign-in and creation had different authority. M02–M06 did not fully separate structure, independent decisions and stale evidence. M07–M17 grouped setup, dispatch, observation and exceptions. QR-01–QR-09 combined platform checks, protected data and recovery. The [SRS](SRS.md) now defines a separate observable scenario for each child below. Parent test names remain end-to-end suites. No original ID was retired or renumbered.

The first table supplies source, status, UC and decisions to every child through its parent. S indicates related proposal scope only. Only the original workflow in §§5.2–5.4 is supported there, not all later extensions. D includes the frozen desktop screens and Q includes the QV-001A refinements. Detailed children are engineering proposals unless directly implementing a confirmed QR constraint. D1 applies globally to academic acceptance. D2 and QR-07 protection apply to every protected operation, D4 to core persistence and evidence storage, D6 to external AI or integration calls, D8 to lab sessions and D9 to client support. Decisions are feature-specific, so preview does not require publication rights.

For each child record the acceptance result from its SRS row with a client prefix, build ID, role, fixture, baseline, expected and actual state, evidence reference and outcome. Suffix each functional test with /main, /alt and /error and record individual conditions when several denials are listed. Use /denied for direct unauthorized access. Include /reopen and /cross for persisted writes and opposite-client verification. The sampled evidence below cannot certify an entire suite. A parent suite is incomplete while any applicable path lacks evidence.

The [diagram index](../diagrams/README.md) links the workflow context for each row. These diagrams emphasize major paths. A reference to a diagram does not imply every settings or error variation is drawn. QR-02.01 uses web width tests and verifies equivalent action reachability on Android. QR-02.02 uses Android rotation and verifies the same saved content after web reload. QR-08 uses the assistive technology of the respective client. Worker checks use the same backend with each initiating client.

## Local acceptance sample

[Defence report](../project/defence-readiness.md) · [Rehearsal receipt](../defence/evidence/acceptance.json) · [Screen samples and release state](../defence/evidence/viewports.json) · [Regression results](../defence/results.txt)

The application and rehearsal are at `36d11ab`. The [synthetic workflow](../../scripts/browser_qa.py) uses a checkout project, two baselines and separate author, reviewer and tester accounts. The service suite uses separate fixtures including a refund rule. These labels describe evidence scope, independently of C/P requirements status. Each child links to the relevant test families below.

- **Web** (60) indicates an observed local browser action or result. Screens are examples from the flow.
- **Service** (28) indicates a related server test, including denials. UI execution of that child is unclaimed.
- **Partial** (17) indicates incomplete functionality or incomplete checks of the central behavior.
- **Blocked** (5) indicates a missing prerequisite for the main path. Some also need engineering work.

All 110 native A paths and opposite-client checks remain unaccepted. App assembly and JVM tests supply build evidence only. No label certifies every alternative, exception, eligibility condition or research hypothesis.

## Child-to-test register

| Child ID | Parent | Trigger or concern | Workflow context | Web test | Android test | Local sample |
|---|---|---|---|---|---|---|
| FR-M01.01 | FR-M01 | Submit sign-in | A01 | W-M01.01 | A-M01.01 | [Web](#e-m01) |
| FR-M01.02 | FR-M01 | Open workspace picker | A01 | W-M01.02 | A-M01.02 | [Web](#e-m01) |
| FR-M01.03 | FR-M01 | Open dashboard or settings | A01 | W-M01.03 | A-M01.03 | [Web](#e-m01) |
| FR-M01.04 | FR-M01 | Submit name, optional description and governance choice | A01 | W-M01.04 | A-M01.04 | [Web](#e-m01) |
| FR-M01.05 | FR-M01 | Submit role change | A01 | W-M01.05 | A-M01.05 | [Web](#e-m01) |
| FR-M01.06 | FR-M01 | Save project details | A01 | W-M01.06 | A-M01.06 | [Web](#e-m01) |
| FR-M01.07 | FR-M01 | Sign out | A01 | W-M01.07 | A-M01.07 | [Web](#e-m01) |
| FR-M02.01 | FR-M02 | Filter requirement inventory | A02 | W-M02.01 | A-M02.01 | [Service](#e-m02) |
| FR-M02.02 | FR-M02 | Save draft or edit | A02 | W-M02.02 | A-M02.02 | [Web](#e-m02) |
| FR-M02.03 | FR-M02 | Request analysis | A02 | W-M02.03 | A-M02.03 | [Partial](#e-m02) |
| FR-M02.04 | FR-M02 | Supply clarification | A02 | W-M02.04 | A-M02.04 | [Web](#e-m02) |
| FR-M02.05 | FR-M02 | Submit for review | A02 | W-M02.05 | A-M02.05 | [Web](#e-m02) |
| FR-M02.06 | FR-M02 | Confirm rule mapping | A02 | W-M02.06 | A-M02.06 | [Web](#e-m02) |
| FR-M02.07 | FR-M02 | Decide baseline | A02 | W-M02.07 | A-M02.07 | [Web](#e-m02) |
| FR-M03.01 | FR-M03 | Select target and categories | A03 | W-M03.01 | A-M03.01 | [Web](#e-m03) |
| FR-M03.02 | FR-M03 | Generate suggestions | A03 | W-M03.02 | A-M03.02 | [Blocked](#e-m03) |
| FR-M03.03 | FR-M03 | Request rule examples | A03 | W-M03.03 | A-M03.03 | [Web](#e-m03) |
| FR-M03.04 | FR-M03 | Assemble draft | A03 | W-M03.04 | A-M03.04 | [Partial](#e-m03) |
| FR-M03.05 | FR-M03 | Edit steps, inputs or outcome | A03 | W-M03.05 | A-M03.05 | [Web](#e-m03) |
| FR-M03.06 | FR-M03 | Open results and generation evidence | A03 | W-M03.06 | A-M03.06 | [Web](#e-m03) |
| FR-M03.07 | FR-M03 | Request removal | A03 | W-M03.07 | A-M03.07 | [Service](#e-m03) |
| FR-M04.01 | FR-M04 | Request validation | A04 | W-M04.01 | A-M04.01 | [Web](#e-m04) |
| FR-M04.02 | FR-M04 | Check a citation | A04 | W-M04.02 | A-M04.02 | [Web](#e-m04) |
| FR-M04.03 | FR-M04 | Evaluate predicate | A04 | W-M04.03 | A-M04.03 | [Web](#e-m04) |
| FR-M04.04 | FR-M04 | Assess unverifiable outcome | A04 | W-M04.04 | A-M04.04 | [Service](#e-m04) |
| FR-M04.05 | FR-M04 | Inspect findings | A04 | W-M04.05 | A-M04.05 | [Web](#e-m04) |
| FR-M04.06 | FR-M04 | Submit reviewable item | A04 | W-M04.06 | A-M04.06 | [Web](#e-m04) |
| FR-M05.01 | FR-M05 | Open queue | A05 | W-M05.01 | A-M05.01 | [Web](#e-m05) |
| FR-M05.02 | FR-M05 | Open comparison | A05 | W-M05.02 | A-M05.02 | [Web](#e-m05) |
| FR-M05.03 | FR-M05 | Record assessment | A05 | W-M05.03 | A-M05.03 | [Service](#e-m05) |
| FR-M05.04 | FR-M05 | Reject or request changes | A05 | W-M05.04 | A-M05.04 | [Service](#e-m05) |
| FR-M05.05 | FR-M05 | Confirm approval | A05 | W-M05.05 | A-M05.05 | [Web](#e-m05) |
| FR-M05.06 | FR-M05 | Open history | A05 | W-M05.06 | A-M05.06 | [Web](#e-m05) |
| FR-M06.01 | FR-M06 | Filter trace matrix | A06 | W-M06.01 | A-M06.01 | [Web](#e-m06) |
| FR-M06.02 | FR-M06 | Open downstream evidence | A06 | W-M06.02 | A-M06.02 | [Web](#e-m06) |
| FR-M06.03 | FR-M06 | Commit baseline change | A06 | W-M06.03 | A-M06.03 | [Web](#e-m06) |
| FR-M06.04 | FR-M06 | Compare identical inputs across baselines | A06 | W-M06.04 | A-M06.04 | [Service](#e-m06) |
| FR-M06.05 | FR-M06 | Reconcile linkage | A06 | W-M06.05 | A-M06.05 | [Service](#e-m06) |
| FR-M06.06 | FR-M06 | Request export | A06 | W-M06.06 | A-M06.06 | [Service](#e-m06) |
| FR-M07.01 | FR-M07 | Filter suite | A07 | W-M07.01 | A-M07.01 | [Web](#e-m07) |
| FR-M07.02 | FR-M07 | Assign run | A07 | W-M07.02 | A-M07.02 | [Web](#e-m07) |
| FR-M07.03 | FR-M07 | Record step | A07 | W-M07.03 | A-M07.03 | [Web](#e-m07) |
| FR-M07.04 | FR-M07 | Attach evidence | A07 | W-M07.04 | A-M07.04 | [Web](#e-m07) |
| FR-M07.05 | FR-M07 | Finish run | A07 | W-M07.05 | A-M07.05 | [Web](#e-m07) |
| FR-M08.01 | FR-M08 | Choose target | A07 | W-M08.01 | A-M08.01 | [Web](#e-m08) |
| FR-M08.02 | FR-M08 | Queue web run | A07 | W-M08.02 | A-M08.02 | [Web](#e-m08) |
| FR-M08.03 | FR-M08 | Inspect status and failure | A07 | W-M08.03 | A-M08.03 | [Web](#e-m08) |
| FR-M09.01 | FR-M09 | Filter triage | A08 | W-M09.01 | A-M09.01 | [Service](#e-m09) |
| FR-M09.02 | FR-M09 | Create draft | A08 | W-M09.02 | A-M09.02 | [Web](#e-m09) |
| FR-M09.03 | FR-M09 | Review suggested wording | A08 | W-M09.03 | A-M09.03 | [Blocked](#e-m09) |
| FR-M09.04 | FR-M09 | Confirm defect | A08 | W-M09.04 | A-M09.04 | [Web](#e-m09) |
| FR-M10.01 | FR-M10 | Inspect readiness | A09 | W-M10.01 | A-M10.01 | [Web](#e-m10) |
| FR-M10.02 | FR-M10 | Open supporting details | A09 | W-M10.02 | A-M10.02 | [Web](#e-m10) |
| FR-M10.03 | FR-M10 | Attempt release action | A09 | W-M10.03 | A-M10.03 | [Service](#e-m10) |
| FR-M11.01 | FR-M11 | Prepare API request | A07 | W-M11.01 | A-M11.01 | [Web](#e-m11) |
| FR-M11.02 | FR-M11 | Submit API job | A07 | W-M11.02 | A-M11.02 | [Web](#e-m11) |
| FR-M11.03 | FR-M11 | Inspect response | A07 | W-M11.03 | A-M11.03 | [Web](#e-m11) |
| FR-M12.01 | FR-M12 | Open impact selection | UC-OPS A07 | W-M12.01 | A-M12.01 | [Web](#e-m12) |
| FR-M12.02 | FR-M12 | Confirm selection | UC-OPS A07 | W-M12.02 | A-M12.02 | [Web](#e-m12) |
| FR-M12.03 | FR-M12 | Submit regression run | UC-OPS A07 | W-M12.03 | A-M12.03 | [Web](#e-m12) |
| FR-M12.04 | FR-M12 | Compare to baseline | UC-OPS A07 | W-M12.04 | A-M12.04 | [Web](#e-m12) |
| FR-M13.01 | FR-M13 | Open comparison | A07 | W-M13.01 | A-M13.01 | [Web](#e-m13) |
| FR-M13.02 | FR-M13 | Decide repair proposal | A07 | W-M13.02 | A-M13.02 | [Web](#e-m13) |
| FR-M13.03 | FR-M13 | Request verification | A07 | W-M13.03 | A-M13.03 | [Web](#e-m13) |
| FR-M14.01 | FR-M14 | Select check type | A07 | W-M14.01 | A-M14.01 | [Web](#e-m14) |
| FR-M14.02 | FR-M14 | Submit bounded check | A07 | W-M14.02 | A-M14.02 | [Web](#e-m14) |
| FR-M14.03 | FR-M14 | Compare to profile | A07 | W-M14.03 | A-M14.03 | [Web](#e-m14) |
| FR-M15.01 | FR-M15 | Configure connector | UC-OPS | W-M15.01 | A-M15.01 | [Partial](#e-m15) |
| FR-M15.02 | FR-M15 | Receive verified build event | UC-OPS | W-M15.02 | A-M15.02 | [Service](#e-m15) |
| FR-M15.03 | FR-M15 | Inspect attempts | UC-OPS | W-M15.03 | A-M15.03 | [Service](#e-m15) |
| FR-M16.01 | FR-M16 | Select report | A09 | W-M16.01 | A-M16.01 | [Web](#e-m16) |
| FR-M16.02 | FR-M16 | Open preview or history | A09 | W-M16.02 | A-M16.02 | [Web](#e-m16) |
| FR-M16.03 | FR-M16 | Request export or publication | A09 | W-M16.03 | A-M16.03 | [Web](#e-m16) |
| FR-M17.01 | FR-M17 | Select target | A10 | W-M17.01 | A-M17.01 | [Partial](#e-m17) |
| FR-M17.02 | FR-M17 | Reserve target | A10 | W-M17.02 | A-M17.02 | [Service](#e-m17) |
| FR-M17.03 | FR-M17 | Start remote test | A10 | W-M17.03 | A-M17.03 | [Blocked](#e-m17) |
| FR-M17.04 | FR-M17 | Inspect history | A10 | W-M17.04 | A-M17.04 | [Blocked](#e-m17) |
| FR-M17.05 | FR-M17 | Close lab work | A10 | W-M17.05 | A-M17.05 | [Partial](#e-m17) |
| QR-01.01 | QR-01 | Access parity | UC-SYS | W-Q1.01 | A-Q1.01 | [Partial](#e-q01) |
| QR-01.02 | QR-01 | Production controls | UC-SYS | W-Q1.02 | A-Q1.02 | [Partial](#e-q01) |
| QR-02.01 | QR-02 | Responsive layout | UC-SYS | W-Q2.01 | A-Q2.01 | [Web](#e-q02) |
| QR-02.02 | QR-02 | Native continuity | UC-SYS | W-Q2.02 | A-Q2.02 | [Blocked](#e-q02) |
| QR-03.01 | QR-03 | Mode resolution | UC-SYS | W-Q3.01 | A-Q3.01 | [Web](#e-q03) |
| QR-03.02 | QR-03 | Preference persistence | UC-SYS | W-Q3.02 | A-Q3.02 | [Service](#e-q03) |
| QR-03.03 | QR-03 | Semantic tokens | UC-SYS | W-Q3.03 | A-Q3.03 | [Partial](#e-q03) |
| QR-04.01 | QR-04 | Execution boundary | A07 A10 | W-Q4.01 | A-Q4.01 | [Web](#e-q04) |
| QR-04.02 | QR-04 | Job continuity | A07 A10 | W-Q4.02 | A-Q4.02 | [Service](#e-q04) |
| QR-05.01 | QR-05 | Scoring | A09 | W-Q5.01 | A-Q5.01 | [Service](#e-q05) |
| QR-05.02 | QR-05 | Override | A09 | W-Q5.02 | A-Q5.02 | [Service](#e-q05) |
| QR-06.01 | QR-06 | Evidence classification | A04 A05 A06 | W-Q6.01 | A-Q6.01 | [Service](#e-q06) |
| QR-06.02 | QR-06 | Temporal comparison | A04 A05 A06 | W-Q6.02 | A-Q6.02 | [Service](#e-q06) |
| QR-06.03 | QR-06 | Approval integrity | A04 A05 A06 | W-Q6.03 | A-Q6.03 | [Service](#e-q06) |
| QR-07.01 | QR-07 | Security | A01 A02 A07 A10 | W-Q7.01 | A-Q7.01 | [Service](#e-q07) |
| QR-07.02 | QR-07 | Concurrency | A01 A02 A07 A10 | W-Q7.02 | A-Q7.02 | [Service](#e-q07) |
| QR-07.03 | QR-07 | Reliability | A01 A02 A07 A10 | W-Q7.03 | A-Q7.03 | [Service](#e-q07) |
| QR-07.04 | QR-07 | Auditability | A01 A02 A07 A10 | W-Q7.04 | A-Q7.04 | [Partial](#e-q07) |
| QR-07.05 | QR-07 | Privacy | A01 A02 A07 A10 | W-Q7.05 | A-Q7.05 | [Partial](#e-q07) |
| QR-07.06 | QR-07 | Artifact integrity | A01 A02 A07 A10 | W-Q7.06 | A-Q7.06 | [Service](#e-q07) |
| QR-07.07 | QR-07 | Worker recovery | A01 A02 A07 A10 | W-Q7.07 | A-Q7.07 | [Service](#e-q07) |
| QR-07.08 | QR-07 | Cancellation | A01 A02 A07 A10 | W-Q7.08 | A-Q7.08 | [Service](#e-q07) |
| QR-07.09 | QR-07 | Maintainability | A01 A02 A07 A10 | W-Q7.09 | A-Q7.09 | [Service](#e-q07) |
| QR-07.10 | QR-07 | Scalability | A01 A02 A07 A10 | W-Q7.10 | A-Q7.10 | [Service](#e-q07) |
| QR-07.11 | QR-07 | Performance | A01 A02 A07 A10 | W-Q7.11 | A-Q7.11 | [Partial](#e-q07) |
| QR-07.12 | QR-07 | Recovery | A01 A02 A07 A10 | W-Q7.12 | A-Q7.12 | [Partial](#e-q07) |
| QR-08.01 | QR-08 | Accessibility | UC-SYS | W-Q8.01 | A-Q8.01 | [Partial](#e-q08) |
| QR-08.02 | QR-08 | Usability | UC-SYS | W-Q8.02 | A-Q8.02 | [Partial](#e-q08) |
| QR-08.03 | QR-08 | Compatibility | UC-SYS | W-Q8.03 | A-Q8.03 | [Partial](#e-q08) |
| QR-09.01 | QR-09 | Preview | UC-SYS | W-Q9.01 | A-Q9.01 | [Web](#e-q09) |
| QR-09.02 | QR-09 | Palette fallback | UC-SYS | W-Q9.02 | A-Q9.02 | [Partial](#e-q09) |
| QR-09.03 | QR-09 | Save recovery | UC-SYS | W-Q9.03 | A-Q9.03 | [Partial](#e-q09) |

## Evidence by parent

The links identify executed test files and representative screens for each group. The [gallery](../defence/index.html) follows the order of the checkout exercise.

| Scope | Related API tests | Example screen | Boundary |
|---|---|---|---|
| <a id="e-m01"></a>FR-M01 | [auth](../../services/api/tests/test_auth.py) · [workspaces](../../services/api/tests/test_workspaces.py) · [oauth](../../services/api/tests/test_oauth.py) · [providers](../../services/api/tests/test_providers.py) | [projects](../defence/evidence/projects-1440.png) | Email/password and project roles. Live provider sessions unavailable. |
| <a id="e-m02"></a>FR-M02 | [requirements](../../services/api/tests/test_requirements.py) · [review](../../services/api/tests/test_review.py) | [approved](../defence/evidence/approved-1440.png) | Rule-based analysis. No live semantic advice. |
| <a id="e-m03"></a>FR-M03 | [cases](../../services/api/tests/test_cases.py) · [advice](../../services/api/tests/test_advice.py) | [generated](../defence/evidence/generated-1440.png) | Examples and drafts are deterministic. Provider proposals and fusion are incomplete. |
| <a id="e-m04"></a>FR-M04 | [validations](../../services/api/tests/test_validations.py) · [advice](../../services/api/tests/test_advice.py) | [validation](../defence/evidence/validation-1440.png) | Deterministic findings and staleness. Model advice has no production transport. |
| <a id="e-m05"></a>FR-M05 | [case_reviews](../../services/api/tests/test_case_reviews.py) | [case-review](../defence/evidence/case-review-1440.png) | Distinct synthetic identities demonstrate role separation. Independent human review remains outstanding. |
| <a id="e-m06"></a>FR-M06 | [trace](../../services/api/tests/test_trace.py) · [impact](../../services/api/tests/test_impact.py) | [impact-detail](../defence/evidence/impact-detail-1440.png) | Trace to manual results and defects, impact mappings and denial of matrix export. |
| <a id="e-m07"></a>FR-M07 | [runs](../../services/api/tests/test_runs.py) · [execution](../../services/api/tests/test_execution.py) | [run-finished](../defence/evidence/run-finished-1440.png) | Restricted redacted receipt only. No arbitrary upload. |
| <a id="e-m08"></a>FR-M08 | [automation](../../services/api/tests/test_automation.py) · [execution](../../services/api/tests/test_execution.py) | [worker-evidence](../defence/evidence/worker-evidence-1440.png) | Allowlisted local Chrome checkout and protected failure screenshot. |
| <a id="e-m09"></a>FR-M09 | [defects](../../services/api/tests/test_defects.py) · [advice](../../services/api/tests/test_advice.py) | [defect-draft](../defence/evidence/defect-draft-1440.png) | Manual reproduction and confirmation. No AI wording in the user flow. |
| <a id="e-m10"></a>FR-M10 | [readiness](../../services/api/tests/test_readiness.py) | [release-evidence](../defence/evidence/release-evidence-1440.png) | Facts and denial of direct writes. No approved score or decision. |
| <a id="e-m11"></a>FR-M11 | [automation](../../services/api/tests/test_automation.py) | [request-draft](../defence/evidence/request-draft-360.png) | Constrained profiles, private draft, bounded status and assertion fields. |
| <a id="e-m12"></a>FR-M12 | [regression](../../services/api/tests/test_regression.py) · [automation](../../services/api/tests/test_automation.py) | [regression-scope](../defence/evidence/regression-scope-1440.png) | Reviewed scope and manual comparison. Worker binding also tested at service level. |
| <a id="e-m13"></a>FR-M13 | [automation](../../services/api/tests/test_automation.py) | [verification](../defence/evidence/verification-1440.png) | One moved button. Candidate approval is separate from verification. |
| <a id="e-m14"></a>FR-M14 | [automation](../../services/api/tests/test_automation.py) | [worker-evidence](../defence/evidence/worker-evidence-1440.png) | One header measured in browser flow. Latency and named button checked in tests. |
| <a id="e-m15"></a>FR-M15 | [automation](../../services/api/tests/test_automation.py) | — | Local signed build inbox. Live provider connection, external delivery and reconciliation unverified. |
| <a id="e-m16"></a>FR-M16 | [reports](../../services/api/tests/test_reports.py) | [summary](../defence/evidence/summary-1440.png) | Three summaries in Chrome. Other templates tested at service level. Publication denied. |
| <a id="e-m17"></a>FR-M17 | [automation](../../services/api/tests/test_automation.py) | — | Empty inventory and simulated lease control. No device session, capture or cleanup proof. |
| <a id="e-q01"></a>QR-01 | [foundation](../../services/api/tests/test_foundation.py) · [m01_contract](../../services/api/tests/test_m01_contract.py) | — | No opposite-client session. Local profiles exist in the local build. |
| <a id="e-q02"></a>QR-02 | [workspaces](../../services/api/tests/test_workspaces.py) | [request-draft](../defence/evidence/request-draft-360.png) | Web reflow sampled. Rotation and saved draft continuity await a device. |
| <a id="e-q03"></a>QR-03 | [workspaces](../../services/api/tests/test_workspaces.py) | [appearance](../defence/evidence/appearance-1440.png) | Browser mode changes. All 72 setting combinations read via a second API session. Full visual matrix pending. |
| <a id="e-q04"></a>QR-04 | [execution](../../services/api/tests/test_execution.py) · [automation](../../services/api/tests/test_automation.py) | [verification](../defence/evidence/verification-1440.png) | Backend dispatcher, fenced completion and history. Native initiation still pending. |
| <a id="e-q05"></a>QR-05 | [readiness](../../services/api/tests/test_readiness.py) | [release-evidence](../defence/evidence/release-evidence-1440.png) | Score absent, overrides unavailable and writes refused. Valid policy unavailable. |
| <a id="e-q06"></a>QR-06 | [validations](../../services/api/tests/test_validations.py) · [impact](../../services/api/tests/test_impact.py) · [case_reviews](../../services/api/tests/test_case_reviews.py) | [validation](../defence/evidence/validation-1440.png) | Synthetic regression and decision-integrity fixtures. No research outcomes. |
| <a id="e-q07"></a>QR-07 | [auth](../../services/api/tests/test_auth.py) · [workspaces](../../services/api/tests/test_workspaces.py) · [execution](../../services/api/tests/test_execution.py) · [automation](../../services/api/tests/test_automation.py) · [foundation](../../services/api/tests/test_foundation.py) | — | Selected protections only. Audit completeness, service timing coverage and a fresh restoration drill remain open. |
| <a id="e-q08"></a>QR-08 | [workspaces](../../services/api/tests/test_workspaces.py) | — | Keyboard drawer and browser samples only. No user study, screen-reader run or compatibility matrix. |
| <a id="e-q09"></a>QR-09 | [workspaces](../../services/api/tests/test_workspaces.py) | [appearance](../defence/evidence/appearance-1440.png) | Browser preview and save. Native dynamic palette and full save recovery unverified. |

## Worked acceptance trace • proposed fixture only

Use synthetic project P, distinct author and reviewer accounts, and an analyst permitted to inspect P. Apply the same assertions on web and Android, reversing the originating client on the second run. No activities in this example have been executed. Use the same case revision throughout a comparison, then create a new one for any correction.

| Step and requirement | Input or event | Expected observation | Evidence to capture |
|---|---|---|---|
| FR-M02.03, FR-M02.04 | “Refunds normally allowed.” | Ask for decision conditions. Do not generate a numeric limit. | Original source ID, question and clarification reference |
| FR-M02.06, FR-M02.07 | V1 clause C1 approves a positive whole-BDT refund exactly when amount ≤ 5000, all other conditions met. C2 independently requires a receipt. | Deny author approval. Independent approval activates the reviewed revision. | Reviewer and denial records, revision and rule hashes |
| FR-M03.03, FR-M03.04 | Derive boundary examples and inspect a synthetic draft that also predicts approval at 6000, settlement tomorrow and a receipt. | Include 4999, 5000 and 5001. Distinguish rule examples from supplied draft claims. | Inputs, origin, ordered steps and assertion IDs |
| FR-M04.02, FR-M04.03, FR-M04.04 | Cite C1 for approval and C2 for receipt. No timing clause exists. Add a separate ambiguous exception variation. | Approval contradicted, timing unsupported, receipt supported under C2. Ambiguous variation held for review. Neither block can be waived. | Finding type per assertion, source span and attempted action |
| FR-M03.05, FR-M04.06, FR-M05.05 | Change approval to rejection and remove timing. Validate, submit and approve independently. | Current eligibility points to the corrected case only. Historical links remain available. Obsolete revision cannot become current via replay. | New hash, decision rationale and previous record |
| FR-M06.03, FR-M06.04, QR-06.02 | Activate V2 replacing 5000 with 10000. Include an unchanged approval at 4000 as control. | 6000 rejection becomes stale and contradictory. Approval at 4000 stays supported under the revised rule. Receipt remains unaffected. Hold affected case. | Old and new truth, relevance, individual findings and case eligibility |
| FR-M04.01, FR-M05.05, QR-06.03 | Correct the stale case, validate and attempt approval while the baseline changes again. | Reject the obsolete submission. Only fresh review of a current snapshot restores eligibility. | Write response, baseline hash, decision and cross-client state |

Before claiming success, record the expected hold for a missing link, denial for an unauthorized direct request and single committed effect for a lost-response retry as specified by the shared controls. A reviewer must be able to reconstruct the source-to-decision chain without model output being treated as ground truth.
