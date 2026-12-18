# Literature review

| Source | Documented overlap | Evidence boundary and design implication |
|---|---|---|
| [R1](https://ieeexplore.ieee.org/abstract/document/6100102) 2011 IEEE conference | Feature-mediated requirement–test links | Link recovery does not establish expected values. Compare case and assertion granularity. |
| [R2](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014-abstract.html) 2014 FSE | Mutant detection correlates with real fault detection controlling for coverage | Correlation is not equivalence. Report seeded faults separately. |
| [R3](https://www.sciencedirect.com/science/article/pii/S0164121216000789) 2017-01 journal | Requirements smells flag potentially defective wording | A smell cannot settle intent. M02 requests clarification. |
| [R4](https://ieeexplore.ieee.org/document/8974699/) 2019 IEEE conference | Use-case changes drive test impact analysis | Case impact leaves the specific wrong expectation to establish. Include a case-level baseline. |
| [R5](https://arxiv.org/abs/2109.09262) 2021-09 preprint, ICSE 2022 | TOGA predicts assertion and exception oracles from code context | Predicted behavior may differ from intent. Require independent contract evidence. |
| [R6](https://arxiv.org/abs/2302.06527) 2023-02 preprint | Adaptive LLM generation for JavaScript units | Code context differs from stakeholder prose. Preserve direct generation as a control. |
| [R7](https://arxiv.org/abs/2305.04764) 2023-05 preprint, FSE 2024 demo accepted | ChatUniTest combines generation, validation and repair | Executable repairs alone cannot certify business intent. Separate syntax and semantic outcomes. |
| [R8](https://arxiv.org/abs/2307.16023) 2023-07 preprint | Independent TOGA evaluation reports false positive assertions | Results are method-specific. Measure wrong blocks and missed contradictions separately. |
| [R9](https://cmumatt.github.io/assets/TerzoN_2025_preprint.pdf#page=2) 2025-07 PACMSE FSE, author copy | Composite oracle combines execution feedback and human annotations | Program feedback differs from independent revision review. Time human intervention separately. |
| [R10](https://arxiv.org/abs/2510.03641) 2025-10 preprint | Industry investigation of prompted high-level tests from requirements | Transfer across specifications is uncertain. Hold out entire rule families. |
| [R11](https://arxiv.org/abs/2606.06563) 2026-06-04 survey preprint | Synthesizes generation methods and flags hallucination and traceability | Secondary evidence cannot validate a detector. Test unsupported expectations directly. |
| [R12](https://www.mdpi.com/2079-9292/15/16/3694) 2026-08-18 journal | Multi-agent test generation study includes hallucination resistance in trustworthiness | An aggregate index cannot localize a stale claim. Report each error class. |

R1–R10 precede March 2026. No March paper was separately established in this sample. R11–R12 postdate selection. R3 concerns input quality, R5–R8 model output, and R9 human judgment. Each can improve a different stage while leaving the final expectation wrong. R1 and R4 make traceability and impact weak novelty claims. R12 motivates isolating semantic fabrication from missing symbols or compilation errors. Results from executable unit tests cannot be transferred directly to manual specifications. See [register](references.md).
