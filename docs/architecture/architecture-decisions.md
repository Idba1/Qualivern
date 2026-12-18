# Architecture decision record • 19 December 2026

**Status.** C records owner constraints. T is a recommended engineering choice for QV-003. P requires policy or operational evidence before activation. Supervisor decisions are recorded only when supplied. Neither software selection nor a design mock constitutes academic approval.

| ID | Status | Decision and consequence | Revisit trigger |
|---|---|---|---|
| ADR-01 | C | All 17 modules on responsive web and native Android use one authoritative backend and data store. No direct SQL. M17 is a remote target workflow. | Recorded owner change and academic reconciliation |
| ADR-02 | T | Modular monolith with one database transaction boundary. Splitting review, impact and evidence into services would require distributed consistency and more deployment work. | Independently operated workloads or measured contention that module isolation cannot address |
| ADR-03 | T | React SPA, Kotlin Compose and FastAPI, PostgreSQL 18. A single Python verifier avoids parity drift between application and experiment. | A demonstrated compatibility, staffing or consultation issue. If Python integration proves impractical, reassess NestJS behind the same public contract before building a second service. |
| ADR-04 | T | Treat workspace as the user-facing project. Keep account ownership separate. Use UUIDs, pinned versions, append-only decision history and explicit link provenance. | Genuine multi-project workspace policy or mandatory tenancy model |
| ADR-05 | T / P | Same-origin browser cookie with CSRF. Native token only in process memory. Opaque revocable sessions support immediate grant checks. D2 covers identity provisioning, duration, creator rights, membership bootstrap and reviewer policy. | Institutional federation mandate or approved persistent sign-in requirement |
| ADR-06 | T / P | REST /api/v1 with a contract-first M01 subset. Protect writes by current version and operation key. The API designer must reconcile any generated schema differences before release. | Consumer compatibility break or protocol requirement |
| ADR-07 | T / P | Avoid a broker in the core. Use a transactional job record and isolated workers for execution. Store approved evidence bytes behind a private adapter. D4 governs leases, retries, retention and storage policy. | Measured queue pressure or multi-host storage needs |
| ADR-08 | C / P | AI proposes. Rule results and independent human decisions remain separate. Informal rules require human interpretation. Neither a test link nor AI confidence proves truth. | D3 adjudication, research scope approval and pilot evidence |
| ADR-09 | C / P | Suppress QRS, overrides and unapproved sharing. Separate live integration and device entitlements. | Approved D5–D8 controls for the particular operation |
| ADR-10 | T / P | Start with local development, test isolation and synthetic inputs. No initial Docker, Redis, store account or subscription requirement. | Production deployment authorization and demonstrated resource needs |

Owner and supervisor review D1, including the switch from a possible Node backend in the proposal to Python. The owner or designated technical authority must approve operational grants and resources. A supervisor reviews assessed scope, research and any execution expansion. See [open decisions](../requirements/open-decisions.md) and [stack evidence](technology-stack.md). A deferred production decision does not prevent local contract work.
