# Verification strategy • planned, no application tests executed

The [RTM](../requirements/requirements-traceability-matrix.md) controls individual acceptance IDs. W denotes responsive web and A native Android. Each range below applies to **both** prefixes, e.g. M01.01 means W-M01.01 and A-M01.01. Shared HTTP checks exercise both authentication forms. Run positive, alternate, exception, denied, reopen and cross-client variants as applicable. Keep fixtures synthetic and reset isolated test state. Do not aim any test at production or an arbitrary endpoint.

| Acceptance range | Verification layer and fixture | Evidence required |
|---|---|---|
| M01.01–07 | API contract, PostgreSQL integration and two-client sign-in. Two projects, expired user, explicit creator and revoked admin. | No account disclosure, cross-project read, duplicate create or self-escalation. Logout and personal preference isolation. |
| M02.01–07 | Unit and transaction checks for edits, clarification, frozen spans and two simultaneous decisions. | A stale write loses without overwriting. No unresolved limit becomes a rule. |
| M03.01–07 | Golden provider fixtures for malformed response, timeout, duplicate, unknown result and confirmed bounds. | No unapproved transmission or retry. Provenance and ordered test data survive reopening. |
| M04.01–06 | Pure verifier and persisted findings with missing, wrong-version, ambiguous and contradictory sources. | Each atomic finding, no AI clearance, no execution. |
| M05.01–06 | Authorization matrix with author/editor reassignment, independent confirmation and stale decision. | Rationale and subject hashes retained. Self-approval and replay denied. |
| M06.01–06 | V1/V2 example, unrelated edit, removal, split and missing linkage. | Reconciliation, stale flag and support preservation. No trace export. |
| M07.01–05, M09.01–04 | Assigned manual steps, interruption, quarantined upload, draft from a failure. | No false pass. A human confirms a complete defect once. |
| M08.01–03, M11.01–03 | Mock worker first, then permitted owned browser and API fixtures only. | Revoked scope blocks dispatch. Observed response is distinct from expected behavior. |
| M10.01–03, M16.01–03 | Historical evidence with expired or inaccessible links, report templates and guarded routes. | No score, release, override, publication or export. Stale data labeled. |
| M12.01–04, M13.01–03 | Selection across pages and simulated locator change. | Dispatch exact approved IDs. Repair keeps assertions and requires a separate run. |
| M14.01–03, M15.01–03 | Mock threshold outcomes, replayed build events and revoked connector. | Missing limits stop work, repeated event has one effect. |
| M17.01–05 | Simulate lease loss, concurrent requests, redaction and failed cleanup before any approved device session. | Separate target identity, fenced results, quarantine and reservation history. |
| Q1.01–02, Q2.01–02, Q3.01–03, Q8.01–03, Q9.01–03 | Browser and Android interaction tests for parity, preferences, resizing and accessibility. | Same saved IDs, labels and denials. No simulation switches. |
| Q4.01–02, Q5.01–02, Q6.01–03 | Contract restrictions, verified fixtures and lost connections. | Server-only execution, disabled policies, atomic verification and no automatic approval. |
| Q7.01–12 | Cross-project denial, concurrency, rollback, evidence integrity, interruption, cancellation, load and restore. | One committed effect, no secret leakage, complete timing and restored links. |

## Test boundaries

1. **Unit and contract checks.** Use pytest for domain transitions and predicates. Validate the OpenAPI document and every reference. Compare actual HTTPX response media type, required fields, enum, headers and problem code with the contract. Test browser CSRF, bearer-only native, mixed credentials, unknown fields and missing preconditions. Check both typed client mappings against the same JSON examples. Fail a breaking schema diff on the current major.
2. **Integration and recovery.** Use a disposable PostgreSQL 18 database with the real migration chain. Check a new schema and an upgrade with old data. Exercise foreign keys across projects, role loss before commit, simultaneous approval versus edit, duplicate key with altered payload, injected audit failure and late worker result. Restore a known-good backup and compare evidence digests. Inject a corrupted copy to verify refusal. Never substitute SQLite for PostgreSQL locking evidence.
3. **Web and Android.** Use Vitest, Testing Library and [Playwright](https://playwright.dev/docs/intro) across Chromium, Firefox and WebKit. Test 360, 390, 768, 1024, 1440 px, intermediate widths and the additional RTM samples. Check focus, zoom, enlarged text, keyboard-only navigation, screen reader announcements, contrast and automated axe findings. Verify all 72 mode, accent and background combinations and device palette failure. Android uses JVM tests for state, MockWebServer for transport, Compose instrumentation, rotation, offline resume, TalkBack and approved physical-device tests. Appium is reserved for M17, separate from client quality tests.
4. **Execution and security.** Test sterile mock targets and synthetic canaries before any approved worker run. Validate redaction, worker scope, resource limits, project boundaries and cancellation. Measure p95 time, queue delay, throughput, errors and recovery under approved workloads only. No performance threshold is inferred. Stop when resource or scope limits are reached.
5. **Research.** Run the [predeclared evaluation](../research/evaluation-plan.md) separately from software acceptance. Keep pilot families out of holdout. Preserve blinded labels, baseline budgets, first responses, rejected cases, human corrections and confidence intervals. No execution effectiveness claim without the additional authorized experiment.

Use the [test evidence template](../project/ai-development-workflow.md) with path variant, revision, device, actual result and redacted artifact. A skipped test remains unverified. Require review of failed acceptance criteria before claiming a delivered milestone.
