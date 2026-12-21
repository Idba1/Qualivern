# Qualivern implementation queue

Persistent queue for the autonomous module workflow. Any contributor (Claude Code, Codex or Gemini) resumes from the first row marked **Next** or from the first unblocked row. Recheck `git status`, [progress](PROGRESS.md) and the [decisions](../requirements/open-decisions.md) before starting.

Status terms:

- **Implemented** — code exists on the API, web and native clients.
- **Tested** — automated tests pass on all three layers, plus the Chrome end-to-end run where listed.
- **Partially verified** — some layers or paths have no automated or runtime evidence.
- **Blocked** — needs a decision, credential, device or approval that is not available.
- **Pending** — not started.

Nothing in this queue is accepted. No academic, business or client acceptance test has passed by implication.

## Sequence and dependency reconciliation

The owner's requested order is kept. Two documented dependencies change what can run:

1. Every module after M02 depends on an **approved** requirement revision. Under the [partial D2 decision](../requirements/open-decisions.md), administrators can assign independent reviewers to other members. Authors cannot approve. A workspace without an independent reviewer cannot approve its requirements.
2. **D3 blocks model calls** in M02, M03 and M04. The local workflow uses deterministic rules and requires human decisions. Automatic semantic clearance and evidence carry-forward remain disabled.

Later modules also carry their own gates (D4 execution workers, D5 QRS and overrides, D6 targets and CI/CD, D7 export and publication, D8 devices).

## Queue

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
| 13 | M12 Regression Testing, manual channel | **Next** | M06 impact, approved cases and M07 manual runs exist. | Automated channels need D4 and D6. |
| 14 | M13 Self-Healing | **Blocked** | — | M08 locator evidence. |
| 15 | M15 DevOps and CI/CD | **Blocked** | — | D6. |
| 16 | M10 Release Readiness | **Blocked** | — | Evidence from M07–M14. QRS and overrides stay disabled (D5). |
| 17 | M16 Report Generation | **Blocked** | — | Export and publication need D7. |

## Next task

**M12 Regression Testing on the manual channel.** M08, M11, M17 and M14 stay blocked on D4 workers and D6 targets, so M12 is the next eligible module. An independent reviewer opens the impact of the current baseline, sees directly affected approved cases ranked with reasons, adds unaffected cases only with a written reason, and freezes the exact case revisions, baseline and rationale (FR-M12.01–02). A tester then creates a manual run from the frozen scope only (FR-M12.03, manual channel). Results compare against the previous baseline's runs per case, with new, removed and unobserved cases marked (FR-M12.04). Selection never creates a pass. A changed baseline invalidates the selection.
