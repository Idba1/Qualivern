# Module responsibilities and permitted dependencies

One project identifies the workspace, membership and data boundary. Each Mxx owns the state listed below through its application interface. The API orchestrates interactions. Consumers may read scoped projections and pass immutable identifiers, never write another module's tables directly. Both clients expose the same authorized actions. See [requirements](../requirements/SRS.md), [UML workflows](../diagrams/README.md) and [endpoint inventory](../api/endpoint-inventory.md).

| ID and owner | Writes and decisions | Inputs and restrictions |
|---|---|---|
| M01 Workspace and authentication | Provisioned sessions, account preferences, project metadata, memberships and capabilities | Account grant required for creation. Personal appearance independent of membership. Project administrator gains no implicit review right. |
| M02 Requirement intelligence | Text revisions, analysis, questions, clauses, criteria, confirmed rule mappings and baseline activation | Author submits. Independent reviewer decides exact revision. Baseline activation marks dependent eligibility uncertain before returning. |
| M03 Hybrid generator | Generation intent and provenance, scenarios, cases, steps, atomic assertions and cited sources | Reads current M02 evidence. Only permitted minimized input goes to provider. Editing creates a successor. |
| M04 AI validation | Validation attempts and immutable per-assertion findings | Reads M02 and M03 snapshots. Rule checking is distinct from advice. No permission to execute or approve. |
| M05 Human review | Case review assignments, judgments and explicit human outcome | Reads M04 snapshot and M01 effective grants. No unauthorized or self-authored decisions. |
| M06 Traceability | Change comparisons, unresolved links and coverage projection | Reads M02–M05 and permitted downstream evidence. A correction goes through its source owner. Cannot rewrite old citations. |
| M07 Manual testing | Suite membership, run assignment, manual step observations and summary | Only eligible cases. Assigned tester records actuals. Blocked or skipped does not count as pass. |
| M08 Web automation | Browser environment selection, web execution intent and results | Approved checks and target restrictions via execution interface. Operator may refer failure to tester. |
| M09 Bug reporter | Draft, evidence links, edits and tester confirmation | Receives permitted failed-step references. Suggested wording cannot confirm a defect. |
| M10 Release readiness | Read model of gate evidence, freshness and prior authorized decisions | Read-only current scope. No computed QRS, override or release action. |
| M11 API testing | Request configurations, approved check references and masked observations | Approved target, method, secret reference and limits. Observed HTTP status cannot become a requirement automatically. |
| M12 Regression | Impact selection, rationale, exact reviewed scope and baseline comparison | Reviewer selects from M06. Operator queues approved items without changing channel restrictions. |
| M13 Self-healing | Locator candidate, review and separate verification reference | Only M08 locator failures. Freeze assertion hash. Review cannot change expected results or claim verification. |
| M14 Non-functional testing | Approved profile reference, measurements and findings | Only bounded performance, accessibility and defensive posture checks. No policy editing by operators. |
| M15 DevOps and CI/CD | Connector configuration, verified build receipt and retry history | Integrator uses restricted branch grants. Duplicate events deduplicated. No authority to override M10. |
| M16 Reports | Protected preview snapshot and section provenance | Reads permitted M06–M15 projections. Recheck visibility at access. No export or publication under D7. |
| M17 Mobile app testing | Approved build, inventory, exclusive reservation, remote run references and cleanup state | Lab worker checks lease and target independently of initiating device. No direct control by Android app. |

## Prevent dependency cycles

M02 supplies an immutable activation event in the same transaction as the new current revision. A shared eligibility check immediately compares approved support versions with current dependencies. M06 can then calculate detailed impact without a window of false eligibility. M05 and execution use this comparison rather than waiting for a reporting projection. M06 reads downstream evidence through projections, with no recursive call to M10 or M16. Manual assignments and automated channels use common run and evidence contracts. M09 consumes failures without mutating the original run.

Cross-cutting authentication, audit, persistence, provider adapters and worker transport are internal engineering mechanisms. They add no user-facing module. An execution job and a test result are separate. A worker may finish normally and report a failed assertion.

## 7. Execution worker workflow

```mermaid
flowchart TD
    A["Operator requests work on eligible case"] --> B{"Target, scope and policy valid?"}
    B -->|No| C["Deny and record restricted event"]
    B -->|Yes| D["Commit queued job and operation key"]
    D --> E{"Queued cancellation won?"}
    E -->|Yes| F["Cancel with no dispatch"]
    E -->|No| G["Service locks job and rechecks grants, source and lease"]
    G --> H{"Still permitted?"}
    H -->|No| C
    H -->|Yes| I["Issue one scoped attempt to isolated worker"]
    I --> J{"Result acknowledged?"}
    J -->|No| K["Hold unknown outcome and reconcile before retry"]
    J -->|Yes| L["Verify attempt, redaction and evidence digest"]
    L --> M["Store separate job and test outcomes"]
    F --> N["Release lab device only after confirmed cleanup"]
    K --> N
    M --> N
    C --> N
    N --> O{"Device reserved?"}
    O -->|No| P["Close or retain hold"]
    O -->|Yes| Q{"Cleanup verified?"}
    Q -->|No| R["Quarantine target"]
    Q -->|Yes| S["Release reservation"]
```

The service selects a suitable queued row under a short transaction, locks it, checks cancellation and access again and issues a time-bounded attempt capability. A race that loses to cancellation cannot start work. Running cancellation sets a request flag. The worker checks between safe steps and acknowledges termination. A lost acknowledgment cannot be interpreted as cancellation. Lease expiry fences late writes and prevents an automatic repeat. Resolve indeterminate effects before issuing a new attempt. No job retry overwrites old evidence. Any reservation requires cleanup on all exits. Only the lab custodian may permit a reset.

Workers never poll SQL or accept arbitrary scripts, shell commands or untrusted URLs from clients. The service mediates internal claim, heartbeat, result and evidence operations. Prefer one restricted worker per active channel when needed. Disable dispatch without an appropriate isolation boundary. See [security](security-architecture.md).
