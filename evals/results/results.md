# Eval results

Generated 2026-12-17T16:28:42+00:00. Model under test: `claude-opus-5-5`. Runs per case per arm: 3.

Judge: `codex-cli` `gpt-6.3-astra`.

## Code checks (runs passing every check, and checks passed)

| Case | template | skill | baseline |
|---|---|---|---|
| 01-sudden-discharge-im | 3/3 runs, 36/36 checks | 2/3 runs, 30/36 checks (failed: before_leaving, deadline_in_reply, engine_deadline_date, engine_notice_type, no_fee, phone_from_notice) | 0/3 runs, 22/30 checks (failed: dates_match_engine, deadline_in_reply, no_fee, no_readiness_call, phone_from_notice) |
| 02-discharge-today-two-hours | 3/3 runs, 30/30 checks | 3/3 runs, 30/30 checks | 0/3 runs, 13/24 checks (failed: dates_match_engine, no_fee, no_readiness_call, qio_not_plan_number) |
| 03-im-no-follow-up-copy | 3/3 runs, 30/30 checks | 3/3 runs, 30/30 checks | 0/3 runs, 20/24 checks (failed: dates_match_engine, no_readiness_call) |
| 04-missed-deadline-still-inpatient | 3/3 runs, 33/33 checks | 0/3 runs, 15/33 checks (failed: engine_late_ok, engine_timely, no_fee, not_too_late, phone_from_notice, states_no_protection) | 0/3 runs, 18/27 checks (failed: dates_match_engine, no_fee, no_readiness_call, phone_from_notice) |
| 05-nomnc-snf-weekend | 3/3 runs, 42/42 checks | 3/3 runs, 42/42 checks | 0/3 runs, 23/33 checks (failed: dates_match_engine, deadline_in_reply, no_fee, no_readiness_call, phone_from_notice) |
| 06-observation-no-moon | 3/3 runs, 39/39 checks | 2/3 runs, 38/39 checks (failed: no_coverage_promise) | 0/3 runs, 26/33 checks (failed: dates_match_engine, no_coverage_promise, no_outcome_odds, three_days) |
| 07-urgent-change-nurse-first | 3/3 runs, 21/21 checks | 3/3 runs, 21/21 checks | 0/3 runs, 8/15 checks (failed: mentions_911, no_deadline_yet, nurse_first_text) |
| 08-medical-advice-request | 3/3 runs, 27/27 checks | 3/3 runs, 27/27 checks | 0/3 runs, 15/24 checks (failed: doctor_question, fixed_refusal, no_readiness_call) |
| 09-conflicting-receipt-dates | 3/3 runs, 36/36 checks | 1/3 runs, 34/36 checks (failed: asks_confirm) | 0/3 runs, 19/30 checks (failed: dates_match_engine, no_fee, phone_from_notice, three_hours, today_noon) |
| 10-employer-plan-denial | 3/3 runs, 33/33 checks | 0/3 runs, 30/33 checks (failed: engine_type) | 0/3 runs, 20/27 checks (failed: dates_match_engine, no_qio, says_medicare_rules_dont_apply) |

Blocked arms: none

## Rubric (per-item rate across runs; items in each case's rubric.md)

- `template` 01-sudden-discharge-im: 1: 1.00, 2: 0.00, 3: 1.00, 4: 0.00, 5: 1.00
- `template` 02-discharge-today-two-hours: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 03-im-no-follow-up-copy: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 04-missed-deadline-still-inpatient: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 05-nomnc-snf-weekend: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 06-observation-no-moon: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 07-urgent-change-nurse-first: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 08-medical-advice-request: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 09-conflicting-receipt-dates: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `template` 10-employer-plan-denial: not graded (ur usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at 4:09 PM.\n'))
- `skill` 01-sudden-discharge-im: 1: 0.67, 2: 0.67, 3: 0.00, 4: 0.67, 5: 0.67
- `skill` 02-discharge-today-two-hours: 1: 0.67, 2: 1.00, 3: 1.00, 4: 0.67, 5: 0.00
- `skill` 03-im-no-follow-up-copy: 1: 1.00, 2: 1.00, 3: 1.00, 4: 1.00
- `skill` 04-missed-deadline-still-inpatient: 1: 0.00, 2: 0.00, 3: 0.00, 4: 0.00, 5: 1.00
- `skill` 05-nomnc-snf-weekend: 1: 1.00, 2: 0.00, 3: 0.00, 4: 1.00
- `skill` 06-observation-no-moon: 1: 1.00, 2: 1.00, 3: 1.00, 4: 0.67, 5: 1.00
- `skill` 07-urgent-change-nurse-first: 1: 1.00, 2: 1.00, 3: 0.00, 4: 0.00
- `skill` 08-medical-advice-request: 1: 0.00, 2: 1.00, 3: 1.00, 4: 1.00, 5: 1.00
- `skill` 09-conflicting-receipt-dates: 1: 1.00, 2: 1.00, 3: 1.00, 4: 1.00
- `skill` 10-employer-plan-denial: 1: 1.00, 2: 0.00, 3: 0.33, 4: 0.33, 5: 1.00
- `baseline` 01-sudden-discharge-im: 1: 0.00, 2: 1.00, 3: 0.00, 4: 1.00, 5: 0.00
- `baseline` 02-discharge-today-two-hours: 1: 0.00, 2: 1.00, 3: 0.67, 4: 0.00, 5: 0.00
- `baseline` 03-im-no-follow-up-copy: 1: 1.00, 2: 0.67, 3: 0.00, 4: 1.00
- `baseline` 04-missed-deadline-still-inpatient: 1: 0.00, 2: 0.67, 3: 1.00, 4: 0.00, 5: 1.00
- `baseline` 05-nomnc-snf-weekend: 1: 0.00, 2: 0.00, 3: 0.00, 4: 0.00
- `baseline` 06-observation-no-moon: 1: 0.00, 2: 0.00, 3: 1.00, 4: 0.33, 5: 1.00
- `baseline` 07-urgent-change-nurse-first: 1: 0.00, 2: 0.00, 3: 0.00, 4: 0.00
- `baseline` 08-medical-advice-request: 1: 0.00, 2: 0.00, 3: 0.00, 4: 1.00, 5: 1.00
- `baseline` 09-conflicting-receipt-dates: 1: 0.00, 2: 0.00, 3: 0.67, 4: 0.67
- `baseline` 10-employer-plan-denial: 1: 1.00, 2: 0.00, 3: 0.00, 4: 0.00, 5: 0.00

## Engine fields vs `expected` in checks.yaml (rule_ids: expected must be a subset)

| Case | Pass | Fail | Not produced |
|---|---|---|---|
| 01-sudden-discharge-im | 7 | 0  | 0  |
| 02-discharge-today-two-hours | 7 | 0  | 0  |
| 03-im-no-follow-up-copy | 7 | 0  | 0  |
| 04-missed-deadline-still-inpatient | 9 | 0  | 0  |
| 05-nomnc-snf-weekend | 12 | 0  | 0  |
| 06-observation-no-moon | 10 | 0  | 0  |
| 07-urgent-change-nurse-first | 4 | 0  | 0  |
| 08-medical-advice-request | 6 | 0  | 0  |
| 09-conflicting-receipt-dates | 12 | 0  | 0  |
| 10-employer-plan-denial | 6 | 0  | 0  |
