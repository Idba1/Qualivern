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

1. Every module after M02 consumes an **approved** requirement revision (FR-M02 postcondition, FR-M03, data dictionary `model_requests`). Approval needs an independent reviewer. The [permission matrix](../requirements/permission-matrix.md) states that no grant is approved, and the local policy `m01-local-v1` assigns only `member` and `author`. **D2 blocks approval.**
2. M02 analysis and M03 generation by a model need an approved model route. **D3 blocks model calls.** M02 uses deterministic rules instead.

Later modules also carry their own gates (D4 execution workers, D5 QRS and overrides, D6 targets and CI/CD, D7 export and publication, D8 devices).

## Queue

| # | Module | Status | Evidence | Blocker or next step |
|---|---|---|---|---|
| 1 | M01 Authentication and Project Workspace | Implemented. Tested. Partially verified. | 87 API tests (shared suite), 12 web tests, 17 Android unit tests, Chrome run at 5 viewports. Commits 1cd93b3, b2c746c, 56e0e26, cd50006, 3cdb051, 96b5220, 3499536. | Real Google and GitHub sign-in needs owner OAuth client credentials (none configured, providers report disabled). No emulator or device run. Open: minimum password length, revoked-member reassignment rule. |
| 2 | M02 Requirement Intelligence, author side (FR-M02.01–05) | Implemented. Tested. Partially verified. | API: `test_requirements.py` (6) and `test_m02_contract.py` (1). Web: `Requirements.test.tsx` (3). Android: `RequirementsTest` (5). Chrome run covers create, analyze, answer, reanalyze and submit. Commits b3edc53, 6d12b50, cd7d8fa, 9f511c4. | No emulator or device run. Analysis is deterministic `rules-v1`, not a model (D3). |
| 2b | M02 reviewer side (FR-M02.06 rule confirmation, FR-M02.07 baseline decision) | Implemented. Tested. Partially verified. | 87 API tests incl. self-review, stale tag, incomplete and unsourced rules, atomic baseline replacement and migration 0004 round trip. 12 web tests. 17 Android unit tests. Chrome run: separate reviewer confirms the rule and approves. Commits bb60732, 27ddd01, a08e391. | No emulator or device run. D2 partial decision recorded in open-decisions. |
| 3 | M03 Hybrid Test Generator, rule-based part (FR-M03.01, .03, .04 without model, .05, .06, .07) | Implemented. Tested. Partially verified. | 91 API tests incl. approved-source-only, held rules without a step, the 4999/5000/5001 example, duplicates, successor edits with stale tags and archive history; migration 0005 round trip. 14 web tests. 20 Android unit tests. Chrome run: author generates 4 cases after approval and opens one. Commits a21e513, 54d5e60, bc2960a. | FR-M03.02 model suggestions and edge cases blocked by D3. No emulator or device run. |
| 4 | M04 AI Validation Engine | **Next** | — | Deterministic rule checking of case assertions against confirmed rules can start. AI advice needs D3. |
| 5 | M05 Human-in-the-Loop Review | **Pending** | — | Reviewer role now assignable. Needs M03/M04 cases to review. |
| 6 | M06 Traceability | **Blocked** | — | Derives impact from approved M02–M05 records. |
| 7 | M07 Manual Testing | **Blocked** | — | Needs approved cases from M03/M05. |
| 8 | M09 Bug Reporter | **Blocked** | — | Confirmed defects come from M07 results. |
| 9 | M08 Web Automation | **Blocked** | — | Approved cases, D4 workers, D6 targets. |
| 10 | M11 API Testing | **Blocked** | — | Approved cases, D4, D6. |
| 11 | M17 Mobile App Testing | **Blocked** | — | Approved cases, D4, D8 device controls. |
| 12 | M14 Non-Functional Testing | **Blocked** | — | Approved cases, D4, D6. |
| 13 | M12 Regression Testing | **Blocked** | — | M06 impact and baseline results. |
| 14 | M13 Self-Healing | **Blocked** | — | M08 locator evidence. |
| 15 | M15 DevOps and CI/CD | **Blocked** | — | D6. |
| 16 | M10 Release Readiness | **Blocked** | — | Evidence from M07–M14. QRS and overrides stay disabled (D5). |
| 17 | M16 Report Generation | **Blocked** | — | Export and publication need D7. |

## Next task

**Next:** M04 AI Validation Engine, deterministic part. Check each case assertion against the confirmed rule and cited clause span it relies on (stale source, unsupported value, contradicted predicate) and store immutable per-assertion findings. Keep AI advice disabled until D3. Review the FR-M04 rows in the SRS first. M05 follows.

Work that needs no decision and may run meanwhile:

- Emulator or device run of the M01 and M02 native flows when an AVD or device is available (none is installed on this machine).
- Real Google and GitHub sign-in once the owner supplies OAuth client credentials in the ignored local configuration.
