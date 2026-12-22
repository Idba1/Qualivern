# Qualivern defence readiness

**23 December 2026 · Local audit from `71bc042` · Tested application `36d11ab`**

**Ready for a bounded synthetic demonstration. Full system acceptance remains open.** A local checkout requirement reached a frozen release evidence report across two baselines. The application withheld the score and decision. The standalone dispatcher completed four successful checks and preserved the deliberately induced locator failure. No independent human review, academic evaluation, live model comparison or release occurred.

[Open the offline walkthrough](../defence/index.html) · [Test output](../defence/results.txt) · [Run record and hashes](../defence/evidence/acceptance.json) · [Viewport and gate facts](../defence/evidence/viewports.json) · [Child RTM](../requirements/requirements-traceability-matrix.md)

## Reproduce on the configured Windows workstation

Use PowerShell 7 in the repository root. The [local guide](../setup/local-development.md) lists the private PostgreSQL cluster at migration 0018, local certificate, installed offline build dependencies, Chrome and Python interpreters. Use one mode at a time on port 8443.

| Purpose | One command | What happens |
|---|---|---|
| Start the application | `pwsh -NoProfile -File .\start.ps1` | Builds the web client and starts loopback HTTPS plus the dispatcher. Open [localhost](https://localhost:8443/) with a provisioned identity. Ctrl+C stops the app and worker. PostgreSQL stays available. |
| Check startup | `pwsh -NoProfile -File .\start.ps1 -Check` | Checks the build, TLS, API and runtime database access without claiming jobs. |
| Rehearse the defence | `pwsh -NoProfile -File .\start.ps1 -Defence` | Runs the headless workflow in `qualivern_test` with temporary synthetic users, a project-scoped worker, external browser requests blocked and live integrations disabled. The command closes both child processes. |

The [rehearsal](../../scripts/browser_qa.py) writes to `.local/evidence` and removes its own disposable project data after checking persistence. It does not leave a demonstration login or populate the development database. The test browser is isolated for the private TLS identity. No machine trust setting was changed. The normal browser may warn about the private certificate. The startup check and isolated service pair were exercised. A sustained interactive development session was outside this rehearsal.

After a replay, run `.\services\api\.venv\Scripts\python.exe scripts/verify_defence.py`. Use `--curated` to verify the committed exhibit instead. The verifier checks SHA-256 against the captured record, width coverage, time ordering, outcomes and withheld permissions. The hashes detect inconsistencies within this pack. They carry no independent attestation. Fresh runs use different timestamps, identifiers and hashes. Keep raw screenshots local. The selected exhibits show synthetic identities and the synthetic checkout only.

## Six-minute presentation

| Time | Demonstrate | Evidence and expected result |
|---|---|---|
| 0–1 min | Show the [360 px editor](../defence/evidence/requirement-new-360.png), clarify vague terms and confirm the three-second rule. | A second identity pins [requirement revision 3](../defence/evidence/approved-1440.png). The baseline is distinct from the revision number. |
| 1–2 min | Generate four drafts. Change a prediction and inspect [validation history](../defence/evidence/validation-1440.png). | Contradictions, unsupported predictions and held findings stay distinct. Show the [separate confirmation](../defence/evidence/case-review-1440.png) for a corrected case. |
| 2–3 min | Record the failure, attach a redacted status receipt and confirm BUG-1. | Follow [trace links](../defence/evidence/trace-1440.png) and [RUN-1](../defence/evidence/run-finished-1440.png). A new five-second limit triggers comparison. Reconcile one link, rebase and verify a [fixed regression](../defence/evidence/regression-scope-1440.png). |
| 3–4 min | Show the [administrator summary](../defence/evidence/local-summary-1440.png). Generate two further cases and approve the order-number criterion. | One accepted local export of RPT-2 was audited. A colleague’s snapshot did not expose the save control. The [private API draft](../defence/evidence/request-draft-360.png) caused no dispatch. |
| 4–5 min | Open the [failed browser step](../defence/evidence/worker-evidence-1440.png), then the [locator proposal](../defence/evidence/locator-review-1440.png). | The reviewer confirms a unique button match. [Verification](../defence/evidence/verification-1440.png) is a separate job using the original assertion. |
| 5–6 min | Explain the [readiness screen](../defence/evidence/release-evidence-1440.png) and [RPT-3](../defence/evidence/summary-1440.png). | Show why a passing retry or repair cannot authorize release. The original failure remains visible after an API restart and fresh sign-in. |

## What was verified

The final clean Chrome run lasted approximately 116 seconds from fixture setup to database checks, excluding the initial build. The receipt uses UTC on 22 December. The workstation date was 23 December in Bangladesh. The two backend passes exercise overlapping tests. Their counts must not be added as distinct requirements.

| Check | Observed result |
|---|---|
| API and PostgreSQL | 161 passed on the migration role. The restricted runtime passed 154, with seven privileged fixtures skipped for direct account or expiry changes, CLI use and audit reads. No failing checks. |
| Browser and build | Production typecheck and build passed. All 42 tests in 12 web files passed. Chrome 159.0.8154.108 exercised 38 states in 255 captures. Each state fit at 320, 360, 768, 1366, 1440 and 1920 CSS pixels. A further 15 samples at 390 and 12 at 1024 passed. All 38 states fit at 768 with 200% root text. |
| Preferences and access | All 72 mode, accent and background combinations round-tripped between API sessions. Browser preview followed OS brightness only in System. Escape closed the mobile menu and returned focus. |
| Database persistence | The API and worker exited. A new API process and fresh Chrome session reopened RPT-3, five attempts and the protected screenshot. A separate SQL session checked source relationships, actor identities, six cases, three recorded case decisions, three snapshots, the export audit and logout. PostgreSQL 18.7 itself remained running. |
| Android | Offline debug app and instrumentation APK builds passed. 42 JVM tests passed, none skipped. Lint reported zero errors and one OldTargetApi warning at target 36. [Output and APK digests](../defence/results.txt) distinguish the built artifacts. No on-device tests ran. |
| Evidence pack | All 255 original PNGs matched the record locally. The retained 20 also matched. The offline gallery loaded all 20 at 320, 360, 768 and 1440 px without page overflow. |

The [worker record](../defence/evidence/acceptance.json) binds the attempts to a single case version and assertion digest. The API GET, Chrome checkout and response header passed. The moved control failed. The separate locator verification passed. The deliberately failed control is part of the expected result.

**Seven available evidence sources do not imply seven passing gates.** Mobile evidence was unavailable. The selected baseline had two uncovered clauses, three unapproved cases, five unresolved impact comparisons, one confirmed defect on an earlier baseline and one failed automated attempt. The score was null. The decision was withheld and both decision permissions were false.

## Module findings

The [SRS](../requirements/SRS.md) and [RTM](../requirements/requirements-traceability-matrix.md) contain the same 110 unique children under 17 functional and nine quality parents. The RTM classifies 60 browser observations, 28 service observations, 17 partial paths and five blocked paths. These are evidence categories. No parent is fully accepted across both platforms. “Verified local” below refers to the stated behavior within the authorized fixture.

| Module | Status | Verified behavior and remaining gap |
|---|---|---|
| M01 Workspace | Partial | Password sign-in, wrong-password handling, projects, roles, personal settings and logout worked. Provider flows have simulated tests only. |
| M02 Requirements | Partial | Revisions, questions, spans, rule confirmation and baseline decisions worked. Analysis uses rules. Open-ended semantic extraction remains limited. |
| M03 Generation | Partial | Supported boundary and functional examples, edits, history and archive have coverage. Generated drafts have no live model contribution or end-to-end fusion of model proposals. |
| M04 Validation | Verified local | Supported, contradicted, unsupported and held assertions were distinguished. Older attempts lost eligibility. Model-assisted validation remains outside this proof. |
| M05 Review | Verified local | Queue filtering, comparison, rationale and independent-account confirmation worked. Tests cover stale approvals and held assessments. Human performance is unknown. |
| M06 Traceability | Verified local | Clause-to-case links, manual run and defect references, changed baseline, reconciliation and rebase worked. Export stays denied. Coverage is incomplete in the sample itself. |
| M07 Manual testing | Verified local | Assignment, step outcomes, protected status receipt and final outcome worked. General file uploads are disabled. |
| M08 Web automation | Verified local | The dispatcher ran real Chrome on a fixed local checkout, retained the failure and gated screenshot reads. Arbitrary sites and scripts are unsupported. |
| M09 Defects | Partial | The tester drafted, edited and confirmed a failure with source evidence. AI wording is absent from the operating workflow. |
| M10 Readiness | Verified local | Current and historical facts, blockers, timestamps and policy denial are enforced. An actual release decision, override and QRS remain disabled. |
| M11 API testing | Verified local | Private profile draft, loopback GET, negative POST and timeout coverage. Redacted results separate timing and order fields. The builder is limited to predefined requests. |
| M12 Regression | Verified local | Candidate rationale, a frozen scope and a manual comparison marked fixed were exercised. Automated scope binding has API tests. |
| M13 Self-healing | Verified local | The moved button required independent-account rationale and a separate execution. Only a unique locator replacement is supported. |
| M14 Non-functional | Verified local | Header check ran in the demonstration. Tests also exercise single-request latency and a named control. These narrow checks establish neither load capacity nor broad security or accessibility conformance. |
| M15 CI/CD | Partial | Signed local build input, binding, replay and revocation have service tests. No external repository connection, hosted webhook delivery or live pipeline reconciliation was demonstrated. |
| M16 Reports | Verified local | Four preview templates, frozen history and a restricted JSON summary. The administrator must own the current snapshot and be within 24 hours. Publication and unrestricted downloads remain disabled. |
| M17 Mobile testing | Blocked | Empty inventory and simulated lease exclusivity and quarantine were checked. No live device job, step screenshot, interruption or cleanup evidence exists. |

## Acceptance defects and design comparison

- **Startup and worker isolation.** A preflight that queried a migration-only table failed for the service role. It now probes runtime tables without reading records. The rehearsal dispatcher claims only its project. The [execution tests](../../services/api/tests/test_execution.py) exercise saturation, fencing, cancellation, retry bounds, corruption and expiry. The worker boundary is a separate process and temporary directory for fixed trusted operations. Untrusted program isolation remains unsupported.
- **Readiness.** Historical trace and impact destinations now keep their baseline. The service separates earlier confirmed defects from current totals and groups failed attempts without duplicate keys. An empty job history and unavailable lab have different explanations. The first targeted run found a serialized timestamp conversion error. The correction passed both full suites.
- **Reports.** The server rechecks eligibility on replay, validates stored content before reopening and exporting, and checks current baseline under lock. Both clients use the server permission. [Tests](../../services/api/tests/test_reports.py) cover wrong owner, expiry, changed digest, source exclusion and blocked publication. Eligibility applies when requesting a copy. Exported local files cannot be remotely revoked.
- **Reflow.** At 768 px with text doubled, the requirement page occupied 801 px. Changes to wrapping, responsive containers, typography and control sizing brought the measured width back to 768 px. The browser checks measure page overflow. They do not prove every label is readable, every table cell is reachable or all assistive technology works.

The audit inspected the [Figma browser contract](https://www.figma.com/design/L9vgeJKueBgxprlrwVyAwA?node-id=15-617) and [native directory](https://www.figma.com/design/L9vgeJKueBgxprlrwVyAwA?node-id=17-1280), and inventoried headings and actions in the 33 HTML screens across 28 folders in the historical TestPilot freeze. The local archive SHA-256 was `6858ce3d023b333386ed2b4f6c1aa5c631dcefcf4054481974a5a6c6f80dd1f1`. Qualivern branding follows QUAL-DES-004.

The web implementation retains the indigo/slate defaults, sidebar, drawer, stacked narrow forms and local table scrolling. It consolidates M08, M11, M13, M14, M15 and M17 into Execution. The dedicated workspaces, detailed API collection editor, full connector views and mobile studio shown in the freeze are not reproduced in full. Generated results and review evidence share case views. The Android handoff lists 43 module views. Its directory and reference states are design inputs only. No pixel comparison of every frame, device rendering, rotation, screen-reader session or full browser matrix was performed.

## Research limits and open work

The [six objectives](../academic/mid-defense-content.md) and [evaluation plan](../research/evaluation-plan.md) remain separate from engineering acceptance.

| Objective | Evidence | Outstanding |
|---|---|---|
| O1 Schema and tasks | Typed source, case and validation fixtures | Consented task observations and field-level evaluation |
| O2 Persistence and parity | Fresh browser, restarted API, separate database reads and JVM tests | Same-account web-to-native reopen, rotation and offline scenarios |
| O3 Grounded generation | Deterministic cases and [injected provider tests](../../services/api/tests/test_advice.py) | Authorized live transport, paired model arms and omission analysis |
| O4 Contradictions and revision impact | [Refund controls](../../services/api/tests/test_impact.py) change the cap from 5,000 to 10,000 BDT. Rejecting 6,000 becomes stale while approving 4,000 remains supported. | Independent labels, held-out corpus and comparative precision, recall and false-block analysis |
| O5 Human contribution | Reviewer identity separation, immutable assessments and obsolete-decision checks | Independent participants, adjudication, residual errors and time measurements |
| O6 Reproducibility | Versioned fixtures, actual timings, screenshots and executable checks | Preregistered evaluation, model settings and study results |

The observed restart demonstrates persistence. A fresh isolated backup restoration with all revision links, audit events, artifacts and injected mismatch rejection was not exercised. QR-07.12 remains open. Service-wide audit completeness and performance under sustained load also remain unverified.

## External prerequisites

No personal action is required for the local rehearsal. Only the following items affect the outstanding integrations.

- **OAuth.** [GitHub developer settings](https://github.com/settings/developers) still presented sign-in. The [Google Auth Platform](https://console.cloud.google.com/auth/clients) required the account holder to decide whether to accept [Google Cloud terms](https://cloud.google.com/terms/). This audit left terms, billing and OAuth application registrations unchanged. Provider verification will still be required after configuration.
- **AI.** No approved free credential and data-handling permission were available together. The [adapter](../../services/api/app/advice.py) uses injected transport only. No request left the machine. For live work the owner must authorize the provider and exact permitted payload and provision free access outside Git. Connecting the transport to user flows and testing it remain engineering work. Never put a key in chat.
- **Android.** ADB found zero devices. The SDK had zero system images and zero AVDs. The acceleration probe returned 6, the hypervisor driver was absent and firmware virtualization reported false. A compatible authorized device can cover the native client. M17 requires a dedicated authorized emulator with the pinned checkout packages. No firmware, security setting or reboot was attempted.
- **Governance.** Only an approved release policy can authorize future decision work. Independent human review and any required academic clearance precede research claims. The local demo requires none of these approvals.

## Recheck the suites

After the startup check, run from the repository root. The test command uses the dedicated test database. The evidence pack contains selected log excerpts with credentials and personal account information excluded.

~~~powershell
& .\scripts\use-tools.ps1 -Android
python scripts/m01.py test
Push-Location apps/web
npm.cmd run build
npm.cmd test
Pop-Location
Push-Location apps/android
.\gradlew.bat --offline --no-daemon --max-workers=2 :app:assembleDebug :app:assembleDebugAndroidTest :app:testDebugUnitTest :app:lintDebug
Pop-Location
~~~

Local history from `71bc042` includes `465d9bd` for startup, `e77f283` for startup records, `5b880cf` for the cross-module rehearsal, `318dc36` for readiness and report access and `36d11ab` for responsive corrections and verifiable capture. Use `git log -1 -- docs/project/defence-readiness.md` to identify the report commit. No remote push, deployment or publication occurred.
