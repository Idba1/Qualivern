# Existing solution comparison

A precedes March 2026, B falls within March, C follows it. U means introduction unknown. Dates are announcement or track dates, never inferred from page freshness. The selection day is unknown. The April default track is a rollout of a March beta, with no separate new invention inferred.

| Source | Documented overlap | Evidence boundary and design implication |
|---|---|---|
| [R13](https://www.browserstack.com/release-notes/en/smarter-test-case-generation-with-more-input-sources) A 2026-02-19 | BrowserStack expands generation inputs | Context alone cannot prove entailment. Use grounded prompts. |
| [R14](https://www.qase.io/blog/qase-q1-2025-product-update/) A 2025 Q1 | Qase launches AIDEN generation | Generation evidence does not quantify wrong expectations. Compare drafts. |
| [R15](https://www.practitest.com/updates/2025/12/december-2025-updates/) A 2025-12 update | PractiTest SmartFox refines steps and surfaces similar tests | Similarity is distinct from contradiction. Include plausible wrong steps. |
| [R16](https://www.browserstack.com/release-notes/en/introducing-ai-agents-on-testing-toolkit) B 2026-03-17 | BrowserStack Toolkit introduces agents including case generation | Channel release, not first product capability. Test artifact grounding. |
| [R17](https://docs.mabl.com/release-notes/latest/20260320-edit-visual-assertion-criteria/) B 2026-03-20 | mabl allows visual assertion criteria edits | Editing criteria does not demonstrate change detection. Preserve revision history. |
| [R18](https://support.testrail.com/hc/en-us/articles/47294381299732-TestRail-10-2-0-Default-1076) B 2026-03-26 early access, C 2026-04-09 default | TestRail 10.2 AI script generation beta | Two tracks for one release. Script generation does not measure semantic fidelity. |
| [R19](https://docs.katalon.com/katalon-platform/create-tests/generate-test-cases-with-ai) U | Katalon generates cases and steps from requirements | Input linkage leaves oracle correctness unmeasured. Compare B. |
| [R20](https://testsigma.com/docs/atto/generative-ai/generate-tests/automate-test-cases/) U | Testsigma Atto turns prompts and requirements into tests | Automation is insufficient evidence of entailment. Evaluate outcomes. |
| [R21](https://docs.tricentis.com/tosca-cloud/en-us/content/ai_integration/agentic_test_automation/generate_testcase.htm) U | Tricentis Tosca Agentic Test Automation generates cases from language | Generation documentation cannot quantify stale flags. Include edits. |
| [R22](https://help.jamasoftware.com/en/manage-content/coverage-and-traceability/relationships/clear-suspect-links.html) U | Jama Connect flags suspect downstream links after upstream edits | Closest change-control analogue. Compare blanket invalidation with selective review. |
| [R23](https://docs.getxray.app/space/XRAY/301699663/Overall%2BRequirements%2BCoverage%2BGadget) U | Xray reports requirements coverage | Coverage alone can count wrong tests. Count supported checks separately. |

The strongest composite comparator joins grounded generation, suspect links and criterion review. No row establishes whether that product implements every step or how well it performs. A missing description is unknown. [Evidence grades](references.md).
