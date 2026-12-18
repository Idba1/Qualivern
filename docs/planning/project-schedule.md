# Relative schedule and defense preparation

## Planning basis

Section 7 of the submitted TestPilot proposal allowed 16 weeks **from an approved start** for a narrower web prototype, with reviews in weeks 2, 4, 8, 10, 14 and 16. No start date, committee deadline, current workload or retrospective completion date is established by that chart. March 2026 records idea selection only.

The following Gantt chart tests the expanded academic priorities against that same window. It is a planning scenario for [WP01–WP11](work-breakdown.md), subject to review. Each column spans two relative weeks. **●** denotes allocated effort, **○** denotes preparation or checking within the active package, and **–** denotes no planned effort. The timing of actual defenses is unknown. Prepare the mid-defense material as soon as its inputs are available.

| Package | 01–02 | 03–04 | 05–06 | 07–08 | 09–10 | 11–12 | 13–14 | 15–16 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| WP01 Scope and rubric | ● | – | – | – | – | – | – | – |
| WP02 Elicitation | ● | ○ | – | – | – | – | – | – |
| WP03 Mid-defense package | ● | ○ | – | – | – | – | – | – |
| WP04 Architecture, repository and setup | ○ | ● | – | – | – | – | – | – |
| WP05 M01–M02, web and Android | – | ○ | ● | – | – | – | – | – |
| WP06 M03–M04, web and Android | – | – | ○ | ● | – | – | – | – |
| WP07 M05–M06, web and Android | – | – | – | ○ | ● | – | – | – |
| WP08 Testing and integration | – | ○ | ○ | ○ | ○ | ● | ○ | ○ |
| WP09 Pilot and freeze | ○ | – | – | – | ○ | ● | – | – |
| WP10 Comparative evaluation | – | – | – | – | – | – | ● | – |
| WP11 Report, corrections and rehearsal | – | – | – | – | – | – | ○ | ● |

An open circle never permits an early experiment or unauthorized provisioning. Architecture comparison and drafting of the study protocol may begin while approval is pending. Scheduling user contact, independent review and model calls depends on actual permission and availability. Move affected dates if these inputs arrive late.

## Capacity and critical dependencies

Assume a single developer with **20 protected hours per week** solely to make the workload testable. The owner has yet to confirm availability. Sixteen weeks would provide 320 hours. Allocate at most 36 hours per two-week block through week 14, then 28 hours in the last block. This assigns 280 hours and reserves 40 for correction, unexpected setup and lost availability. Within the first block allocate 16 hours to scope, 12 to elicitation preparation and initial evidence handling and 8 to mid-defense preparation. In weeks 11–12 allocate 20 hours to testing and 16 to the pilot. Other blocks have one primary package each. Concurrent checks use the same allocation. Measure actual effort separately.

Independent reviewers and research participants are outside this single-developer allowance. Estimate their time from pilot items × median time per item × required independent readings, plus adjudication and coordination. Obtain commitments separately. At only 15 developer hours per week, available time falls to 240 hours, a shortfall of 40 hours even before reserve. Reforecast after WP04 and the first shared-client delivery. Divide remaining estimated hours by confirmed weekly capacity and add non-overlapping wait time for reviews or equipment. Seek a revised date or agreed academic scope when that exceeds the remaining window.

The critical path is agreement on core behavior → shared contracts and working client builds → project and revision integrity → generation and validation → independent review and change impact → verified build and approved study → final report. Reviewer scheduling and Android readiness can delay this path. **WP12–WP17 have no hours in this scenario.** If extra capacity is confirmed, prioritize WP12. Schedule the remaining packages by the [roadmap](development-roadmap.md) with their own effort estimates. Keep unsupported QRS, live integrations, lab dispatch and publication disabled regardless of calendar pressure.

## Milestone decisions

| Proposed review | Evidence sought | Action when evidence is missing |
|---|---|---|
| Week 2 | Scope, schema outline and rubric for review, user evidence status, workshop mapping and feasible staffing | Mark unapproved items. Continue comparison work and seek an academic scope decision. |
| Week 4 | Shared architecture, database design, web and Android build path, versioning example and resource checks | Revise capacity assumptions. Escalate a missing device or toolchain immediately. |
| Week 6, additional internal check | Same authorized project and revision visible on both clients, unauthorized access denied | Resolve isolation or concurrency defects before accepting later workflow evidence. |
| Week 8 | Generation prototype tested against valid and malformed inputs with rule evidence | Identify fixture-only behavior clearly. Replan live evaluation if access is unavailable. |
| Week 10 | Retrieval, review, edit, project persistence and V1/V2 impact demonstration | Stop claims about selective review until stale and unchanged outcomes can be distinguished. |
| Week 12, additional internal check | Test records and pilot results sufficient to freeze protocol and assess reviewer capacity | Preserve the holdout. Seek a revised study plan instead of silently reducing the sample. |
| Week 14 | Software verification records and permitted comparative findings | Identify missing outcomes, power and access limitations. Seek academic direction if evidence is insufficient. |
| Week 16 | Corrected report, source references, redacted evidence and rehearsed demonstration | List unresolved defects, unfinished modules and unverified claims. Never infer acceptance from elapsed time. |

## Mid-defense preparation

1. Check the current committee template against the [workshop mapping](../academic/workshop-compliance.md) and confirm the required submission format and actual date when available.
2. Prepare the [content outline](../academic/mid-defense-content.md), distinguishing the proposal, later owner decisions and pending approvals. Show dated competitor evidence, intended users, elicitation status, architecture options, feasibility assumptions and the critical path.
3. Trace one changed refund requirement through the SRS, use case, activity diagram and planned acceptance checks. Use an explicitly illustrative walkthrough until an authorized working increment exists.
4. Check citations, legibility and disclosure of AI assistance. Rehearse questions on omitted evidence, false blocks and the cost of supporting two clients. Preserve an offline copy of permitted material.

## Final-defense preparation

1. Freeze the reviewed build and record commit, environment, test IDs, failed checks, workarounds and delivered versus proposed scope. Check revision conflicts and denied access on both clients.
2. Reconcile study outputs with the approved protocol. Separate raw generation, automated verification and human correction. Include limitations, negative cases, effort and costs. Identify any unexecuted endpoint.
3. Prepare a reproducible demonstration with synthetic inputs and a labelled recording for network failure. Do not rely on a cloud quota or a live device farm during the defense.
4. Audit references, redaction, AI disclosures, source archive and evidence permissions. Rehearse the change scenario and explain which restrictions remain. Submit only through the authorized academic route after review.
