# Intended users and evidence strength

**Decision for recruitment.** Start with the students and junior developers named in the submitted proposal. “Primary” means intended by the project. No interviews, adoption data or measured demand establish actual use yet. The relevant activity is converting requirements into tests. Job titles alone do not establish a need or a permission.

| Segment | Status and source | Task to investigate | Evidence that could change the decision |
|---|---|---|---|
| Software engineering students learning testing | Primary, project brief and submitted proposal §§1, 3, 6.2 | Derive cases from a course story, explain a boundary and retrieve the reviewed work | If tasks only involve prescribed scripts, sample learners with genuine test design assignments separately. |
| Junior software developers | Primary, same sources | Define expected outcomes before or alongside implementation and update them after changes | Check whether they author, receive or never see test specifications. |
| Manual QA engineers | Candidate secondary, M07 and M09 designs | Execute steps, distinguish an unmet precondition from failure and preserve evidence | Seek recurring needs and counterexamples where the existing tool suffices. |
| Automation QA engineers | Candidate secondary, M08, M11–M15 and M17 designs | Judge whether checks remain valid and whether a locator repair changes intent | Confirm target restrictions and maintenance responsibility before widening scope. |
| QA leads or designated reviewers | Candidate secondary and possible informants, M05, M06, M10 | Resolve disagreements and assess the effort of independent review | Verify actual review authority, availability and conflicts of interest. |
| Other software developers | Potential collaborators, earliest idea and M09 | Reproduce a reported failure from expected and actual evidence | Distinguish junior authors from defect recipients before aggregation. |
| Project managers | Unconfirmed information consumers, M10 and M16 | Interpret evidence freshness and report limitations | Ask who actually uses release summaries and who can act. No presumed authority. |

A reviewer in the study, an application reviewer and a supervisor assessing academic work are different responsibilities. Use [permissions](permission-matrix.md) for proposed system privileges. Do not give participants production access. Do not promote a secondary segment on a single feature request. Document independent examples, negative cases and owner rationale before revising scope. See [first-round plan](elicitation-plan.md).
