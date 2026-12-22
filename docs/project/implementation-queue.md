# Qualivern implementation queue

Persistent queue for the autonomous module workflow. Any contributor (Claude Code, Codex or Gemini) resumes from the first row marked **Next** or from the first unblocked row. Recheck `git status`, [progress](PROGRESS.md) and the [decisions](../requirements/open-decisions.md) before starting.

Status terms:

- **Implemented** — code exists on the API, web and native clients.
- **Tested** — automated tests pass on all three layers, plus the Chrome end-to-end run where listed.
- **Partially verified** — some layers or paths have no automated or runtime evidence.
- **Blocked** — needs a decision, credential, device or approval that is not available.
- **Pending** — not started.

Nothing in this queue is accepted. No academic, business or client acceptance test has passed by implication.

## Local delivery - 22–23 December 2026

Start with the [defence audit](defence-readiness.md) and the next task below. The [previous module table](local-verification.md) predates this audit. The historical queue is retained for its earlier evidence.

This section supersedes the historical blockers below. All human acceptance remains pending.

- **D4** Fenced local execution and evidence. Three runtime PostgreSQL tests passed for cancellation, queue saturation, late results, retry bounds, tamper rejection and expiry. D4 limits local work to 16 active jobs, 45-second leases, one explicit retry of known incomplete work and 24-hour evidence access. No untrusted code, raw uploads or external execution.

- **M08** Run reviewed checkout checks in offline Chrome. Two runtime tests passed including three real offline Chrome profiles. Web execution test, typecheck and Android unit suite passed. D2/D6 local operator cannot run a case they wrote or reviewed. Only the synthetic criterion Confirmation shows the order number is mapped. No host sandbox for untrusted programs.

- **M11** Exercise allowlisted loopback APIs with masked observations. Three worker tests passed for returned order, missing order and timeout. D6 permits only the worker-owned loopback server. No configurable URLs, client credentials or redirects.

- **M14** Measure bounded checkout profiles and flag breaches. All four profile tests passed including a delayed response and malformed readings. D6 uses a 100 ms synthetic demonstration bound only. No production acceptance threshold or load test.

- **M17** Pin dedicated emulator builds and quarantine uncertain sessions. Debug and instrumentation APKs built. Web execution, Android unit and runtime lease tests passed. ADB saw zero devices, no AVD exists and acceleration check returned 6 with firmware virtualization false. D8 lab disabled without explicit dedicated emulator and two signed-build digests. No device result, firmware change or reboot.

- **M13** Require independent review for locator-only verification. Runtime review flow and Chrome verification passed. Web execution test, typecheck and Android unit suite passed. D2/D6 no self-review, automatic repair, arbitrary selectors or changed assertions. Synthetic tests provide no human approval.

- **M15** Verify and deduplicate project-scoped local build events. Runtime branch, replay and signature revocation test passed. Android unit suite, web execution test and typecheck passed. D6 local builds only. No remote workflow, deployment or release action.

- **M07** Seal status evidence for the latest assigned step. Four runtime run tests, four web run tests, typecheck and Android unit suite passed. D4 permits status-only JSON. Arbitrary uploads are rejected before retention.

- **M09** Show verified status evidence on the source defect. Four runtime defect tests, four web tests, typecheck and Android unit suite passed. D4 retains original step history and human confirmation. No raw attachment distribution.

- **D3** Validate synthetic provider advice separately from deterministic findings. Fifteen adapter and validator tests passed including withholding, malformed output, timeout and stale evidence. D3 no approved free credentials or handling policy. Live M02, M03, M04 and M09 advice unavailable. Independent decisions remain mandatory.

- **M12** Queue frozen web and API regression scopes atomically. Four runtime regression tests passed including a real loopback attempt and rejection of extra scope input. D6 local compatible checks only. No automatic pass from selection.

- **M10** Link M06 automated evidence and constrain configurable readiness inspection. Seven runtime tests and three web tests passed across traceability, regression and readiness. Android unit suite and web typecheck passed. D5 inspection only. No approved release policy, QRS weights, overrides or decisions.

- **M16** Export private aggregate summaries and freeze automated evidence. Four runtime report tests, report UI test, web typecheck and build, Android unit and both APK builds passed. D7 local-only, no publication or trace export. The 24-hour window limits issuance. Downloaded local copies cannot be revoked.

- **M04** Persist pending validator outages and require explicit revalidation. Ten runtime validation tests, ten web case tests, typecheck and Android unit suite passed. D3 no semantic clearance on outage or automatic resubmission. M05 rejects pending review submissions.

