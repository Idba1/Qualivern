# Qualivern local verification • 23 December 2026

The starting commit was `da512e0` on main. All changes stayed local. The checks used synthetic identities, temporary browser sessions and the project's existing PostgreSQL cluster. This record covers the local development scope. Academic acceptance, independent human decisions, research observations and production release approval remain separate.

## Verification record

| Check | Observed result |
|---|---|
| PostgreSQL 18.7 | The development and test databases both reached additive revision 0018. Separate roles, UTF8, UTC, loopback binding and denied cross-access verified. |
| API and shared contract | `python scripts/m01.py test` passed 160 tests in the first pass and 153 under the runtime role. Seven migration-only checks were skipped in the second pass. Counts overlap. The committed OpenAPI document is version 1.17.0. |
| Web | TypeScript check and production build passed. Vitest passed 42 tests across 12 files. The reports module loads on demand. |
| Browser | Chrome 159.0.8154.108 over local HTTPS. 97 viewport checks on 33 screens at widths drawn from 360, 390, 768, 1024 and 1440 px. No horizontal overflow. Sessions, committed records, attribution and logout checked independently. |
| Automation | Real offline Chrome child through the dispatcher, real single-use loopback HTTP server, bounded delayed responses, locator-only verification, masked observations, role checks, cancellation, expiry and failure handling. Negative fixtures deliberately fail their checkout assertion. |
| Local build | The offline web build at `04ddd24` produced a verifiable signed event using a temporary project and key. API and dispatcher startup settings were captured without running their long-lived loops for this check. Replay and revoked authority were tested separately. |
| Android | 42 JVM tests passed. The debug and instrumentation APKs built offline. Lint had zero errors and one target SDK warning. The installed SDK metadata reader also warned about XML versions. No device or instrumentation execution is claimed. |

## Module coverage

The [progress log](PROGRESS.md) and [decision register](../requirements/open-decisions.md) record each change. The hashes identify the relevant changes in this local series. M02, M03 and M05 retain their existing implementation. Their new coverage includes synthetic advice contracts or cross-module regression.

| Module | Local behavior verified | Remaining limit | Commits |
|---|---|---|---|
| M01 Workspace and authentication | Password sessions, role changes, logout, hidden configuration and simulated linked Google and GitHub sign-in | Live OAuth needs account access and provider registration | `2f57623`, `1f5abf8` |
| M02 Requirements | Clarification, revisions, independent mapping and baseline review | Rule-based analysis. Synthetic advice only | `6f9738c`, `1f5abf8` |
| M03 Test generation | Approved sources, examples and case revision history | Model edge suggestions tested offline only | `6f9738c` |
| M04 Validation | Deterministic findings and blocked pending attempts on outages | Explicit revalidation, no automatic clearance | `5809b31`, `6f9738c` |
| M05 Human review | Submission, held findings, independent confirmation and stale decisions | Synthetic review actors exercise controls only | `5809b31`, `1f5abf8` |
| M06 Traceability | Impact reconciliation, rebase, manual results, defects and automated run links | Trace file distribution disabled | `69a13cf` |
| M07 Manual runs | Assignment, corrections, completion and encrypted status receipts | Status-only attachments. No arbitrary uploads | `e610ee4`, `a9e50f9` |
| M08 Web automation | Approved checkout, offline Chrome, failures, screenshots and referral | Fixed local checkout | `d900b5c`, `df2e488`, `04ddd24` |
| M09 Defects | Latest failed step, source receipt, independent reproduction and confirmation | No automatic filing or live wording provider | `51ed6ac`, `04ddd24`, `a9e50f9` |
| M10 Readiness | Configurable required evidence, age handling and withheld decision | No QRS, override or release authority | `69a13cf` |
| M11 API testing | Private draft, masked GET and POST, timeout and assertion separation | Three fixed loopback profiles | `1175182`, `a26b833` |
| M12 Regression | Exact frozen selections, manual runs and compatible web or API batches | Requires current mapped cases | `54da02a` |
| M13 Self-healing | Moved button, rationale, reviewer decision and separate verification | Locator-only. No assertion changes | `707a921` |
| M14 Non-functional | Single-request latency, accessible name and defensive response header | 100 ms demonstration limit. No production threshold | `c545894` |
| M15 DevOps | Local main build, signed inbox, replay and revocation | Synthetic downstream check only. No hosted pipeline or deployment | `a871b66`, `0d3df27` |
| M16 Reporting | Frozen previews, denied publication and audited administrator aggregate export in Chrome | Issuance for 24 hours on own current previews. Downloaded copies cannot be revoked. Android private cache has build coverage only | `8cdec83`, `1f5abf8` |
| M17 Mobile testing | Pinned emulator configuration, exclusive leases and quarantine tests. Checkout instrumentation compiled | Device execution blocked | `db1fc42` |

Shared execution commits `f8562d1`, `df2e488` and `0d3df27` cover queue fencing, protected evidence and consistent key use. The dispatcher allows 16 active jobs, a 45-second lease, a 30-second child deadline and one explicit retry for a known incomplete result. Lost execution is interrupted. Evidence reads expire after 24 hours and purging requires a running dispatcher. The isolated process runs trusted fixture code under the local user. It cannot accept user programs or arbitrary addresses.

The supported functional criterion is **Confirmation shows the order number**. A current approved, unedited criterion and an independent operator are required. The [local development guide](../setup/local-development.md) explains how to start the service, run the dispatcher, bind the dedicated emulator and configure OAuth.

## Decisions still with people

- The official [GitHub developer settings](https://github.com/settings/developers) opened at sign-in. The [Google Auth Platform](https://console.cloud.google.com/auth/clients) required personal agreement to the [Google Cloud terms](https://cloud.google.com/terms/). The owner must choose the authorized account and decide whether to accept. No terms accepted or billing enabled. No credential belongs in chat or Git.
- The Android acceleration probe returned 6 with firmware virtualization disabled. No AVD or connected ADB device was available. A dedicated authorized emulator on a compatible host is needed for M17. No firmware, security setting or reboot was attempted.
- A live free model requires permitted data handling and authorized credentials. Offline adapters do not send project data. Scoring, overrides and release actions require an approved D5 policy. An independent human must perform real reviews and any academic acceptance.
