# Scope reconciliation and proposed defense boundary

The earliest one-page TestPilot idea combined case generation, defect improvement, scripts, exports and analytics. The submitted proposal narrowed delivery to structured functional test design for students and junior developers. QV-001 and the later handoffs retain 17 product modules in responsive web and native Android. They do not establish a revision to the submitted academic baseline.

## Evidence key and decision rule

- S refers to the submitted TestPilot PDF dated 30 September 2026 in `E:/TestPilot/submited-documents/` (SHA-256 `9bd8d7b0038f8621aa2b8873769954b2249d79ab4aea2359229f5127a140fb3a`). §§3–5 describe the initial work, §6 deliverables and §7 the illustrative plan. The earlier `1. first proposal.pdf` is historical context.
- D refers to `E:/TestPilot/design-progress/` including REQUIREMENT_COVERAGE, TP-DES-002, TP-DES-003 and QUAL-DES-004. Desktop counts use the screen register in `E:/ai claude/TestPilot-audit/Report.md`. Android counts use TP-DES-002 module links, excluding its directory, dialogs and state variants.
- Q denotes owner instructions QV-001 and QV-001A. Q and D confirm product scope, naming and parity. The [SRS](../requirements/SRS.md) defines proposed detailed behavior. Each row traces to FR-Mnn by module. No individual row has verified supervisor sign-off. **D1** covers the academic scope delta. Other decision IDs identify additional feature dependencies in the [decision log](../requirements/open-decisions.md).
- Mid-defense outputs below are proposed explanatory artifacts. Final priority **Core** targets a working flow, **Support** is the next increment if capacity permits and **Conditional** requires the indicated controls and a schedule decision. A retained specification or design must be labelled as such whenever a function has not been implemented.

| Module • desktop / Android | S baseline | Product scope under Q and D, including later changes | Mid-defense evidence proposed | Final-defense target and gate |
|---|---|---|---|---|
| M01 • 6 / 5 | Project creation, retrieval and access as needed | Authentication, workspace, settings and personal themes | Project boundary and role diagram | Core project isolation and persistence, D2 D9 |
| M02 • 4 / 4 | Short requirements, features and stories, analysis and clarification | Add immutable clauses and independent baseline review | Ambiguous and clarified story | Core revision record, D2 D3 |
| M03 • 4 / 4 | Applicable categories, test data and editable structured cases | Hybrid rule and model generation with provenance | Example case and schema | Core draft, edit and retrieval, D3 |
| M04 • 2 / 2 | Structural checks and controlled errors | Add assertion-level support and contradiction checks | Explicit limit and missing clause | Core structure, bounded research checks subject to D3 |
| M05 • 1 / 2 | User edits, accepts or rejects | Separate reviewer identity, decision evidence and reapproval | Failed self-approval path | Core review, independent gate D2 |
| M06 • 1 / 2 | Source requirement ID | Clause links, coverage and selective change impact | Two-version trace | Core trace and proposed revalidation D3, export D7 |
| M07 • 2 / 3 | Test design only | Manual suite assignment, steps and evidence | Runner design | Support manual history D4 |
| M08 • 1 / 2 | Basic scripts future, execution excluded | Authorized browser jobs and evidence | Worker boundary | Conditional fixture run D4 D6 |
| M09 • 1 / 2 | Report improvement and priority suggestions future | Draft from evidence, triage and confirmation | Failure-to-draft path | Support confirmed internal defect D4, AI wording D3 |
| M10 • 1 / 2 | No release mechanism | Gate evidence and historical decisions | Explain disabled QRS | Conditional read-only status D5, no override |
| M11 • 2 / 2 | No live calls in test scope | Authorized requests, masked responses and assertions | Request contract | Conditional fixture endpoint D4 D6 |
| M12 • 1 / 2 | No regression execution | Reviewed change-based scope and comparison | Impact example | Conditional approved selection D3 D4 |
| M13 • 1 / 2 | No repair workflow | Locator-only proposal and separate verification | Locked assertion example | Conditional verified repair D2 D4 |
| M14 • 1 / 2 | Comprehensive security and performance work excluded | Bounded performance, accessibility and defensive checks | Limit controls | Conditional owned fixture D4 D6 |
| M15 • 1 / 2 | Source control envisaged | Authorized pipeline links and duplicate prevention | Event trace | Conditional integration D4 D6 |
| M16 • 2 / 2 | Academic evaluation report required, product export future | Preview and history with provenance | Stale preview | Conditional preview, external distribution D7 |
| M17 • 2 / 3 | Web prototype only | Remote Android application testing on authorized targets | Client versus lab diagram | Conditional isolated lab D4 D8 |

## Boundaries and reconciliation

The 33 desktop and 43 Android views are design counts. One screen can represent several actions. Web reflows through phone, tablet, laptop and desktop sizes. Native Android has the same permitted work, including approval where authorized. Both depend on the same project, access rules, API and server workers. The proposed final core covers both clients from the first vertical workflow. Any change to academic priorities requires a recorded decision. No module is removed.

S §5.4 allows suggested priority only if approved. Preserve the editable optional field, keep suggestions inactive until authorized and require applicable test data. Historical draft deletion means archive where evidence depends on it. S §5.7 proposed approximately 15–20 synthetic inputs and three runs as exploratory planning assumptions. Keep its direct comparison and measures. The [research design](../research/evaluation-plan.md) adds grounded prompting, reviewer separation and changed clauses. Determine confirmatory size separately. An executable mutant study needs its own scope clearance because S expressly disclaims execution-based findings. No case-generation result alone establishes fault detection.

Outside the proposed baseline are arbitrary third-party execution, autonomous requirement approval, automatic assertion changes, enterprise-scale collaboration, model training, guaranteed correctness, unapproved external publication and distribution of test builds. Standalone admin analytics from the earliest idea and production demonstration toggles are excluded. Basic script authoring, missing-scenario advice and workflow enhancements in S §5.3 remain future candidates within their relevant modules, without separate module commitments. Keep deployment choices and academic acceptance distinct.