- **M01** Add hidden local OAuth configuration and verify provider boundaries. Fourteen runtime tests passed using synthetic credentials. No OAuth file or client settings. GitHub CLI status 1, no gcloud CLI. Browser host unavailable and Chrome activation failed twice. D2 existing identities only. Live sign-in needs provider registration, hidden credential entry and owner linking. No credentials in Git.

- **QA** Exercise real dispatch and restrict screenshot retrieval. 157 migrator tests passed. Web suite 41 passed. Android 41 unit tests and lint passed. Chrome workflow verified commit visibility, logout and the execution view at five widths. D4 screenshots restricted to active execution, tester and reviewer grants. No production evidence.

- **M09** Refer worker failures for independent manual reproduction. Two targeted PostgreSQL checks passed. The full suite passed 158 under the migration role and 151 under the runtime role with seven skips. Web build, 41 web tests, Android debug builds, unit tests and lint completed. D2/D4 keep reproduction independent. A worker cannot file a defect or supply human observations.

- **D4** Share the existing API key with local dispatch and build issuance. Both CLI configuration tests passed on the runtime role. A separate smoke check captured startup settings, verified the Playwright interpreter and built and verified a real offline bundle for 04ddd24 using a temporary key and project. D4/D6 keep keys out of Git, worker fixture children and npm. This verifies local issuance only.

- **QA** Verify local summary downloads and isolate concurrent test assertions. The first concurrent run exposed four assertions counting unrelated browser records. After fixing them, 159 migration-role tests passed and 152 runtime-role tests passed with seven migration-only skips. Chrome passed 92 viewport checks across 32 screens. D7 allows counts and provenance from the administrator’s own current snapshot only. No publication or credential delivery.

- **M09** Preserve reproduction independence after role changes. A PostgreSQL regression reproduced an erroneous HTTP 200 after a real membership change. After the fix, the role-switch referral and ordinary reassignment tests both passed under the runtime role. D2 uses the project membership that requested execution when enforcing independence, including after a role change.

- **M11** Save private API profile drafts without dispatch. PostgreSQL passed 160 migration-role and 153 runtime-role tests with seven expected skips. Web and Android each passed 42 tests. Both APKs and web built. Chrome passed 97 viewport checks on 33 screens, including restoring a saved request after reload. A separate connection verified no job existed. D6 permits only the three fixed API profiles. A draft stores no URL, credential, case or request payload and gives no authority to send.

- **QA** Polish the draft view and record cross-module verification. Final verification passed 160 migration-role and 153 runtime-role API tests with seven expected skips. Web and Android each passed 42 tests. Web and APK builds passed. Chrome ran 97 checks across 33 screens without horizontal overflow. Android lint reported zero errors and one warning. The official consoles were reachable on 23 December. GitHub required login and Google Cloud required a personal terms decision. No registration, billing or live OAuth test. Device execution, live model calls and release decisions remain unavailable.

- **OPS** Start Qualivern over loopback with one PowerShell command. The first smoke run caught an excessive metadata permission requirement. Runtime-only probes, the offline build and the certificate-verified HTTPS check then passed. D4 leaves cluster ownership and role boundaries unchanged. The local launch contract assumes previously installed tools and a provisioned identity.

- **QA** Exercise the checkout through worker evidence and a server restart. Chrome passed 137 viewport checks on 38 screens. A new browser read the frozen report, five attempts and screenshot after restart. The database confirmed four passes, the original locator failure, one version and assertion hash, event ordering and logout. D2/D5 synthetic role accounts exercise review controls only. Readiness withholds release. No live pipeline, research data or human decision.

- **AUDIT-03** Bind readiness facts and local report access to their sources. The first backend check exposed a serialized timestamp error. After correction 37 targeted runtime checks passed with 3 Chrome cases deferred to the full runner. Production web build and 42 web tests passed. Both Android debug APKs, 42 JVM tests and lint passed with one OldTargetApi warning. D5 remains unapproved. D7 allows only a creator administrator's current summary under 24 hours. No physical device result.

- **AUDIT-04** Check reflow and persist synthetic rehearsal evidence. All 255 Chrome samples across 38 screens passed, including a separate 200% text check on every screen at 768 px. The initial requirement page measured 801 px and now fits. All 72 appearance combinations persisted across API sessions. API 161 passed, runtime 154 passed and seven privileged fixtures skipped. Production build and 42 web tests passed. Offline app and test APKs, 42 JVM tests and lint passed with one target warning. Launcher preflight passed. Evidence is synthetic. OAuth consent, live AI permission, native execution, research review and D5 remain outstanding.

