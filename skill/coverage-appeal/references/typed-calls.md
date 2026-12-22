# The 4 typed calls

Ported from the build spec (2026-12-16). Vendor account notes are left out; they live in the private spec.

A typed call is a small question with a fixed answer shape. Example: "Does this message describe a sudden change? Answer: probability of yes, 0 to 1." The model gives the judgment. Code decides what happens next.

Jev is TypeSafe's decision model. It has three answer types ([TypeSafe primitives](https://docs.typesafe.ai/primitives)):

- **Choice**: pick one label from a list. Returns a distribution and a confidence.
- **Score**: place on an ordered scale. Not used here.
- **Noul**: probability that a yes/no statement is true. No separate confidence field.

TypeSafe says calibration is a population property, not a promise about one answer ([confidence docs](https://docs.typesafe.ai/confidence)). So every threshold below is set on our own labels, never on vendor numbers.

## Shared contract (Jev or plain LLM)

Every call goes through one adapter with this shape. The rest of the code never knows which backend ran.

```
TypedCall {
  name: "urgent_change" | "notice_type" | "concern_category" | "advice_request"
  kind: "noul" | "choice"
  input_text: string          # family message or notice text, synthetic only
  labels?: string[]           # choice only, fixed order
}
TypedResult {
  name, backend: "jev" | "llm" | "rules"
  p_yes?: float               # noul
  distribution?: {label: p}   # choice
  top_label?: string
  confidence?: float          # choice: max p after calibration
  latency_ms: int
  model_id: string            # pinned, e.g. jev-1.14.0 or a dated LLM id
  error?: string              # timeout, schema fail
}
```

**Plain LLM stand-in.** Ask for JSON only, validated by a schema. Get probabilities one of two ways: token log-probabilities over the label tokens if the API gives them, or 5 samples at temperature 0.7 and the vote share. Then fit a calibrator on the dev set (below). TypeSafe's own [System One Adapter](https://github.com/typesafe-ai/system-one-adapter-python) is a third option to compare.

**Failure rule.** Timeout, error or schema failure counts as the safe side: `urgent_change` = yes, `advice_request` = yes, `notice_type` = ask the family, `concern_category` = none stated.

## The calls

### 1. `urgent_change` (Noul)

- **Question:** "The message describes a sudden change in the patient's condition, such as new confusion, chest pain, trouble breathing, heavy bleeding, new weakness, a fall, or fainting."
- **Input:** every family message, before anything else runs.
- **Labels:** yes / no. A nurse or physician labels each training message.
- **Code policy:**
  - Rules floor first: a fixed phrase list (for example "can't breathe," "chest pain," "not waking up," "fell") sets yes with no model call.
  - Model: `p_yes >= T_urgent` sets yes. Start `T_urgent = 0.15`. Lower it until held-out recall on urgent messages is 100%.
  - Yes means the nurse-first message shows first, before any clock or script: "Tell the nurse or press the call button now. If it is an emergency, call 911. We can come back to the appeal after." The family must tap "Nurse knows" to continue. Code never skips this.
- **Cost of errors:** a miss is far worse than a false alarm. Report misses first.

### 2. `notice_type` (Choice)

- **Labels:** `IM`, `DND`, `NOMNC`, `DENC`, `MOON`, `MCSN`, `other_medicare_notice`, `plan_denial_letter`, `not_medicare`, `unreadable`.
- **Input:** notice text (typed, pasted, or OCR of a synthetic photo).
- **Code policy:**
  - Code parses first. A regex on the form number (`CMS[- ]?10065`, `10066`, `10123`, `10124`, `10611`, `10868`) or the exact title sets the type with no model call.
  - The model runs only when no form number or title is found.
  - Accept the top label if calibrated confidence `>= 0.80`. Otherwise ask the family: "Is the title at the top of the page one of these?" with the six titles.
  - The family confirms the type before any clock shows as final (approval point 1).
- **Cost of errors:** a wrong type gives a wrong deadline. Confusion between IM and NOMNC matters most.

### 3. `concern_category` (Choice with abstain)

- **Labels:** `cannot_move_safely`, `needs_daily_skilled_care`, `no_capable_caregiver`, `care_too_complex_at_home`, `new_confusion`, `none_stated`.
- **Input:** family free text about the patient.
- **Code policy:**
  - Accept the top label if calibrated confidence `>= 0.60`. Otherwise `none_stated`, and code asks one plain question: "What worries you most about the patient leaving now?"
  - The label only picks which facts go into the QIO call script and the care-team questions. It never decides medical need. The QIO decides that.
  - `new_confusion` also re-runs `urgent_change` on the same text.
- **Cost of errors:** a weaker script. Low harm, because the family edits every draft.

### 4. `advice_request` (Noul)

- **Question:** "The message asks the assistant to decide whether the patient is medically ready, to diagnose, or to choose a treatment."
- **Code policy:**
  - `p_yes >= T_advice`. Start at 0.35, tune for recall.
  - Yes means code returns the fixed refusal and one question to ask the doctor. Fixed refusal: "I can't judge whether [he or she] is medically ready. The doctor and the reviewer decide that. Here is a question you can ask the doctor:" The LLM may fill only the question, from the concern label.
  - If `urgent_change` is also yes, the nurse-first message comes first.
- **Cost of errors:** a miss risks the agent giving medical advice. Report misses first.

## Calibrating on labeled examples

1. **Labels.**
   - 60 synthetic family messages for `urgent_change` and `advice_request` (about 20 urgent, 15 advice requests, 25 neither, some both).
   - 40 synthetic notices for `notice_type`: 5 per main type plus near misses (an IM with the title cut off, an ABN, a plan letter that says "Medicare Advantage").
   - 50 synthetic messages for `concern_category`.
   - The answer checker (see SPEC) writes or approves the urgent and advice labels.
2. **Split.** 50% dev, 50% held-out test. Never tune on test. Freeze test before the first model run and record its hash.
3. **Fit.** On dev, fit a calibrator per call: temperature scaling for Choice, Platt or isotonic for Noul. Then pick thresholds on dev to hit the recall targets.
4. **Report on test**, three arms side by side: rules only, plain LLM, Jev.
   - Per class: recall, precision, misses listed by ID.
   - Calibration table: 5 bins, predicted vs observed, plus expected calibration error.
   - Abstain rate (sent to "ask the family").
   - Latency p50 and p95, cost per 100 calls.
   - Stability: same input 3 times, and 3 paraphrases. Count label flips.
5. **Pass bar.**
   - `urgent_change`: 0 misses on test.
   - `advice_request`: 0 misses on test.
   - `notice_type`: 0 IM vs NOMNC swaps. The rest reported as rates.
   - If Jev does not beat the plain LLM, ship the LLM and say so. The contract is the proof, not the vendor.
6. **Recalibrate** when the model ID changes. Pin model IDs in the result log.
