# Qualivern evidence register

Targeted English-language web review for QV-001, 18 December 2026. Searches combined product names with release notes, AI test generation and suspect links, and scholarly searches combined oracle evaluation, human feedback, requirement traceability, test evolution, hallucinations and mutation. Included directly relevant primary records and one synthesis. Excluded undated claims from chronology. This is a purposive review with no exhaustive database screening. Dates identify cited versions or reporting periods. Preprint labels describe the copy used. See companion matrices for capabilities and limits.

Evidence grades indicate access to the cited evidence. H denotes a publication record with relevant study content, a copy bearing the published article or proceedings details, a standard catalogue entry or a dated first-party release. M denotes a preprint, dissertation reprint, product guide or vendor summary. L denotes indexed text only. An arXiv acceptance note alone does not raise the grade. The grades do not measure study quality. No live product trials.

## QV-001A source audit

The four previously unresolved records include two academic papers and two product documents. The review used exact titles, DOIs, author repositories and vendor documentation. Follow-up searches for acceptance-test maintenance, requirement changes and requirement-derived test oracles added R25–R28. The original IDs are stable. A, B and C denote evidence before, during and after March 2026. U denotes unknown introduction date. Neither an index crawl nor a documentation update establishes a release.

| ID | Access and verification | Limit on use |
|---|---|---|
| R1 | The [UC San Diego dissertation](https://escholarship.org/content/qt2j8585xs/qt2j8585xs.pdf#page=108) identifies chapter 4 as a full reprint on printed page 108. Reviewed §§4.4–4.7 including Tables 4.1–4.2 and threats to validity. | Author version. Table 4.1 includes Apache Commons CLI alongside the three systems named in the [IEEE abstract](https://ieeexplore.ieee.org/abstract/document/6100102). Do not treat the two texts as identical or transfer results. |
| R4 | [Indexed IEEE abstract](https://ieeexplore.ieee.org/document/8974699/) and [university publication record](https://computing.psu.ac.th/cv/search?year=2019) corroborate the ICSEC paper. IEEE requested browser verification. [OpenAlex](https://api.openalex.org/works/W3004171511) and [Semantic Scholar](https://api.semanticscholar.org/graph/v1/paper/DOI:10.1109/ICSEC47112.2019.8974699?fields=title,openAccessPdf) yielded no open PDF. | Original full text unresolved. Use only abstract-level method claims. R25 explicitly extends R4 in its introduction and identifies it as reference 10. Its experiments belong to R25. |
| R17 | Full mabl release note, including the editing and regeneration instructions. | March 20 is the note date for Desktop 2.45.2. The August 20 documentation update does not shift the feature into C. |
| R22 | Full Jama Connect guide recovered at the current /ah/en/ address, including trigger configuration and clearing steps. | No verified first release date. |

The other original records were rechecked at least at abstract, catalogue or product-page level. The Xray HTML page initially returned a shell. Its linked [first-party Markdown version](https://docs.getxray.app/space/XRAY/301699663.md) directly confirms filtering by version or test plan. Do not date the feature from the guide's creation date.

## Stable source register

- R1 · M · 2011-11 ASE paper · C. Ziftci and I. Krueger, [Tracing requirements to tests with high precision and recall](https://doi.org/10.1109/ASE.2011.6100102) · Consulted [2013 dissertation reprint, chapter 4](https://escholarship.org/content/qt2j8585xs/qt2j8585xs.pdf#page=108)
- R2 · H · 2014 FSE · [Are mutants a valid substitute for real faults in software testing?](https://homes.cs.washington.edu/~mernst/pubs/mutation-effectiveness-fse2014-abstract.html)
- R3 · H · 2017-01 journal · [Rapid quality assurance with Requirements Smells](https://www.sciencedirect.com/science/article/pii/S0164121216000789)
- R4 · L · 2019-10-30 to 2019-11-01 ICSEC · A. Intana and T. Sriraksa, [Impact Analysis Framework of Test Cases Based on Changes of Use Case Based Requirements](https://doi.org/10.1109/ICSEC47112.2019.8974699)
- R5 · M · Preprint first posted 2021-09-20, cited v2 2022-04-20, ICSE 2022 per authors · [TOGA: A Neural Method for Test Oracle Generation](https://arxiv.org/abs/2109.09262v2)
- R6 · M · Preprint first posted 2023-02-13, cited v4 2023-12-11 · [An Empirical Evaluation of Using Large Language Models for Automated Unit Test Generation](https://arxiv.org/abs/2302.06527v4)
- R7 · M · Preprint first posted 2023-05-08, cited shorter v2 2024-05-07, FSE 2024 demo accepted per authors · [ChatUniTest: A Framework for LLM-Based Test Generation](https://arxiv.org/abs/2305.04764v2)
- R8 · M · Preprint first posted 2023-07-29, cited v2 2023-08-25 · [Neural-Based Test Oracle Generation: A Large-scale Evaluation and Lessons Learned](https://arxiv.org/abs/2307.16023v2)
- R9 · H · 2025-07 PACMSE FSE, author copy · [TerzoN: Human-in-the-Loop Software Testing with a Composite Oracle](https://cmumatt.github.io/assets/TerzoN_2025_preprint.pdf#page=2)
- R10 · M · 2025-10 preprint · [Generating High-Level Test Cases from Requirements using LLM: An Industry Study](https://arxiv.org/abs/2510.03641)
- R11 · M · Survey preprint first posted 2026-06-04, cited v2 2026-06-13 · [AI-Driven Test Case Generation from Natural Language Requirements: A Survey of Techniques and Research Gaps](https://arxiv.org/abs/2606.06563v2)
- R12 · H · 2026-08-18 journal · [A Formal Trustworthiness Construct for Large Language Model-Based Test Generation: A Multidimensional Index Empirically Evaluated Through a Multi-Agent Study](https://www.mdpi.com/2079-9292/15/16/3694)
- R13 · H · A 2026-02-19 · [Smarter test case generation with more input sources - Browserstack](https://www.browserstack.com/release-notes/en/smarter-test-case-generation-with-more-input-sources)
- R14 · M · A 2025 Q1 · [Qase Q1 Product Updates: The Future of Test Automation is Here – Qase](https://www.qase.io/blog/qase-q1-2025-product-update/)
- R15 · H · A 2025-12 update · [December 2025 Updates](https://www.practitest.com/updates/2025/12/december-2025-updates/)
- R16 · H · B 2026-03-17 · [Introducing AI Agents on Testing Toolkit 🛠 - Browserstack](https://www.browserstack.com/release-notes/en/introducing-ai-agents-on-testing-toolkit)
- R17 · H · B 2026-03-20 · [2026/03/20 - Edit visual assertion criteria – mabl docs](https://docs.mabl.com/release-notes/latest/20260320-edit-visual-assertion-criteria/)
- R18 · H · B 2026-03-26 early access, C 2026-04-09 default · [TestRail 10.2.0 Default (1076) – TestRail Support Center](https://support.testrail.com/hc/en-us/articles/47294381299732-TestRail-10-2-0-Default-1076)
- R19 · M · undated capability · [Generate Test Cases & Test Steps with AI - Katalon Docs](https://docs.katalon.com/katalon-platform/create-tests/generate-test-cases-with-ai)
- R20 · M · undated capability · [Automate Test Cases](https://testsigma.com/docs/atto/generative-ai/generate-tests/automate-test-cases/)
- R21 · M · undated capability · [Generate test cases with Tosca Agentic Test Automation](https://docs.tricentis.com/tosca-cloud/en-us/content/ai_integration/agentic_test_automation/generate_testcase.htm)
- R22 · M · U · [Clear suspect links – Jama Connect](https://help.jamasoftware.com/ah/en/manage-content/coverage-and-traceability/relationships/clear-suspect-links.html)
- R23 · M · U · [Overall Requirements Coverage Gadget - Xray Server + DC - Xray](https://docs.getxray.app/space/XRAY/301699663/Overall%2BRequirements%2BCoverage%2BGadget)
- R24 · H · 2018 standard catalogue · [ISO/IEC/IEEE 29148:2018 - Systems and software engineering — Life cycle processes — Requirements engineering](https://www.iso.org/standard/72089.html)
- R25 · H · A 2023, IJACSA 14(1) · A. Intana, K. Laosen and T. Sriraksa, [An Automated Impact Analysis Approach for Test Cases based on Changes of Use Case based Requirement Specifications](https://thesai.org/Downloads/Volume14No1/Paper_105-An_Automated_Impact_Analysis_Approach_for_Test_Cases.pdf) · [DOI](https://doi.org/10.14569/IJACSA.2023.01401105)
- R26 · H · A 2019-06 issue, Information and Software Technology 110 · S. Hotomski and M. Glinz, [GuideGen: An approach for keeping requirements and acceptance tests aligned via automatically generated guidance](https://www.sciencedirect.com/science/article/pii/S0950584918301599) · [DOI](https://doi.org/10.1016/j.infsof.2019.01.011) · Publisher abstract and section excerpts
- R27 · M · C 2026-07-11 preprint · T. Ma and N. U. Eisty, [From Business Requirements to Test Assertions: Evaluating LLM-Generated Oracles on Real Bugs](https://arxiv.org/abs/2607.10277) · Abstract
- R28 · H · C 2026-10-19, Frontiers in Artificial Intelligence 9 · Y. Shi and R. Song, [ReqTestAgent: execution-grounded language-model agents for acceptance testing under requirement ambiguity](https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2026.1960601/full) · Journal article
