# Literature review

The first column dates the cited evidence. The last column distinguishes a reported limitation from how the study informs the proposed experiment. Source versions and full-text access are recorded in the [register](references.md).

| Source | Documented overlap | Evidence boundary and design implication |
|---|---|---|
| [R1](https://escholarship.org/content/qt2j8585xs/qt2j8585xs.pdf#page=108) 2011 ASE, author reprint | FORTA uses feature scenarios and execution traces to recover requirement–test links. | Chapter 4 reports manual scenario work and missed matches due to inheritance. Evaluate accuracy of links separately from truth of outcomes. |
| [R2](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014-abstract.html) 2014 FSE | Mutant detection correlates with real fault detection controlling for coverage | Correlation is not equivalence. Report seeded faults separately. |
| [R3](https://www.sciencedirect.com/science/article/pii/S0164121216000789) 2017-01 journal | Requirements smells flag potentially defective wording | A smell cannot settle intent. M02 requests clarification. |
| [R4](https://doi.org/10.1109/ICSEC47112.2019.8974699) 2019 ICSEC, abstract only | Compares two versions of use-case requirements to decide test reuse, partial update or generation. | The abstract establishes prior work on version-aware selection. It cannot settle detailed granularity or accuracy. See R25. |
| [R5](https://arxiv.org/abs/2109.09262) 2021-09 preprint, ICSE 2022 | TOGA predicts assertion and exception oracles from code context | Predicted behavior may differ from intent. Require independent contract evidence. |
| [R6](https://arxiv.org/abs/2302.06527) 2023-02 preprint | Adaptive LLM generation for JavaScript units | Code context differs from stakeholder prose. Preserve direct generation as a control. |
| [R7](https://arxiv.org/abs/2305.04764) 2023-05 preprint, FSE 2024 demo accepted | ChatUniTest combines generation, validation and repair | Executable repairs alone cannot certify business intent. Separate syntax and semantic outcomes. |
| [R8](https://arxiv.org/abs/2307.16023) 2023-07 preprint | Independent TOGA evaluation reports false positive assertions | Results are method-specific. Measure wrong blocks and missed contradictions separately. |
| [R9](https://cmumatt.github.io/assets/TerzoN_2025_preprint.pdf#page=2) 2025-07 PACMSE FSE, author copy | Composite oracle combines execution feedback and human annotations | Program feedback differs from independent revision review. Time human intervention separately. |
| [R10](https://arxiv.org/abs/2510.03641) 2025-10 preprint | Industry investigation of prompted high-level tests from requirements | Transfer across specifications is uncertain. Hold out entire rule families. |
| [R11](https://arxiv.org/abs/2606.06563) 2026-06-04 survey preprint | Synthesizes generation methods and flags hallucination and traceability | Secondary evidence cannot validate a detector. Test unsupported expectations directly. |
| [R12](https://www.mdpi.com/2079-9292/15/16/3694) 2026-08-18 journal | Multi-agent test generation study includes hallucination resistance in trustworthiness | An aggregate index cannot localize a stale claim. Report each error class. |
| [R25](https://thesai.org/Downloads/Volume14No1/Paper_105-An_Automated_Impact_Analysis_Approach_for_Test_Cases.pdf) 2023 IJACSA | Extends R4 with a prototype comparing use-case variables, including changes to ranges. It selects cases for reuse or regeneration. | Section III and the conclusion describe typed inputs and limitations for complex types. Comparing two numeric bounds alone would be a weak contribution. |
| [R26](https://www.sciencedirect.com/science/article/pii/S0950584918301599) 2019 Information and Software Technology | GuideGen produces directions for adapting acceptance tests after requirements evolve. | The authors identify the difficulty of isolating affected tests among several linked to a requirement. Include several expectations within the same case and score unaffected siblings. |
| [R27](https://arxiv.org/abs/2607.10277) 2026-07-11 preprint | Ma and Eisty generate Java oracles from business requirements and compare with a requirement-derived oracle and program behavior. | Pilot tasks derive from Defects4J fixes. Separate stakeholder-approved rule evidence from program output and avoid treating generated assertions as independent ground truth. |
| [R28](https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2026.1960601/full) 2026-10-19 journal | ReqTestAgent traces interpretations of ambiguous requirements to executable checks and compares verifier-enhanced baselines using mutation. | A reference implementation is available to the evaluator. Study the pre-execution decision first, then score the runnable subset separately. |

## What was known at selection

**Before March 2026.** R1–R10 and R25–R26 predate selection. Requirements analysis (R3), generation and repair (R5–R8, R10), human participation (R9) and impact analysis (R4, R25–R26) all have precedents. R25 is especially close to a numeric-limit example. GuideGen makes the problem of selecting the affected subset explicit. Treat R4 and R25 as one line of work when weighing independent evidence.

**During March 2026.** This sample establishes no separate March academic record. March product announcements are documented [separately](competitor-analysis.md). The day of idea selection is unknown.

**After March 2026.** R11–R12 and R27–R28 inform the current defence. R27 directly addresses business-rule oracles. R28 combines interpretation, verification and fault-detection measures. Neither result should be inferred to hold for a novice reviewing a non-executable test specification. Track semantic fabrication separately from syntax or compilation failures.

**Remaining question.** Measure the change in reviewer workload when a specific assertion can be rechecked using two approved clause revisions. Keep generated content, available evidence and review opportunities comparable. Count the cost of rule preparation, false blocks and missing links. A method that silently drops difficult assertions may appear cleaner while providing less protection. The [protocol](evaluation-plan.md) therefore measures retention, coverage and missed errors alongside precision.
