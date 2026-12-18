# Proposed project permissions • D2

No grant is approved. Default deny until policy activation. The server checks the acting identity, permission, project, resource revision and applicable policy for every request on both clients. A role is an authorization concept, distinct from an intended user group. Inactive controls remain denied through direct requests.

| Principal and scope | Candidate operations | Boundary or negative test |
|---|---|---|
| User, before sign-in | M01 authenticate | Cannot browse projects |
| Authenticated account | List own memberships, sign out and manage own appearance | Cannot change another person's preferences |
| Project creator, separately entitled account | M01 create workspace | No prerequisite membership of the new workspace. Creation alone grants no independent review rights. |
| Member, assigned project | M01 dashboard and permitted project details | Cannot open an unassigned project or change grants |
| Project administrator | M01 maintain settings and memberships | No self-escalation, inherited approval, unrestricted archive or policy bypass |
| Author | M02 write, analyze, clarify and submit source, M03 generate, edit and archive drafts, M04 request checks and submit for review | Cannot activate a baseline or approve own case |
| Analyst | M06 view links, coverage and impact, M16 protected preview and history | No reconciliation, export or publishing grant |
| Independent reviewer | M02 decide revision and confirm rule, M04 inspect evidence, M05 adjudicate and decide cases, M06 reconcile, M12 rank, select and compare, M13 review candidate | Deny authors and editors of the subject even if they hold multiple roles. Return changes to author. No worker dispatch from approval. |
| Tester | M07 assign within scope, record assigned steps and attach evidence, M09 triage, draft and confirm | Cannot record another tester's run or confirm inaccessible evidence |
| Operator | M08, M11, M12, M14 and M17 request or cancel permitted work, M13 request verification, cancel queued verification and view result | May refer a failure to a tester. Cannot confirm a defect under this grant, reset devices or replace assertions. |
| Integrator | M15 configure approved connector, inspect pipeline and request controlled retry | No raw secret access, branch bypass or release right |
| Release reviewer | M10 inspect permitted gate evidence and history | No release action or override |
| Worker service, scoped attempt | Claim authorized job, record progress, append outcomes and evidence | No project browsing, independent approval or target substitution |

Project roles include only the member view plus listed operations. The creator grant and worker identity are separate. Legitimate assignments and author responsibility must survive role changes. An actor who authored or edited the revision being decided is ineligible even after reassignment. Apply independence also to rule mappings and locator candidates under review. For M12 the reviewer finalizes a case list derived from impact evidence. This permits selecting or excluding existing cases, never changing or approving their content. Without an eligible person the item stays pending. AI has no decision grant.

The desktop creation mock offers individual approval. The M02 and M05 review designs require independence. Pending D2, constrain any individual workspace to unapproved work where an independent reviewer is unavailable. The displayed team labels such as QA Lead do not automatically confer these capabilities.

All roles denied export and publication pending D7. For each grant test the eligible principal, a member without that action, a revoked identity, another project, expired session and both direct and client requests. Test self-approval across combined roles, denial after a role change and one legitimate independent decision. Confirm no unauthorized side effect or disclosure and a restricted denial trail.
