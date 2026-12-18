# Field instruments • draft 1

Use with the [sampling and analysis plan](elicitation-plan.md). These are blank instruments. Proposed durations are scheduling estimates. Replace bracketed logistics before use. Keep administration neutral and permit skipping without justification.

## Participant information and consent

“I am [researcher and institution]. I am studying how people prepare and revise software tests. You are invited because of your experience or attempts with this task. The survey takes about five minutes. An interview takes about twenty minutes, with an optional ten-minute exercise. You can decline, skip items or stop without consequences for grades or work. There is no guaranteed personal benefit. Discussing mistakes may be uncomfortable. Please omit personal, employer, customer and confidential details. We use coded notes and no audio or video recordings. [Authorized people] will keep data in [approved location] until [deletion date]. De-identified summaries may appear in academic assessment. Small groups can be recognizable, so we will limit detail. You can request withdrawal using your participant code at [contact] until [cutoff before irreversible aggregation]. After that, your individual data may no longer be separable. For concerns contact [departmental contact].”

Record adult eligibility and understanding, then **yes / no** separately for participation, coded notes, optional observation and retention of the synthetic worksheet. Stop on non-consent to the selected method or required records. Declining an optional part does not prevent other participation. Store consent separately. For an online form disable identity capture and omit unneeded metadata. Pilot the refusal and exit paths before distribution.

## Semi-structured interview

Use the participant's own terminology. Ask for one concrete example before interpretations. Allow “nothing went wrong.”

1. What kind of work or coursework do you do, and what part of testing do you handle?
2. Think of the last time you needed to turn a written request into tests. What did you receive and what did you do first?
3. How did you decide what to test and what to leave out? Can you describe one input you selected?
4. How did you decide what should happen for that input? Where could someone else check it?
5. Was anything unclear? What did you do about that, if anything?
6. How did you document or share the result? How would you find it again?
7. Who, if anyone, reviewed the work? Describe how a disagreement or uncertainty was handled.
8. Recall the last time a rule changed. How did you decide what to revisit? If this never happened, skip this question.
9. Which tools or people helped? Which steps worked well? What, if anything, required repeating?
10. If you used generated suggestions, what did you keep, change or discard and why? Otherwise, how did you check your own work?
11. Did access, time, device choice, cost or data sensitivity affect your approach? Ask this only after eliciting unprompted barriers.
12. What would you keep about your current process? What one difficulty, if any, would you address first?

For a reviewer or report consumer ask what evidence they actually used in their last decision and what would have changed it. For someone unable to start, ask about attempts and barriers without inventing an incident.

## Optional observation

Give the participant a blank document. First show “A locker accepts a parcel when it is within the permitted weight.” Ask them to prepare whatever tests they normally would and mark unknowns. Record spontaneous questions before providing the same clarification to everyone. “For positive whole kilograms the locker accepts exactly those parcels weighing at most 8 kg. The screen always shows the parcel ID.” Ask them to finish the task. Then change only the limit to 12 kg. Ask what they would keep, change or check again and how they would find their earlier decision. Avoid suggesting boundary values. Record prompts, assistance, changes, completion and reasons separately. Keep these teaching examples out of the research holdout.

## Online survey

Apply the consent gate first. Use one answer unless specified. Include “prefer not to answer” on each item. Do not require free text. S1–S3 determine routing. Anchor S3–S11 to one latest eligible incident except for the explicit change question in S8.

| ID | Prompt | Response choices |
|---|---|---|
| S1 | Which perspective best describes your most recent work? | Student learning testing, junior developer, other developer, manual QA, automation QA, QA lead or reviewer, project manager, other |
| S2 | In the past three months, what have you done with tests based on a written request? | Select all applicable activities from author, attempt but could not start, review, execute, use results, none. None is exclusive. |
| S3 | For the latest attempt, what did you start from? | Story, formal requirement, issue, informal message, several sources, other, cannot recall, no attempt |
| S4 | How did you record your work? | Select all from paper, document, spreadsheet, issue tracker, test tool, code, chat, other, no record. No record is exclusive. |
| S5 | How did you decide the expected outcome? | Select all from written rule, stakeholder answer, existing system, teammate, generated suggestion, own judgment, other, outcome unresolved, did not evaluate |
| S6 | Which tasks, if any, needed additional work? | Select all from understanding the request, choosing inputs, defining outcomes, checking suggestions, locating work, revising after change, other, none, cannot recall |
| S7 | Who checked the result? | Self only, another person only, both, automated check only, nobody, unknown, inapplicable |
| S8 | On the latest requirement change, how did you identify work to revisit? | Read all, follow links, search text or code, ask someone, use automatic suggestions, combination, other, did not revisit, no change experienced |
| S9 | Did you use AI-generated suggestions in the incident selected in S3? | Yes, no, unsure. Only yes goes to S10. |
| S10 | What happened to the suggestions? | All retained as given, some edited or removed, all discarded, still under review, cannot recall |
| S11 | How easy was it to recover the reason for an expected result? | Very difficult, difficult, neither, easy, very easy, did not try, inapplicable |
| S12 | What worked well or prevented you from doing the task? | Optional text, omit identifying details |
| S13 | What would you change, if anything? | Optional text |

If S2 is none or an unsuccessful attempt is the only activity, go to S12–S13 after S3. If S3 is no attempt, collect barriers only. For consumers adapt “your work” to the record they used and allow inapplicable responses. Treat none, unknown, did not evaluate and inapplicable as exclusive against substantive options. Never frame this survey as a product endorsement.
