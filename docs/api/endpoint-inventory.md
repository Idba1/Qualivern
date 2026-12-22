# Shared endpoint inventory • candidate

Base /api/v1. **P** below expands to /projects/{projectId}. Brace names are UUIDs unless a configured provider identifier is specified. This inventory includes proposed paths. Use [OpenAPI](openapi.json) for the current local operations through M17 and [progress](../project/PROGRESS.md) for implementation status. The [conventions](api-conventions.md) and [permissions](../requirements/permission-matrix.md) apply to every row. A production route requires the corresponding policy.

## Foundation

| Child | Operation | Authorized result |
|---|---|---|
| FR-M01.01 | GET /auth/csrf, POST /auth/web-sessions, POST /auth/native-sessions, GET /auth/session | Browser challenge and channel-specific sign-in. Account reads own session. |
| FR-M01.02 | GET /projects | List visible memberships only. |
| FR-M01.03 | GET P, GET P/dashboard, GET P/settings | Member reads scoped dashboard and permitted settings. |
| FR-M01.04 | POST /projects | Explicit creator grant plus configured bootstrap. |
| FR-M01.05 | GET P/memberships, GET P/memberships/{membershipId}, PUT P/memberships/{membershipId} | Administrator updates an existing membership within policy. No public invitation grant. |
| FR-M01.06 | PUT P/settings | Administrator replaces writable descriptive fields only. |
| FR-M01.07 | DELETE /auth/session | Revoke own active channel session. |
| QR-03, QR-09 | GET /me/appearance, PUT /me/appearance | Personal profile, no project grant required. |

## Review and execution

The range in each row refers to the SRS children in sequence. A single command may produce multiple validation findings. Individual predicate decisions are server results, never client-supplied clearance. A disabled action appears as a negative contract, not an enabled endpoint.

| Scope | Proposed operations | Authority and invariant |
|---|---|---|
| FR-M02.01–07 | GET and POST P/requirements, GET and POST P/requirements/{requirementId}/versions, POST P/requirement-versions/{versionId}/analyses, POST P/analyses/{analysisId}/clarifications, POST P/requirement-versions/{versionId}/submissions, POST P/rule-mappings/{mappingId}/decisions, POST P/requirement-versions/{versionId}/decisions | Author writes or submits. Reviewer decides mapping and baseline separately. Approved replacement initiates impact handling in the same command. |
| FR-M03.01–07 | GET P/baselines/{baselineId}/sources, POST P/generations, GET P/generations/{generationId}, GET P/cases, GET and POST P/cases/{caseId}/versions, POST P/cases/{caseId}/archives | Author chooses approved target, source and categories. Generation combines provenance-tagged suggestions and applicable rule examples. Archive retains versions. |
| FR-M04.01–05 | POST and GET P/cases/{caseId}/validations, GET P/validations/{validationId} | Authors request a check using the current caseVersionId. Members can list attempts and read findings in the validation detail. No automatic clearance. |
| FR-M04.06 | POST P/validations/{validationId}/submissions | An author submits the current caseVersionId with the latest validation. The snapshot binds the revision, content, validation inputs, findings and baseline. Blocked cases need correction. Held cases allow assessment only. |
| FR-M05.01–02 | GET P/reviews, GET P/reviews/{reviewId} | The independent reviewer queue excludes contributors. Search and the optional clear or held outcome filter apply to both items and total. Project members can inspect a review, including the previous and submitted revisions, source spans, validation and assessments. |
| FR-M05.03–05 | POST P/reviews/{reviewId}/assessments, POST P/reviews/{reviewId}/decisions | Independent reviewers send the current If-Match and an idempotency key. An assessment records interpretation, evidence and reason separately. One final disposition requires a reason. Approval also requires a matching confirmedReason and a complete, current, clear snapshot. |
| FR-M05.06 | GET P/cases/{caseId}, GET P/cases?approvedOnly=true | Case detail includes review history, newest first. The approved list includes only eligible current revisions. Changes to the case, baseline or verifier preserve historical decisions. |
| FR-M06.01–06 | GET P/trace, GET P/assertions/{assertionId}/evidence, GET P/baselines/{baselineId}/impact, GET P/impact/{impactId}, POST P/impact/{impactId}/reconciliations | Analyst inspects. Service derives impacts from M02 and compares old and new support. Only independent reviewer reconciles. Trace export absent and direct attempts denied. |
| FR-M07.01–05 | GET P/suites, POST P/manual-runs, GET P/runs/{runId}, POST P/runs/{runId}/step-results, POST P/runs/{runId}/artifacts, POST P/runs/{runId}/completions | Tester assigns. Assigned tester records outcome and evidence against approved snapshot. |
| FR-M08.01–03 | GET P/web-profiles, POST P/web-runs, GET P/runs/{runId}/results | Operator selects approved browser target. Worker only. Refer failures by authorized result ID. |
| FR-M09.01–04 | GET and POST P/defects, GET and PUT P/defects/{defectId}, POST P/defects/{defectId}/suggestions, POST P/defects/{defectId}/confirmations | Tester drafts, reviews optional wording and confirms a valid linked failure. |
| FR-M10.01–03 | GET P/readiness?baselineId=…, POST P/release-decisions | Project members can inspect source facts. The command always refuses a decision under D5. No score or override. |
| FR-M11.01–03 | GET and POST P/api-profiles, GET P/api-profiles/{profileId}, POST P/api-runs, GET P/runs/{runId}/results | Operator prepares scoped request and queues it. Return only permitted masked observations. |
| FR-M12.01–04 | GET and POST P/regression-scopes, GET and PUT P/regression-scopes/{scopeId}, POST P/regression-scopes/{scopeId}/confirmations, POST P/regression-runs, GET P/runs/{runId}/comparison | Reviewer records exact list and comparison. Operator dispatches only current reviewed selection. |
| FR-M13.01–03 | GET P/repairs/{repairId}, POST P/repairs/{repairId}/decisions, POST P/repairs/{repairId}/verifications, GET P/runs/{runId}/results | Independent locator review followed by separate operator request. No editable assertion payload. |
| FR-M14.01–03 | GET P/check-profiles, POST P/check-runs, GET P/runs/{runId}/measurements | Operator selects approved limits and inspects outcomes. |
| FR-M15.01–03 | GET and POST P/integrations, PUT P/integrations/{integrationId}, POST /integration-events/{integrationId}, GET P/integrations/{integrationId}/builds, GET P/builds/{buildId}/attempts | Integrator configures and inspects. External ingress is restricted to a verified provider, resolves project from the stored binding, and deduplicates delivery IDs. No user-session substitution. |
| FR-M16.01–03 | POST P/report-previews, GET P/report-previews, GET P/report-previews/{reportId} | Project members can view four templates and history. Opening verifies the snapshot digest and recomputes canSaveLocal. See the D7 exception below. Publication stays disabled. |
| FR-M17.01–05 | GET P/android-builds, GET P/lab-devices, POST P/device-leases, POST P/android-runs, GET P/runs/{runId}/artifacts, GET P/android-runs, POST P/device-leases/{leaseId}/closures | Operator reserves explicit authorized target. Only verified cleanup releases it. D8 prevents any unauthorized command. |

