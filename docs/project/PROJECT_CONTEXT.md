# Qualivern • shared handover

Daffodil International University final-year Software Engineering project, SQA and Testing. March 2026 idea selection per owner. Historical name TestPilot. QV-001 through QV-002 covered documentation and read-only investigation. QV-003 authorized only local repository scaffolding, environment configuration and database setup. The SRS remains a candidate. Codex, Claude Code and Gemini should start with [progress](PROGRESS.md), inspect Git status and preserve unrelated changes.

## Current state • 22 December 2026

M01, M02, rule-based M03 generation, deterministic M04 validation and M05 independent case review are implemented locally on the API, web and native Android. Administrators assign independent reviewers. Authors can submit fixed snapshots. A reviewer can assess a hold, request changes, reject or explicitly approve a clear current revision. Contributors cannot decide their own cases. Case edits, archiving, baseline replacement and verifier changes remove current eligibility while retaining history.

M06 is implemented, including FR-M06.02 run links. It covers the read-only trace matrix (FR-M06.01), impact comparison at baseline replacement, reviewer reconciliation, author rebase (FR-M06.03–05) and denied export (FR-M06.06). M07 manual testing is implemented under the owner's D2 tester decision: administrators assign testers, authors and reviewers cannot test, and evidence upload stays disabled (D4). M09 Defect Management is next. `python scripts/m01.py test` runs the API suite twice, as the migrator and then with `--runtime-role` on the service's own role, so missing grants fail in the suite. Mark a test `migrator_only` only for test-side setup the service never performs. D2 still leaves analyst grants open. D3 precludes automatic clearance and evidence carry-forward. Keep model calls, QRS, export and execution disabled until their decisions exist. See [progress](PROGRESS.md) and the [implementation queue](implementation-queue.md).

## QV-003 • local setup verified

Use the [local development guide](../setup/local-development.md) before running commands. The checkout contains blank web and Android clients, a route-free FastAPI shell, one empty Alembic history and setup scripts. The two local databases run on a private loopback cluster. The machine defaults and existing database services serve other work. Keep local tools, credentials and data out of Git. No product features, shared-service changes, design edits, billing, publication or remote writes are authorized by the setup request.

## Source reconciliation

- [Repository](https://github.com/Idba1/Qualivern) main at e30a13e initially tracked test.py. The local README was untracked. No existing tracked SRS or research corpus. The external folder guide describes intended folders, not verified contents.
- E:/TestPilot/ project brief, questions, feature scope and workflow prioritize novice users, structured generation, review and saving. Questions are not meeting decisions. The earlier proposal PDF emphasizes bug reproduction. The submitted proposal PDF under submited-documents and REQUIREMENT_COVERAGE place scripts, reporting and bug improvement later and exclude automated execution, comprehensive security/performance work and enterprise collaboration initially. Legacy binary DOC copies were identified but not independently reconciled. The classroom template is now mapped to workshop guidance. Its current committee revision is unconfirmed.
- E:/TestPilot/design-progress/QUAL-DES-004.md settles naming. TP-DES-002.md establishes full client parity and lists 43 Android links plus a separate directory. TP-DES-003.md specifies appearance. Owner QV-001 controls current names and scope. No detailed approved SRS was located despite references to one.
- E:/ai claude/TestPilot-development-freeze.zip contains 33 screen HTML entries and a historical handoff. TestPilot-audit/Report.md also counts 33. DESIGN_ISSUES.md updates older coverage concerns. Counts describe designs, not implemented functionality. Desktop audit findings were not independently rerun.
- Read-only [Figma](https://www.figma.com/design/L9vgeJKueBgxprlrwVyAwA) metadata sampled 17:4 Android sign-in, 15:617 browser contract and 19:46 web appearance. This supersedes historical uncertainty about file existence only. Full live parity unverified.
- QV-001A independently recovered the [department workshop description](https://www.youtube.com/watch?v=cxjjg2AEruw) identifying Tahmid Bin Haque, 11 December 2026 and mandatory use of the standard committee template. The public caption response contained no text. The [workshop mapping](../academic/workshop-compliance.md) distinguishes description, owner-provided timestamps and the 19-page classroom copy. Accessible Drive and email searches provided no newer verified master or supervisor decision. This is a batch workshop, not a personal meeting.

## Decision hierarchy

Preserve historical submissions. Record academic decisions separately from owner scope, design examples and engineering proposals. Use [SRS](../requirements/SRS.md), [decisions](../requirements/open-decisions.md) and [gap](../research/research-gap.md) together. The contribution remains a proposed bounded comparison of assertion-level verification after a clause changes. The verdict is Partially Supported. The measured cost and accuracy of selective review remain unknown.

## Boundaries for the next contributor

Preserve the owner’s 17-module product on responsive web and native Android. [Academic priorities](../academic/scope-reconciliation.md) recommend a shared M01–M06 workflow on both clients, then supporting manual testing and confirmed defects if feasible. D1 is open. The current project decision on naming does not by itself amend the university record.

[Role proposals](../requirements/permission-matrix.md) keep creators, administrators, authors, reviewers and workers distinct. An individual workspace does not justify self-approval. M10 scoring and release overrides remain unavailable. M06 and M16 cannot distribute reports without a policy. Only authorized workers may execute heavy workloads. The native client is separate from M17 lab targets.

The submitted proposal and project brief identify learners and junior developers. Professional users are hypotheses. [First-round evidence](../requirements/elicitation-plan.md) has not been collected from people. See [workflow](ai-development-workflow.md) and [usage log](ai-usage-log.md) before transferring work among models.

## QV-002 • selected engineering baseline

The [architecture overview](../architecture/architecture-overview.md) contains the proposed repository layout and five diagrams. [Research](../architecture/research-architecture.md) and [module boundaries](../architecture/module-boundaries.md) contain the verification and worker diagrams. See [decision records](../architecture/architecture-decisions.md) and [version checks](../architecture/technology-stack.md) before making substitutions. Local adoption does not imply academic sign-off.

Use a React/TypeScript Vite SPA and native [Kotlin/Compose client](../architecture/android-architecture.md) sharing [design tokens](../architecture/design-tokens.md) and a single FastAPI service at /api/v1. Treat a project as a workspace. Authorize each resource in the service. Separate authenticated web cookies with CSRF from memory-only native bearer credentials. Both sessions are revocable. Use SQLAlchemy, Alembic and psycopg with PostgreSQL 18. No direct client or execution worker SQL access. M01 needs no broker, lab, live model or paid service. Later workers claim scoped jobs through a private interface. See [security](../architecture/security-architecture.md) and [testing](../architecture/testing-strategy.md).

The [original audit](../setup/environment-audit.md) identified the non-default Android SDK and JDK 17. Both worked for the QV-003 debug build. Default database tools outside the project shell can still select PostgreSQL 17. Use the checkout's scripts for PostgreSQL 18.7. Device behavior, reviewer independence, evaluation and project capacity remain unverified.
