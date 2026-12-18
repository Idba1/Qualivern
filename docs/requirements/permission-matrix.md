# Proposed project permissions • D2

No grant is approved. Default deny until policy activation. Both clients submit requests to the same enforcement point. All grants below require membership except sign-in. A member may read assigned project records and edit only personal appearance. Specialized roles inherit member access. No implicit administrator bypass.

| Role | Candidate operations | Restriction |
|---|---|---|
| Project administrator | M01 create project, manage memberships and settings | No inherited approvals |
| Author or analyst | M02 draft, M03 generate and edit, M04 request validation, M06 inspect impact, M16 preview | Cannot approve own revision |
| Independent reviewer | M02 approve baseline, M04 inspect, M05 adjudicate, M06 reconcile, M12 select, M13 review | Deny authors and editors of subject revision |
| Tester | M07 assign and record, M09 confirm defect | Only assigned evidence |
| Operator | M08, M11, M12, M14, M17 request or cancel approved work, M13 request verification | No arbitrary targets or reset |
| Integrator | M15 configure approved provider and inspect events | No raw secret access |
| Release reviewer | M10 inspect evidence | No release or override |
| Worker service | Claim scoped job, append results | No review or project browsing |

All roles denied export and publication pending D7. Test each grant with eligible, wrong-project, revoked and expired identities on both clients. Test combined author and reviewer roles for self-approval denial.
