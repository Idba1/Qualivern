# Qualivern UML diagrams

These diagrams describe the candidate [SRS](../requirements/SRS.md) for responsive web and native Android. They use the proposed [permissions](../requirements/permission-matrix.md). A diagram grants no operational authority. The selection of workflows is an engineering recommendation for the [mid-defense](../academic/mid-defense-content.md).

## Use cases

The rectangle encloses Qualivern’s application services. The actors stand outside that boundary. Associations show participation, without implying sequence or role inheritance. The authorized worker is a service principal acting on a scoped job. “Service” in an activity denotes Qualivern’s own server-side logic.

| Editable diagram | Scope | Question for review |
|---|---|---|
| [UC-SYS · Overall system](UC-SYS.svg) | M01–M17 | Which roles may initiate each goal on either client? |
| [UC-CORE · Requirement and test revisions](UC-CORE.svg) | M02–M06 | Who authors, validates, approves and reconciles changes? |
| [UC-OPS · Execution and evidence](UC-OPS.svg) | M07–M09, M11–M15, M17 | Who selects scope, requests a run, executes it and confirms a defect? |

UC-SYS shows the account-level appearance choice (QR-03 and QR-09). A signed-in user can change personal preferences without a project membership. QR-02 and QR-08 apply to the client interactions throughout. UC-OPS shows the M15 integrator’s scope and retry history. A07 describes downstream execution after authorization.

## Activities

Start at the solid circle. Follow arrows through rounded actions and choose the matching bracketed guard at a diamond. A ring around a dot ends that invocation. A return for edits or clarification starts a new invocation after correction. In A07 and A09 the opening decision selects one path. The two columns do not run concurrently.

Each Mxx label refers to the corresponding FR-Mxx parent and UC-Mxx in the [traceability matrix](../requirements/requirements-traceability-matrix.md). The header lists associated parents. Every path assumes that the server checks identity, current scope and action at the point of use. It denies attempts outside those rights, including attempts through a different client. Signing in precedes membership checks. Project creation uses a separate entitlement.

| Editable activity | Main requirement parents | Review case |
|---|---|---|
| [A01 · Authentication and project creation](A01.svg) | M01 | A signed-in account lacks a creation grant or opens another project directly. |
| [A02 · Requirement analysis and clarification](A02.svg) | M02, M06 | A newer draft appears before save, or a reviewer returns an unclear condition. |
| [A03 · Hybrid test generation](A03.svg) | M02–M04 | Quarantine malformed output. Reconcile an unknown outcome before considering a retry. |
| [A04 · Assertion validation](A04.svg) | M03–M05, QR-06 | Missing evidence blocks. A wrong revision places the item on hold under FR-M04.02. Distinguish a contradiction from an uncertain rule. |
| [A05 · Independent approval](A05.svg) | M04–M06, QR-06 | The reviewer edited the subject or the baseline changed during review. |
| [A06 · Change impact and revalidation](A06.svg) | M02, M04–M06, QR-06 | An old outcome becomes stale while an unrelated check remains correct. |
| [A07 · Execution and evidence](A07.svg) | M07, M08, M11–M14, M17, QR-04 | A manual upload fails or an automated job is interrupted. |
| [A08 · Defect reporting and confirmation](A08.svg) | M07–M09, M17 | A tester loses access to the supporting failure before confirmation. |
| [A09 · Release readiness and reporting](A09.svg) | M10, M16, QR-05 | Report stale sources explicitly and keep scoring, overrides and external sharing disabled. |
| [A10 · Remote Android testing](A10.svg) | M17, M09, QR-04 | A reservation expires before dispatch. Stop the command and quarantine the target if cleanup cannot be confirmed. Never default to the client phone. |

### Suggested walkthrough

Use UC-CORE and A04–A06 together. Suppose the approved rule allows a refund **if and only if** its amount is at most BDT 5,000, with every other condition met. A test expecting approval at BDT 6,000 contradicts that rule. After correction, an independent reviewer can consider the rejection case. A new cap of BDT 10,000 makes that rejection stale. Hold the affected case and preserve its former approval as history. If the text merely permits approval without establishing the full decision rule, route it for clarification. This example is synthetic.

### Editing and checks

The SVG files are the editable sources. Open them in a vector editor or edit their XML directly. Labels are live text. Shapes, decisions, actors and associations have named groups. Retain the root requirement references and update adjacent connectors when moving a group. No raster image, remote asset, script or external rendering service is needed.

For a revision, compare the diagram with the [open decisions](../requirements/open-decisions.md), verify the actor and exception path in the SRS, check unique XML IDs and render the complete image. Inspect guard labels, line crossings, text fit and visible endpoints. Rendering checks concern the documents only. No test execution or policy approval follows from them.