## Reused resources

| Operations | Applicable workflow |
|---|---|
| GET P/jobs/{jobId}, POST P/jobs/{jobId}/cancellations, POST P/jobs/{jobId}/retries | M08 and M11–M15 and M17. Only for permitted operations on the originating channel. Integrator retry limited to configured pipeline, no general job control. |
| GET P/runs/{runId}/step-results, GET P/artifacts/{artifactId}, PUT P/artifacts/{artifactId}/content, GET P/artifacts/{artifactId}/content | M07–M09, M11–M14 and M17 as relevant. Authorized tester uploads after reservation. Worker uses private interface. Redaction and digest gate every read. |
| GET P/baselines, GET P/baselines/{baselineId}, GET P/case-versions/{caseVersionId} | Read authorized snapshots for trace, review and execution. No bulk grant through reference. |

Clients cannot call the worker claim interface, alter raw validation classifications, reset devices or impersonate a provider. Paths for unsupported policies are deliberately withheld. Denial tests verify both client and service behavior.


## Implemented local contract 1.17.0

The later local authorization supersedes the proposed per-channel URLs above. P denotes /api/v1/projects/{projectId}. All client calls use the existing HTTPS membership and session boundary.

| Path | Behavior |
|---|---|
| GET P/execution | Read compatible approved cases, versioned local profiles and authoritative history. An operator sees applicable reservation and regression controls. Reviewer decisions need a verified locator failure. |
| POST P/execution | Save a private API profile draft, queue, cancel, retry, reserve or release, review a locator, verify a repair, refer a failure for separate reproduction or dispatch a frozen scope. Use a unique operation key and the resource tag for transitions. No URL or credentials. |
| GET P/execution/pictures/{pictureId} | Role-restricted, audited PNG evidence. No public file URL. |
| POST P/runs/{runId}/artifacts | Attach a status-only receipt to the current recorded result. Assignee and current run tag required. |
| POST P/report-previews/{reportId}/exports | Local counts and metadata for an administrator's own current snapshot under 24 hours old. No raw rows. Publication and trace file export remain forbidden. |

FR-M11.01 uses the save_draft action with a fixed API profile only. The operator’s current draft tag is required on replacement. Loading a draft never queues a job. The operator must choose a current approved case and queue separately.

The private dispatcher uses PostgreSQL locks inside the service and an isolated child pipe. See the [local guide](../setup/local-development.md) for operational limits.
