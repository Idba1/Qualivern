# Qualivern • architecture baseline for consultation

The web app and the Android app are two ways to work on the same project. One server decides who can change it, which requirement version applies and what evidence supports a test. Approved workers do heavy testing away from the clients. A student can first demonstrate the requirement-to-review path without running an execution lab.

[Technology choices](technology-stack.md) • [Decisions](architecture-decisions.md) • [Module map](module-boundaries.md) • [Research flow](research-architecture.md) • [Security](security-architecture.md) • [Verification](testing-strategy.md)

## 1. System context

```mermaid
flowchart LR
    U["Student or junior developer"] -->|Author and revise| Q["Qualivern"]
    R["Independent reviewer"] -->|Evidence and decisions| Q
    T["Tester, analyst or operator"] -->|Permitted project actions| Q
    I["Project admin, integrator or release reviewer"] -->|Restricted actions| Q
    Q -->|Approved minimal text| L["Optional model provider"]
    C["Approved CI provider"] -->|Verified event| Q
    Q -->|Scoped jobs only| F["Owned fixtures and remote Android lab"]
```

Project and workspace denote one isolation boundary. Project creation and account preferences precede membership. A deployment may support many projects, but every protected operation selects and authorizes one. The [SRS](../requirements/SRS.md) and [role matrix](../requirements/permission-matrix.md) control behavior. No diagram grants access or makes provisional policy effective.

## 2. Containers

```mermaid
flowchart TB
    W["React responsive browser"] -->|HTTPS cookie and CSRF| A
    K["Native Kotlin client"] -->|HTTPS opaque bearer| A
    subgraph trusted["Application service boundary"]
      A["FastAPI modular monolith"] -->|SQLAlchemy and psycopg| D[("PostgreSQL 18")]
      A -->|Private object adapter| B[("Redacted evidence bytes")]
      A --> P["Provider adapter or local fixtures"]
    end
    P -->|Permitted minimized request| Ext["External model provider"]
    subgraph isolated["Isolated execution boundary"]
      X["Restricted worker process"] -->|Allowlisted checks| Y["Owned test targets"]
    end
    X -->|Authenticated claim and result API| A
```

Here the adapter belongs to the service. A live provider is an external trust boundary even when its client is hosted in the service. DB and storage credentials never reach the clients or worker. The model receives no authority to execute. Workers have separate service credentials. M17 targets belong to the lab, independently of the Android app.

## 3. Components of the service

```mermaid
flowchart TB
    HTTP["Versioned routes and DTO validation"] --> POL["Session, project and capability checks"]
    POL --> CMD["Application use cases"]
    CMD --> M1["M01 account and project"]
    CMD --> M2["M02 to M06 engineering workflow"]
    CMD --> OPS["Execution, defects and review modules"]
    CMD --> VIEWS["Readiness, trace and report queries"]
    M2 --> V["Pure rule evaluator"]
    M2 --> GEN["Generation port"]
    GEN --> L["Fixture or approved external adapter"]
    OPS --> JOB["Dispatch and evidence ports"]
    M1 --> TX["Unit of work"]
    M2 --> TX
    OPS --> TX
    JOB --> TX
    TX --> LOG["Audit and idempotency records"]
    TX --> REPO["Module repositories"]
    VIEWS --> REPO
    LOG --> DB[("Single database")]
    REPO --> DB
```

Keep routes thin. Parse typed boundary data, verify identity and authorize resource scope, then invoke one use case. Domain code knows no HTTP, UI or ORM details. Repositories map relational rows to domain objects. The use case owns commit or rollback, including the audit and retry record. Authenticated queries select only authorized columns and rows. Cross-module access uses service functions and explicit read models. Do not expose ORM objects as public contracts.

For a provider call, commit the request intent first, release the database transaction, call within configured limits, then reauthorize and persist the outcome against the original version. Mark ambiguous delivery indeterminate. No external network call while holding project locks. The [database design](../database/database-design.md) and [API conventions](../api/api-conventions.md) describe persistence and recovery.

## 4. Deployment