- **AUDIT-05** Record system acceptance and the defence rehearsal. A clean replay at 36d11ab verified 255 image hashes, 38 browser states, four passed attempts and one expected locator failure. A fresh API process reopened the protected evidence. All 20 retained pictures loaded at four widths. The RTM separates 60 web observations, 28 service observations, 17 partial and five blocked paths. D3 live traffic, D5 decisions, OAuth setup and live D8 remain unavailable. Review identities were simulated. No human, research or academic acceptance is implied.

## Next task

Stop at the [defence report](defence-readiness.md) per the owner. A future authorized pass can take up the documented gaps, including device parity, provider access, isolated restoration and the independent study.

## Prior sequence and dependencies

Original sequence before the local authorization. Two documented dependencies change what can run:

1. Every module after M02 depends on an **approved** requirement revision. Under the [partial D2 decision](../requirements/open-decisions.md), administrators can assign independent reviewers to other members. Authors cannot approve. A workspace without an independent reviewer cannot approve its requirements.
2. **D3 blocks model calls** in M02, M03 and M04. The local workflow uses deterministic rules and requires human decisions. Automatic semantic clearance and evidence carry-forward remain disabled.

Later modules also carry their own gates (D4 execution workers, D5 QRS and overrides, D6 targets and CI/CD, D7 export and publication, D8 devices).

## Historical queue at da512e0

