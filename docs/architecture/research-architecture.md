# Research architecture • M02–M06

**Version-Aware Assertion-Level Verification of AI-Generated Software Test Cases Using Requirement-Grounded Rules and Independent Human Review**

The [gap decision](../research/research-gap.md) remains Partially Supported. The proposed comparison tests cost and error trade-offs. It grants no approval to run a study or use a provider.

## 6. AI verification workflow

```mermaid
flowchart TD
    A["M02 source and acceptance criteria"] --> B{"Intent clear and independently approved?"}
    B -->|No| C["Hold and request clarification"]
    B -->|Yes| D["Freeze revision, clauses, spans and rule version"]
    D --> E["M03 model drafts with recorded provenance"]
    D --> F["M03 examples for confirmed discrete rules"]
    E --> G["Validate shape and preserve generation origin"]
    F --> G
    G --> H{"M04 source and revision check"}
    H -->|Missing support| J["Block and return for correction"]
    H -->|Wrong revision| K["Hold for M06 reconciliation"]
    H -->|Current evidence| I{"Formal rule and all conditions available?"}
    I -->|No| L["Abstain and request independent interpretation"]
    I -->|Yes| M{"Outcome agrees?"}
    M -->|No| J
    M -->|Yes| N["M05 inspect eligible snapshot"]
    L -->|Resolved with reasons| N
    L -->|Unresolved| C
    N --> O{"Independent, current and explicitly approved?"}
    O -->|No| P["Return, reject or hold"]
    O -->|Yes| Q["M06 retain decision and support set"]
    Q --> R["On replacement compare identical input across versions"]
    R -->|Changed truth| S["Mark stale and require correction and reapproval"]
    R -->|Unknown| K
    R -->|Same truth| T["Retain comparison and apply carry-forward policy"]
```

Malformed responses are quarantined before use. The diagram focuses on accepted structure. No probable judgment changes a deterministic finding or human decision. An AI hint about relevance does not prove that a real citation entails the assertion.

## Information contract

| Stage | Record and invariant | Recovery |
|---|---|---|
| Source | Stable requirement identity, immutable version and exact text hash. Store clause identity across edits separately from a specific clause occurrence. Use a documented offset convention over the frozen text. Link every acceptance criterion and approved rule to that version. | A removed or split clause needs explicit successor evidence. Never map solely by number or fuzzy similarity. |
| Generation | Provider adapter accepts authorized minimized text, category set, schema, model identifier, settings and prompt version. Returns typed draft candidates or a failure category plus usage, attempt and response digest. Record rule-generated and model-generated origins separately. | Retain first response for permitted study use before truncation or retry. Retry known failures under policy only. Reconcile uncertain provider outcomes. |
| Assertion | Bind one atomic expectation to its input, predicate, case revision and zero or more cited clause occurrences. Keep the source fragment hash and decision context. Zero links are allowed on unverified drafts only. | A link to the right story is insufficient. Show missing source or revision mismatch separately. |
| Verification | Store per-assertion rule version, evidence, evaluated input and structured disposition. Model advice is labeled separately. Record validation infrastructure failure as pending. | Follow [QR-06](../requirements/SRS.md) priority and counterexamples. Keep every attempt. Never guess missing units, reverse an implication or silently coerce an invalid number. |
| Human decision | Retain actor, subject hash, evidence set, current baseline, rationale, time and original validation snapshot. Check editor history and grants at commit. | Informal judgments remain human decisions. Hard blockers need author correction and revalidation. Prior approval is history after an edit. |

### Selective revalidation and race safety

When M02 commits a replacement, invalidate eligibility for changed or unresolvable dependencies before another dispatch can use them. Include affected rule mappings, applicability conditions, deletions and unresolved lineage. If applicability cannot be bounded, hold the uncertain scope. Reverse links accelerate the lookup but cannot prove that an unlinked case is safe. Expose newly uncovered clauses. Preserve original citations in place and attach comparisons to the old and new versions.

Compare the **same** original assertion and inputs to both reviewed predicates. A previously supported assertion that no longer holds is stale. Its new result can also be contradictory. A missing replacement alone is uncertainty. An unrelated receipt clause remains unchanged. A still-supported value under a revised clause requires recorded comparison and fresh confirmation until D3 approves carry-forward. A single held assertion prevents whole-case execution. Count it once at assertion level. Repeat the support-set check under the same transaction guard on approval and dispatch.

Use the [worked example](../requirements/requirements-traceability-matrix.md). With all other conditions met and an explicit two-way positive whole-BDT cap, approval at 6000 contradicts V1 at 5000. Rejection becomes stale under V2 at 10000. Approval at 4000 remains supported. A timing claim without text is unsupported. A rule saying “normally” remains unresolved. These are fixtures, never findings from a study.

## Reproducibility boundary

Keep the research harness offline from production records. Use versioned synthetic inputs and approved redacted exports only. No product export right is implied. The harness can invoke the same pure verifier in isolation. Freeze a manifest containing corpus and split digests, family and change IDs, prompt template hashes, schema, model snapshot, budget K, tool revisions, seeds where supported, ordering, retry rules, reviewer protocol and analysis version. Store source and result hashes with access-controlled artifacts outside Git. Keep the blinded labeling key and consent records separate.

Follow the [evaluation protocol](../research/evaluation-plan.md) for A direct, B structured and C hybrid. Reuse the identical capped B set for detector comparisons. Keep raw, capped, automatically retained, review queue and independently adjudicated outputs separate. Save exclusions and overflow, wall time, tokens, mapping and rule preparation, review minutes, failures, holds and changed decisions. Compare case flags, clause flags and rule checks. Report unsupported and contradictory results, missed positives, false blocks, stale recall, unaffected items, coverage and abstention using the frozen definitions. Never label a human edit as an automated gain. Independent annotations of the original prose and adjudication supply the reference labels. No model judges its own correctness. Mutation or fault replay needs a separate authorized isolated fixture and cannot be inferred from draft quality.