```mermaid
flowchart TB
    subgraph dev["Local development with synthetic data"]
      Browser["Development browser"] -->|Same origin proxy| DevAPI["Local service"]
      Phone["Authorized test phone"] -->|Debug TLS tunnel| DevAPI
      DevAPI --> LocalDB[("Dedicated development database")]
      DevAPI --> Fake["Offline fixtures and private test storage"]
      Checks["Isolated verification process"] --> TestDB[("Separate disposable test database")]
    end
    subgraph future["Future approved deployment"]
      Clients["Web and Android"] --> Edge["HTTPS edge and compiled web assets"]
      Edge --> API["Service process"]
      API --> PG[("Private PostgreSQL")]
      API --> Obj[("Private artifact storage")]
      Worker["Separate restricted runner"] -->|Internal authenticated interface| API
    end
```

For web development use an HTTPS development origin with a same-origin /api proxy. For Android prefer an approved USB reverse tunnel to a loopback HTTPS endpoint with matching certificate identity. Do not open database ports. Keep trusted debug certificates restricted to debug builds. A physical-device path is conditional on consent and actual hardware. Production serves the compiled web assets and API through the same site, with SPA fallback only for browser navigation outside API paths. No development proxy or test identities in production.

Keep database, secrets, evidence roots, provider configuration and job permissions separate per environment. Load typed non-secret settings and server secret references at startup. Reject a production/test target mismatch. Fail closed for absent security controls. Leave provider, dispatch, publication and release decisions disabled when corresponding policy is absent. Correlate operational logs by request ID and job attempt. Return safe error codes and recovery actions. Use in-app status, task list refresh and bounded foreground polling. Email, push and a separate notification broker have no current requirement.

## 5. Shared web and Android data flow

```mermaid
sequenceDiagram
    participant W as Web author
    participant A as API
    participant D as PostgreSQL
    participant K as Native reviewer
    W->>A: Submit versioned draft with operation key
    A->>D: Authorize, compare revision, save and audit
    D-->>A: Commit exact content reference
    A-->>W: Resource and ETag
    K->>A: Read assigned snapshot
    A-->>K: Authorized fields and current ETag
    K->>A: Confirm decision with If-Match and new key
    A->>D: Lock and check author history, grants and dependencies
    alt Stale or ineligible
        D-->>A: No approval
        A-->>K: Conflict or denial and safe next step
    else Independent and current
        D-->>A: Atomic decision and audit
        A-->>K: Decision reference
        W->>A: Reopen project
        A-->>W: Same reviewed version
    end
```

Roles are independent of device. Repeat the scenario with clients reversed. A change to an unrelated resource must not authorize or invalidate the wrong subject.

## Client engineering

Use a React shell, feature routes, reusable accessible controls and one typed HTTP adapter aligned with the OpenAPI schema. Store route identity in the URL without secrets, local edits in feature state and fetched objects in project-scoped memory. Invalidate stale snapshots on mutation or project change. Distinguish loading, empty, denied, offline, stale and failed states. Preserve unsent changes through recoverable failures within the active session. Only persist confirmed appearance choices by account. Apply [tokens and responsive rules](design-tokens.md) and the [native architecture](android-architecture.md). Preserve 33 desktop and 43 Android design references. Neither client connects to SQL, the model or the execution target.

## Proposed repository layout

[QV-003](../setup/local-development.md) created the web, Android and API shells, the Alembic environment and local setup scripts. The rest of this layout describes planned work.

```text
docs/                          architecture, decisions, requirements and contracts
  api/openapi.json             authoritative public M01 contract
apps/web/                      React shell, feature routes, theme, typed API adapter
apps/android/                  Gradle project, app module, feature packages and tests
services/api/                  FastAPI composition root, shared technical adapters
  modules/                     use cases and domain contracts by M01–M17 ownership
  migrations/                  reviewed Alembic revisions for the single schema
workers/                       later isolated execution adapters and protocol tests
research/                      approved synthetic fixtures, protocols and analysis
tests/                         cross-client contracts, end-to-end and recovery checks
```

Keep feature-local unit tests with their sources. Add cross-component tests when a boundary exists. Exclude local secrets, generated caches, device inventories, run artifacts and participant data. Use one client contract source and one migration history. Create new modules only when there is authorized work for them.
