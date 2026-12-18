# AI-assisted work protocol

This proposed process applies to Codex, Claude Code and Gemini through Antigravity. The Git checkout and reviewed project records carry state between tools. A model's summary is a navigation aid. Only the project owner can authorize additional work. Neither a generated suggestion nor an AI review counts as academic or human sign-off.

## One bounded task at a time

1. Read [context](PROJECT_CONTEXT.md), [progress](PROGRESS.md), applicable instructions and current authorization. Run `git status -sb`, `git log -5 --oneline` and inspect relevant diffs. Record the branch, starting SHA and unrelated changes. Stop on an unexplained overlap, not on independent untracked files.
2. Select one work package and a specific outcome. Check dependencies in the [roadmap](../planning/development-roadmap.md). A policy that blocks dispatch does not prevent a written interface review.
3. Assign a unique task ID in the project log or use an existing authorized issue ID. Record the human owner, active tool and whether work is analysis, implementation, test or review. Use the local issue template below. Creating remote issues needs distinct authorization.
4. List the [requirements](../requirements/SRS.md), [test IDs](../requirements/requirements-traceability-matrix.md), decision gates, actors, client obligations and explicit completion conditions. Document an approved exclusion if only one client is in scope.
5. Specify allowed files, read-only references, forbidden operations and rollback boundary. Exclude credentials, raw participant data, private inputs and generated caches. Use synthetic cases. One writer per path. Handoff before another model edits the same files.
6. Prepare a short plan covering failure states, data changes, permission checks, alternatives and tests. Flag scope changes and irreversible actions before proceeding.
7. Carry out only the authorized change. No silent installs, database creation, migrations, paid calls, publication or design changes. Keep all authorization decisions on the shared service. QV-001A is documentation only.
8. Execute applicable checks. For documents verify source claims, requirement IDs, references, links, diagram rendering and whitespace. For future implementation run the authorized unit, contract, integration and client tests, including stale state, denial and recovery. Report actual results, skipped checks and environment limits.
9. Inspect the complete change with `git diff`, `git diff --check`, and a separate review of new files. Compare against the issue. Recheck model-suggested APIs, evidence and edge cases. Fix findings and repeat affected checks.
10. Prepare the [AI disclosure](ai-usage-log.md) and sanitized test record. Record failed attempts that affect confidence, omitted tests and pending human review explicitly.
11. Stage named paths only. Inspect `git diff --cached --stat`, the staged patch and `git diff --cached --check`. Verify no unrelated files, sensitive material or generated dependencies. Commit a verified logical unit with the task ID. Record `git rev-parse --short HEAD`. Do not push or rewrite history without authorization.
12. Update progress, disclosure and handover with actual work SHAs. Commit those records as a separate documentation change if needed. Identify that final record by its unique subject and `git log -1 -- docs/project/PROGRESS.md` to avoid a self-referencing hash. Recheck status and report any remaining changes.

## Switching tools or reaching a usage limit

The outgoing tool records the last verified SHA, dirty files by owner, exact interrupted step, checks and remaining scope. Leave incomplete work identified as such. Do not commit broken work just to transfer control. Transfer only the sanitized handover and repository references to the incoming tool. Do not copy a private chat, account configuration or authentication state into another service.

The incoming tool reads the current repository independently and compares HEAD, status and diffs against the record. If another contributor changed a relevant file, reassess the plan before editing. Reproduce the last critical check and continue from the earliest unverified step. A new tool inherits the same restrictions, work ID and unresolved decisions. No model may sign for a participant, independent reviewer, supervisor or release authority.

## Reusable local templates

### GitHub issue draft

```text
[Task ID] Action and observable outcome
Owner / priority / work package / predecessor
Problem and evidence reference
In scope / explicitly excluded
Parent, child, decision and test IDs
Given ...
When ...
Then ...
Alternative, denial, recovery and cross-client checks
Allowed files and prohibited effects
Definition of done / review authority / proof required
```

### Feature implementation prompt

```text
Work as [tool/model] on [task ID] at [branch + SHA].
Read PROJECT_CONTEXT, PROGRESS, applicable instructions and [issue].
Authorized outcome [one change]. Allowed paths [...]. Read-only sources [...].
Preserve [unrelated edits]. No [forbidden operations].
Implement only [authorized requirements] for [actors/platforms].
Respect [policy gates]. Check [tests and acceptance criteria].
First state plan and risks. Record actual commands and outcomes.
Review diff and log AI involvement. Commit only verified in-scope files.
Stop at [boundary]. Report blockers, untested paths and handover state.
```

### Code or document review

```text
Task and base..head / reviewer type (human or AI) / date
Scope match and excluded changes
Finding ID / severity / path and line / requirement / reproduction
Expected versus observed / consequence / recommended correction
Authorization, privacy, provenance, concurrency and recovery checks
Client parity, accessibility, test gaps and unverified assumptions
Disposition and retest evidence / actual human decision if supplied
```

### Test evidence

```text
Task / SHA or working revision / date and timezone / verifier
Requirement and test ID / path variant / actor / platform / environment
Synthetic fixture version and preconditions
Command or manual steps / expected result / observed result
Pass, fail, blocked or not run / reason / sanitized artifact reference
Cleanup state / limitation / retest reference
```

### AI usage disclosure

```text
Local date and timezone / task ID / tool and model if known
Sanitized prompt reference and authorized boundaries
Outputs used, changed or rejected / affected paths
Verification performed and record / remaining risks
Human reviewer, decision and date or pending
Work SHA(s) / subsequent corrective SHA(s)
```

### Cross-model handover

```text
Task / outgoing and incoming tool / branch / verified SHA / current HEAD
Authorized objective / allowed paths / immutable constraints
Completed requirements and test evidence / known failures
Uncommitted files by owner / incomplete changes / commands still running
Open decisions, evidence gaps and approval status
Next exact action and first recheck / stop condition
```

Use role labels in public records. Keep actual approval identities only in the authorized decision record. Redact sensitive information before any tool receives it.
