# First-round requirement elicitation

**Status.** Document analysis conducted. Recruitment, consent, interviews, observation, survey distribution and analysis of human responses are pending. The following materials are for owner-led use after checking applicable university requirements. No participant has been contacted.

## Questions and evidence strategy

Determine where test authors lose context, how they establish expectations and what happens after a requirement changes. Seek evidence that existing methods work well, including tasks that need no independent reviewer. Do not use participant opinions to set correctness labels for the later experiment.

| Stage | Selection and procedure | Output and decision |
|---|---|---|
| Documents | Compare proposal §§3–5, brief, workflow, handoffs and candidate SRS. Distinguish author concerns from user reports. | [Scope delta](../academic/scope-reconciliation.md). For example §5.4 supplies a source requirement ID and applicable test data for FR-M03. Clause-level linkage is a design hypothesis. |
| Pilot | Check [instruments](questionnaires.md) with a volunteer after consent. Ask what each item means. Revise unclear wording and record instrument version. | Keep pilot notes separate if wording changes. |
| Interviews | Recruit consenting adults from the two primary groups who recently designed, reviewed or tried to create tests from a story. Ask for their latest actual incident. Include people who abandoned the task and those who use no AI. | Pseudonymous incident notes, alternative explanations, existing workarounds. |
| Observation | Offer the same synthetic story to willing participants. Let them work in a familiar safe medium, without product coaching. Observe actions, questions and revisions separately from explanations. | Before/after artifacts, points of confusion and a debrief. No production access. |
| Short survey | Offer the fixed questionnaire independently to eligible respondents. Include both primary groups and separate exploratory strata where available. Avoid multiple submissions by using non-identifying response codes. | Descriptive counts by task and group, including non-use, uncertainty and missingness. |
| Reconciliation | Compare survey patterns, incidents, behavior and written evidence. Invite voluntary clarification through an approved separate contact channel. | Candidate changes, conflicts, unaffected requirements and decision log. |

Use purposive variation in coursework versus employment, experience, tool use and team size. Prioritize both primary groups before recruiting specialists. For secondary informants require direct involvement in testing, reviewing or consuming results. Exclude minors in this proposed round, people unable to consent, and sessions requiring disclosure of protected work. Recent means within the last three months for this instrument. Route people with no recent task to barriers only. Avoid recruitment by anyone who controls grades or employment. Record channels, eligibility, refusals if voluntarily known and missing groups without identifying individuals. After each wave check for new or contradictory themes. Stop at the documented capacity limit or when further interviews in represented groups no longer change candidate needs. Report unrepresented groups. This is exploratory sampling without a population estimate or committee quota.

## Consent and stewardship

Complete the bracketed facts in the [consent script](questionnaires.md) before inviting anyone. Check the required departmental route and obtain any necessary clearance. Use a participant code generated independently of identity. Separate consent evidence and optional contact details from notes. Keep restricted material in approved access-controlled storage outside Git. Record deletion date and custodian before collection. Do not send raw notes to AI services. Pause and remove accidental personal or proprietary disclosures. Use aggregate statements and paraphrased, non-identifying incidents only within consent. Suppress small-group details that could identify a participant.

## Blank records for controlled storage

Duplicate these headings in the approved study store. Leave all data rows empty until collection. Use separate records for repeated incidents and link only by code.

| Session code | Instrument version | Date and modality | Eligible task and group | Consent reference and scope | Withdrawal cutoff | Retention end | Facilitator code |
|---|---|---|---|---|---|---|---|

| Incident ID | Session code | Item or step | Reported event or observed action | Context and current tool | Outcome or workaround | Counterexample or uncertainty | Sanitized artifact reference |
|---|---|---|---|---|---|---|---|

| Response code | Segment | Item | Response code or redacted text | Asked, skipped, unknown or inapplicable | Version | Validation note |
|---|---|---|---|---|---|---|

## From evidence to requirements

1. Assign an incident ID. Preserve what was said or observed separately from the analyst's interpretation. Split distinct events. Code missing context, boundary handling, verification, change propagation, retrieval, successful existing practice and new themes.
2. Group by task and segment. Count unique participants separately from occurrences. Have a second reader independently code disputed excerpts where possible. Log disagreement, corrections and missing review capacity.
3. State the need as an actor, goal, context and consequence. Compare each need with the closest existing parent and child ID. Keep suggested solutions separate. Check whether it contradicts the proposal, permissions or another group.
4. Draft one SHALL behavior and observable acceptance check per accepted need. Trace evidence → need → proposed ID → test → decision. For conflicting evidence retain dissent and seek clarification. Mark proposals pending until the responsible owner and, for academic scope, supervisor have decided. Use a change record before altering the baseline.
5. Summarize survey counts with valid denominators by item and subgroup, presenting missing and unknown separately. For multi-select items count each respondent once per option. Do not add option percentages or combine incident counts with independent people. Separate self-report and observation. No causal, adoption or superiority claims.

### Blank analysis and change register

| Theme | Segment | Supporting incident codes | Contradictory evidence | Participants / eligible respondents | Missing | Interpretation and uncertainty | Follow-up |
|---|---|---|---|---|---|---|---|

| Need ID | Evidence IDs | Existing workaround | Consequence | Parent and child | Proposed acceptance test | Priority rationale | Approver, outcome and date |
|---|---|---|---|---|---|---|---|

## Evidence needed from the owner

Secure the applicable approval or record that none was required. Retain the consent version, invitation and eligibility log, completed instruments, de-identified observations, supporting and negative examples, coding and decision records. Supply only a permitted anonymized summary with actual method, dates, group counts, unanswered items, limitations and examples of resulting requirement changes for the defense. If participation is unavailable, disclose this and keep the evidence classified as document analysis.
