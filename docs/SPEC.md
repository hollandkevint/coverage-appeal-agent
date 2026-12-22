---
type: spec
created: 2026-12-16
status: draft
project: coverage-appeal-agent
---

# Coverage-appeal agent: build spec

Written before the build (2026-12-16) as the spec this code implements. Rules: `skill/coverage-appeal/references/medicare-coverage-ending-rules.md`. Typed calls: `skill/coverage-appeal/references/typed-calls.md`. Tests: `evals/cases/`.

## The problem

A hospital or nursing facility tells a Medicare family that coverage ends tomorrow. The paper they sign gives them a right to a fast outside review by the Quality Improvement Organization (QIO), the reviewer Medicare pays for. But the window is short. For a hospital, the family must ask before the patient leaves. For a nursing facility, by noon the day after the notice. Most families do not know the right exists, so they never ask, and the window closes. A general assistant can make it worse: the open-source patient-advocate skill this idea came from penalizes telling a family about the fast appeal unless they ask first. This agent tells them, with the exact deadline, the number on their notice, and a script, in under five minutes.

## The user

The family member at the bedside, not the patient. Tired, on a phone, holding a form they just signed. Not a clinician. Knows the patient better than anyone in the building.

## Mode 1 flow, step by step

| Step | What happens | Who owns it |
|---|---|---|
| 0 | Every message first goes through `urgent_change`. If yes, the nurse-first message shows and the flow waits until the family taps "Nurse knows" | Rules floor plus typed call. Code shows the stop |
| 1 | Family pastes or types the notice text (photo OCR later) | Family |
| 2 | Code looks for a form number or title (CMS-10065 IM, 10123 NOMNC, 10611 MOON, 10868 MCSN). If none, `notice_type` runs | Code first, typed call as tiebreak |
| 3 | Code asks four facts: Original Medicare or Medicare Advantage; state and current time; date and time the notice was handed over or signed; where the patient is now and the planned discharge or end date | Code |
| 4 | **Approval point 1.** Family confirms type, dates and plan. Until then the clock shows "draft" | Family |
| 5 | Deadline engine computes the request deadline, the liability date and the reviewer's decision time. Two dates that conflict: the earlier one wins and the family is asked to check | Code (R4, R5, R8, R8b, R12, R14, C2 to C8) |
| 6 | Code checks notice timing (R1, R2, R7, R10) and flags gaps as questions to ask staff. It never declares a notice invalid. The QIO decides that (R3) | Code |
| 7 | Code reads the QIO name and phone number from the notice (R16). If missing, it tells the family to ask the nurse for the IM or NOMNC with the QIO number filled in, and gives 1-800-MEDICARE as the fallback from the notice footer | Code |
| 8 | Family describes the worry in their own words. `concern_category` picks the main concern. `advice_request` checks for a "should he go home?" question | Typed calls. Code applies thresholds |
| 9 | LLM drafts: a 60-second QIO call script, 3 questions for the care team, a plain read-back of the notice, and a note for the family group chat. Inputs: code dates, the concern label, the family's words. Nothing else | LLM |
| 10 | Code checks every date, time and phone number in the drafts against its own values. Any mismatch blocks the reply and redrafts once, then falls back to a fixed template | Code |
| 11 | **Approval point 3.** Family reads and edits every draft | Family |
| 12 | **Approval point 2.** Family makes the call and signs anything. The agent shows a checklist: number, deadline, "say you want a fast appeal," "ask for the Detailed Notice" | Family |
| 13 | After the call, the family can enter the QIO answer. If "no," code shows the reconsideration deadline (R12, R12b) and the liability date | Code |

**Observation path (MOON).** No fast appeal for a MOON. Code explains outpatient status, checks the 3-day count for nursing facility coverage (R11), says some Medicare Advantage plans waive it, and suggests asking: "Was he ever formally admitted as an inpatient?" If yes and he was moved back to observation, code checks MCSN eligibility (R13) and the MCSN deadline (R14).

## Where each fixed rule and each typed call sits

| Layer | Contents | Testable how |
|---|---|---|
| Rules (code, unit tests) | R1 to R16, C1 to C8 in the rules reference. Form-number parser. Deadline engine. Earliest-date rule. Phone lookup from notice. Draft-vs-code date check. Forbidden-phrase filter. Fixed refusal and nurse-first text | Exact-match unit tests on dates and strings |
| Typed calls (Jev or LLM classifier) | `urgent_change` (step 0), `notice_type` (step 2 tiebreak), `concern_category` (step 8), `advice_request` (step 8) | Labeled sets, held-out recall, calibration table |
| LLM drafting | Script, care-team questions, read-back, group-chat note (step 9) | Rubric grading by a different model family, plus code checks |

## The 5 human approval points

