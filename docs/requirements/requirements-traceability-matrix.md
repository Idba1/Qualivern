# Requirements traceability matrix

All tests are planned. Execute W on responsive web and A on native Android. Each test exercises the corresponding SRS main, alternate and exception paths and checks its postcondition after reload. Capture redacted request, decision and resulting state for each. Q = owner QV-001, D = TP-DES-002 plus REQUIREMENT_COVERAGE, T = TP-DES-003, S = submitted proposal §§5.2–5.3, 5.6, 5.8. C confirmed owner constraint, P proposed behavior.

| Requirement | Source | Status | Use case | Android views | Acceptance tests | Decision |
|---|---|---|---|---:|---|---|
| FR-M01 | Q D S| P | UC-M01 | 5 | W-M01 / A-M01 | D2 |
| FR-M02 | Q D S| P | UC-M02 | 4 | W-M02 / A-M02 | D2 |
| FR-M03 | Q D S| P | UC-M03 | 4 | W-M03 / A-M03 | D3 |
| FR-M04 | Q D S| P | UC-M04 | 2 | W-M04 / A-M04 | D3 |
| FR-M05 | Q D S| P | UC-M05 | 2 | W-M05 / A-M05 | D2 |
| FR-M06 | Q D S| P | UC-M06 | 2 | W-M06 / A-M06 | D3 |
| FR-M07 | Q D | P | UC-M07 | 3 | W-M07 / A-M07 | D4 |
| FR-M08 | Q D | P | UC-M08 | 2 | W-M08 / A-M08 | D4 |
| FR-M09 | Q D | P | UC-M09 | 2 | W-M09 / A-M09 | D4 |
| FR-M10 | Q D | P | UC-M10 | 2 | W-M10 / A-M10 | D5 |
| FR-M11 | Q D | P | UC-M11 | 2 | W-M11 / A-M11 | D6 |
| FR-M12 | Q D | P | UC-M12 | 2 | W-M12 / A-M12 | D4 |
| FR-M13 | Q D | P | UC-M13 | 2 | W-M13 / A-M13 | D4 |
| FR-M14 | Q D | P | UC-M14 | 2 | W-M14 / A-M14 | D6 |
| FR-M15 | Q D | P | UC-M15 | 2 | W-M15 / A-M15 | D6 |
| FR-M16 | Q D | P | UC-M16 | 2 | W-M16 / A-M16 | D7 |
| FR-M17 | Q D | P | UC-M17 | 3 | W-M17 / A-M17 | D8 |
| QR-01 | Q D | C | shared | — | W-Q1 / A-Q1 | D1 |
| QR-02 | Q D | C | shared | — | W-Q2 / A-Q2 | D9 |
| QR-03 | Q T | C | shared | — | W-Q3 / A-Q3 | D9 |
| QR-04 | Q D | C | shared | — | W-Q4 / A-Q4 | D4 |
| QR-05 | Q | C | shared | — | W-Q5 / A-Q5 | D5 |
| QR-06 | Q | P | shared | — | W-Q6 / A-Q6 | D3 |
| QR-07 | D | P | shared | — | W-Q7 / A-Q7 | D4 |
| QR-08 | T | P | shared | — | W-Q8 / A-Q8 | D9 |
| QR-09 | T | P | shared | — | W-Q9 / A-Q9 | D9 |