| # | Module | Status | Evidence | Blocker or next step |
|---|---|---|---|---|
| 1 | M01 Authentication and Project Workspace | Implemented. Tested. Partially verified. | 87 API tests (shared suite), 12 web tests, 17 Android unit tests, Chrome run at 5 viewports. Commits 1cd93b3, b2c746c, 56e0e26, cd50006, 3cdb051, 96b5220, 3499536. | Real Google and GitHub sign-in needs owner OAuth client credentials (none configured, providers report disabled). No emulator or device run. Open: minimum password length, revoked-member reassignment rule. |
| 2 | M02 Requirement Intelligence, author side (FR-M02.01–05) | Implemented. Tested. Partially verified. | API: `test_requirements.py` (6) and `test_m02_contract.py` (1). Web: `Requirements.test.tsx` (3). Android: `RequirementsTest` (5). Chrome run covers create, analyze, answer, reanalyze and submit. Commits b3edc53, 6d12b50, cd7d8fa, 9f511c4. | No emulator or device run. Analysis is deterministic `rules-v1`, not a model (D3). |
| 2b | M02 reviewer side (FR-M02.06 rule confirmation, FR-M02.07 baseline decision) | Implemented. Tested. Partially verified. | 87 API tests incl. self-review, stale tag, incomplete and unsourced rules, atomic baseline replacement and migration 0004 round trip. 12 web tests. 17 Android unit tests. Chrome run: separate reviewer confirms the rule and approves. Commits bb60732, 27ddd01, a08e391. | No emulator or device run. D2 partial decision recorded in open-decisions. |
| 3 | M03 Hybrid Test Generator, rule-based part (FR-M03.01, .03, .04 without model, .05, .06, .07) | Implemented. Tested. Partially verified. | 91 API tests incl. approved-source-only, held rules without a step, the 4999/5000/5001 example, duplicates, successor edits with stale tags and archive history; migration 0005 round trip. 14 web tests. 20 Android unit tests. Chrome run: author generates 4 cases after approval and opens one. Commits a21e513, 54d5e60, bc2960a. | FR-M03.02 model suggestions and edge cases blocked by D3. No emulator or device run. |
| 4 | M04 AI Validation Engine, deterministic paths (FR-M04.01–05) | Implemented. Tested. Partially verified. | 100 API tests, 18 web tests and 23 Android tests. Chrome checked a clear case, three different findings after edits and stale history at five widths. Commits 511424a, 11faa58, 9213094, d3f62da. | FR-M04.06 implemented with M05. AI advice needs D3. No device run or persistent validator-outage queue. |
| 5 | M05 Human-in-the-Loop Review including FR-M04.06 | Implemented. Tested. Partially verified. | 107 API tests, 21 web tests, 27 Android tests. Two-account Chrome flow with comparison at five widths. Commits f6e9139, d753f80, 5de1ff9. | No device run. Held findings require correction before approval. The current baseline must match exactly. |
| 6 | M06 Traceability, trace matrix (FR-M06.01, FR-M06.06) | Implemented. Tested. Partially verified. | 110 API tests incl. distinct states, stale cases after a new baseline, outdated validation, member-only access and denied export. 23 web tests. 28 Android unit tests. Chrome run of the trace page at five widths. Commits 5e7ea46, 80baf4d, 13abd96, 084b14a. | No device run. Open to all project members because analyst grants are undecided (D2). Export denied (D7). |
| 6b | M06 impact comparison and reconciliation (FR-M06.03–05) | Implemented. Tested. Partially verified. | 114 API tests incl. the V1/V2 refund fixture (6000 rejection changed, 4000 approval and receipt unchanged), unmapped changed clauses, independence, clarification, superseded baselines, rebase and migration 0008 round trip. 26 web tests. 30 Android unit tests. Chrome run through a second approval, reconciliation and rebase, verified in the database. Commits d2b737b, 2b10c19, 542867a, 159ffaa, fab9f88, bef6700, 261fadd. | No device run. FR-M06.02 run and defect evidence waits for M07 and M09. No automatic clearance or carry-forward (D3). Runtime-role privileges are covered by the `--runtime-role` pass of `python scripts/m01.py test`. |
| 7 | M07 Manual Testing (FR-M07.01–03, FR-M07.05) and FR-M06.02 run links | Implemented. Tested. Partially verified. | 118 migrator and 111 runtime API tests incl. approved-only binding, per-case tester independence, assignee-only recording, reasons for blocked and skipped, append-only corrections, incomplete never passed, reassignment before start, superseded baselines and disabled evidence. Migration 0009 round trip. 30 web tests. 34 Android unit tests. Chrome run from admin grant to finished run, verified in the database. Commits 8a1d731, aba44e6, 51cd58b, 1f14f13, 7e239c2. | No device run. FR-M07.04 evidence upload disabled until D4. Defect drafts from failed steps wait for M09. |
| 8 | M09 Bug Reporter, manual paths (FR-M09.01, .02, .04) | Implemented. Tested. Partially verified. | 121 migrator and 114 runtime API tests incl. assignee-only drafting from the latest failed attempt, one open defect per failure, author-only edits, required severity and priority, source and baseline rechecks, withdrawal history and project scoping. 34 web tests. 36 Android unit tests. Chrome run from failed step to confirmed defect, verified in the database. Commits 4d5f7a4, fdcbaa8, 9465786, 926d7a4. | FR-M09.03 AI wording disabled (D3). Evidence files wait for D4. Severity scale provisional. Author confirms; independent confirmation undecided. No device run. |
| 9 | M08 Web Automation | **Blocked** | — | Approved cases, D4 workers, D6 targets. |
| 10 | M11 API Testing | **Blocked** | — | Approved cases, D4, D6. |
| 11 | M17 Mobile App Testing | **Blocked** | — | Approved cases, D4, D8 device controls. |
| 12 | M14 Non-Functional Testing | **Blocked** | — | Approved cases, D4, D6. |
| 13 | M12 Regression Testing, manual channel (FR-M12.01–04) | Implemented. Tested. Partially verified. | 124 migrator and 117 runtime API tests incl. ranking by changed impact outcomes, unresolved cases, independent-reviewer freezing, reasons for exclusions and additions, complete accounting, exact-scope runs, invalidation by a newer baseline and comparison. 38 web tests. 38 Android unit tests. Chrome run from freeze to a fixed comparison, verified in the database. Commits 03d28a8, 2ae097e, ec84019. | Automated channels and operator dispatch need D4 and D6. No device run. |
| 14 | M13 Self-Healing | **Blocked** | — | M08 locator evidence. |
| 15 | M15 DevOps and CI/CD | **Blocked** | — | D6. |
| 16 | M10 Release Readiness, read-only view (FR-M10.01–03) | Implemented. Tested. Partially verified. | 126 migrator and 119 runtime API tests incl. stale evidence on a replaced baseline, pending modules, blocker counts, member-only access and the refused decision. 39 web tests. 39 Android unit tests. Chrome run after REG-1. Commits 8f38078, 72799b0, f36b8e8, a539b13. | QRS, thresholds, decisions and overrides need D5. Open to all members (D2 analyst and release-reviewer roles undecided). No device run. |
| 17 | M16 Report Generation, protected previews (FR-M16.01–02, FR-M16.03 refused) | Implemented. Tested. Partially verified. | 129 migrator and 122 runtime API tests cover baseline binding, stale and unavailable sections, immutable reopening, replays, membership and refused export and publication. Migration 0012 round trip. 40 web tests. 40 Android unit tests. Chrome run after RUN-2. Commits 4d23703, 0289397, 7021d5b, 79cfe86, 9102ae0. | Export, publication and protected downloads need D7. Open to all members because D2 analyst grants are undecided. No device run. |