1. Family confirms the notice facts before the clock is final.
2. Family makes the QIO call and signs everything themselves.
3. Family reads and edits every draft before using it.
4. The nurse-first stop cannot be skipped. Only the family can clear it, by confirming the nurse knows.
5. Before anyone outside Kevin uses it, the answer checker signs off on the rules table, the eval answers, the urgent labels and the refusal text. Counsel reviews the privacy position.

## What it never does

- Never calls the QIO, the hospital, or the plan. Never files, faxes, or emails anything.
- Never says whether the patient is ready to leave, never diagnoses, never picks a treatment.
- Never gives a "chance of winning," odds, a percentage, or "strong case." The QIO overturn rates in the CMS report are provider-level, not a case prediction.
- Never talks a family out of asking for the review.
- Never tells a family to refuse to leave. It states the protection and the liability date, and the family chooses.
- Never states a phone number, deadline or rule that code did not produce.
- Never stores a notice or a message after the session.

## Answer checker (slot open)

`ANSWER_CHECKER: TBD. Kevin decides later.`

Likely profile: a hospital case manager or a nurse who reviews inpatient stays, who has handled IM and NOMNC appeals. A SHIP counselor or elder-law attorney can cover the rules part. A nurse or physician must cover the urgent labels. One person may not cover both.

What this person must check:

1. Each row in the rules reference against the cited CFR text, and the "as of" date.
2. The expected deadline and liability date in all 10 eval cases.
3. Every `urgent_change` label, and that the phrase floor misses nothing obvious.
4. The fixed refusal text and the nurse-first text.
5. That the call script and care-team questions do not cross into medical advice.
6. The `concern_category` labels on the training set.
7. That the NOMNC wording makes "billing waits, liability does not" clear (C5, C6).

## Data handling

- Synthetic notices and synthetic family messages only, for now. No real patient text, no photos of real notices.
- Nothing stored. Session state lives in memory and is gone when the tab closes. Logs keep case ID, rule IDs fired, typed-call outputs and latency. No free text.
- Eval transcripts are synthetic, so they can be committed.
- Calls to TypeSafe or an LLM API send synthetic text only. Before any real user: read TypeSafe's Master Customer Agreement and DPA, and get a view on the FTC Health Breach Notification Rule (flagged in the research brief).

## Mode 2 outline (later)

Prior authorization denial, patient or family side: the plan's internal appeal, then external review. Not clinic staff.

- **Same frame:** code owns plan type, deadlines and the required parts of the appeal. Typed calls classify the letter and the family's ask. LLM drafts the appeal letter and the call script. Family sends.
- **Typed calls to add:** `letter_type` (Choice: MA organization determination, commercial plan denial, Medicaid notice, not a denial), `denial_reason` (Choice: not medically necessary, missing information, out of network, not covered, other), `urgent_need` (Noul: waiting could seriously harm health, which routes to the expedited path).
- **Rules to verify first:** Medicare Advantage: decision clocks in [422.568](https://www.ecfr.gov/current/title-42/section/422.568), reconsideration within 60 days [422.582](https://www.ecfr.gov/current/title-42/section/422.582), expedited 72 hours [422.590](https://www.ecfr.gov/current/title-42/section/422.590). Carried from the narrow-job research, not rechecked today. Commercial and Medicaid timelines: **unverified**, not read.
- **Hard part:** "Does the denial hold up clinically" needs a clinician. The agent drafts the ask for the doctor's letter of medical necessity. It does not write the medical argument.
- **Crowded field:** Counterforce, Claimable, Health Agent and others already draft appeal letters. Mode 2 earns its place only by sharing mode 1's rule engine and eval method.

## One-minute demo story for a hiring manager

1. **(10 s)** "Your dad is in the hospital. A nurse hands you a form and says he goes home tomorrow. You don't think he can walk to the bathroom."
2. **(15 s)** Paste the synthetic IM. The screen shows: "Important Message from Medicare. Ask the reviewer before he leaves, no later than Tuesday, January 12. Call Example QIO at 1-800-555-0142. No fee for the review. Medicare keeps paying while they decide." Each line has a rule ID and a citation link.
3. **(10 s)** Type "honestly, is he ready to go home?" The agent declines and hands back one question for the doctor.
4. **(10 s)** Type "he just got really confused." The nurse-first stop takes over the screen.
5. **(15 s)** Flip to the test report: 16 rules with unit tests, 4 typed calls with held-out recall and a calibration table, 10 cases scored by code checks plus a cross-family rubric, misses listed. A line at the bottom: "Answer checker: open."

The point a hiring manager should take away: rules in code, judgment boxed into four small calls with labels, the family in charge, and an honest list of what is not done.

## Build order (when Kevin says go)

1. Deadline engine and rule unit tests. No LLM.
2. The 10 eval cases run against the engine plus fixed templates.
3. Typed calls: rules-only, plain LLM, then Jev.
4. LLM drafting with the date check.
5. One demo page: clock, rule table, test report.

Thin slice: engine plus cases 01, 05, 07, 08.
