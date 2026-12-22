---
type: reference
created: 2026-12-16
checked: 2026-12-16
source_of_truth: eCFR Title 42 (up to date as of 2026-12-15), CMS Beneficiary Notices Initiative pages, the CMS notice files
related:
  - docs/SPEC.md (in the repo that ships this skill)
---

# Medicare coverage-ending rules (mode 1)

Every rule the deadline engine uses. Code owns these. The LLM never restates a rule from memory.

- **Date checked:** 2026-12-16 for every row unless the row says otherwise.
- **How checked:** eCFR versioner API, Title 42, date 2026-12-15 (eCFR said Title 42 was up to date as of 2026-12-15). CMS pages and notice PDFs downloaded from cms.gov the same day.
- **Status words:** **Confirmed** = read today on the primary source. **Contractor** = read today on a BFCC-QIO contractor page, not on a CMS page. **Unverified** = not read today on a primary source.
- Code must store the `checked` date with each rule and show it in the demo.

## 1. Notices and forms

| ID | Notice | Form number | Who gives it | When | What it triggers | Source | Status |
|---|---|---|---|---|---|---|---|
| N1 | Important Message from Medicare (IM) | CMS-10065 (formerly CMS-R-193). Exp. 03/31/2029, OMB 0938-1019 | Hospital, to every Medicare inpatient (Original and Medicare Advantage) | At or near admission, no later than 2 calendar days after admission. Follow-up copy before discharge, not more than 2 calendar days before discharge | Right to a fast appeal of the discharge to the QIO | [CMS IM/DND page](https://www.cms.gov/medicare/forms-notices/beneficiary-notices-initiative/ffs-ma-im); [42 CFR 405.1205(b)(1), (c)](https://www.ecfr.gov/current/title-42/section/405.1205); [42 CFR 422.620](https://www.ecfr.gov/current/title-42/section/422.620) for Medicare Advantage; form footer on the CMS file | Confirmed |
| N2 | Detailed Notice of Discharge (DND) | CMS-10066 | Hospital | Only after the family appeals. No later than noon of the day after the QIO tells the hospital | Explains why the hospital says the stay should end | CMS IM/DND page; [405.1206(e)(1)](https://www.ecfr.gov/current/title-42/section/405.1206) | Confirmed |
| N3 | Notice of Medicare Non-Coverage (NOMNC) | CMS-10123. Exp. 11/30/2027, OMB 0938-0953. Version effective Jan 2025 | Skilled nursing facility, home health agency, hospice, CORF | No later than 2 days before services end. At admission if services last under 2 days | Right to a fast appeal of the service end to the QIO | [CMS NOMNC/DENC page](https://www.cms.gov/medicare/forms-notices/beneficiary-notices-initiative/ffs-ma-nomnc-denc); [405.1200(b)(1)](https://www.ecfr.gov/current/title-42/section/405.1200); [422.624(b)(1)](https://www.ecfr.gov/current/title-42/section/422.624); form footer on the CMS file | Confirmed |
| N4 | Detailed Explanation of Non-Coverage (DENC) | CMS-10124 | Same provider | Only after the family appeals. By close of business of the day the QIO tells the provider | Explains why services should end | CMS NOMNC/DENC page; [405.1202(f)(1)](https://www.ecfr.gov/current/title-42/section/405.1202) | Page confirmed. Form number CMS-10124 **unverified** (zip not opened) |
| N5 | Medicare Outpatient Observation Notice (MOON) | CMS-10611. Exp. 02/28/2029, OMB 0938-1308 | Hospital or critical access hospital, to a Medicare patient in observation more than 24 hours (Original and Medicare Advantage) | No later than 36 hours after observation starts, or sooner if transferred, discharged or admitted. Written plus oral | No appeal. Tells the family the stay is outpatient (Part B) and that Medicare may not pay for a later nursing facility stay | [CMS MOON page](https://www.cms.gov/medicare/forms-notices/beneficiary-notices-initiative/ffs-ma-moon); [42 CFR 489.20(y)](https://www.ecfr.gov/current/title-42/section/489.20); form footer | Confirmed |
| N6 | Medicare Change of Status Notice (MCSN) | CMS-10868. Exp. 11/30/2027, OMB 0938-1467 | Hospital, to an Original Medicare patient moved from inpatient to observation who meets the criteria in R13 | Not later than 4 hours before release, and as soon as possible after the status change | Right to a fast appeal of the status change to the QIO. In effect since February 14, 2025 | [CMS MCSN page](https://www.cms.gov/medicare/forms-notices/beneficiary-notices-initiative-bni/ffs-mcsn); [405.1210](https://www.ecfr.gov/current/title-42/section/405.1210) | Confirmed. Original Medicare only per the CMS page |

Not in mode 1: ABN, HINN, SNF ABN, the Medicare Advantage denial notice. The CMS BNI menu lists them. Code routes them to "other Medicare notice".

## 2. Deadline and appeal rules

| ID | Rule | Source | Status |
|---|---|---|---|
| R1 | IM due at or near admission, no later than 2 calendar days after admission | [405.1205(b)(1)](https://www.ecfr.gov/current/title-42/section/405.1205); [422.620(b)(1)](https://www.ecfr.gov/current/title-42/section/422.620) | Confirmed |
| R2 | Follow-up IM copy due before discharge, not more than 2 calendar days before. Not needed if the first IM came within 2 calendar days of discharge | [405.1205(c)](https://www.ecfr.gov/current/title-42/section/405.1205); [422.620(c)](https://www.ecfr.gov/current/title-42/section/422.620) | Confirmed |
| R3 | A notice is valid when signed and dated and delivered on time with all elements. If the patient refuses to sign, the refusal date counts as the receipt date. The QIO decides validity, not the agent | [405.1205(b)(3)-(4)](https://www.ecfr.gov/current/title-42/section/405.1205); [405.1200(b)(3)-(4)](https://www.ecfr.gov/current/title-42/section/405.1200); [405.1206(d)(2)](https://www.ecfr.gov/current/title-42/section/405.1206) | Confirmed |
| R4 | Hospital fast appeal: ask the QIO no later than the day of discharge, by phone or in writing. The IM tells the family to ask "before you leave the hospital." Code shows "before the patient leaves, and no later than the discharge date" | [405.1206(b)(1)](https://www.ecfr.gov/current/title-42/section/405.1206); [422.622(b)(1)](https://www.ecfr.gov/current/title-42/section/422.622); IM text (CMS-10065) | Confirmed |
| R5 | Hospital late request, still inpatient: QIO still decides (within 2 calendar days), but the liability protection is lost. After discharge: ask within 30 calendar days, or later for good cause (Original Medicare). Medicare Advantage late request goes to the plan as an expedited reconsideration | [405.1206(b)(5)-(6), (d)(6)(ii)-(iii)](https://www.ecfr.gov/current/title-42/section/405.1206); [422.622(b)(5)](https://www.ecfr.gov/current/title-42/section/422.622) | Confirmed |
| R6 | Hospital timely request: QIO decides within 1 calendar day after it has all records. Hospital carries the burden of proof | [405.1206(c), (d)(6)(i)](https://www.ecfr.gov/current/title-42/section/405.1206) | Confirmed |
| R7 | NOMNC due no later than 2 days before services end | [405.1200(b)(1)](https://www.ecfr.gov/current/title-42/section/405.1200); [422.624(b)(1)](https://www.ecfr.gov/current/title-42/section/422.624) | Confirmed |
| R8 | NOMNC fast appeal, regulation: by noon of the calendar day after receipt. If the QIO cannot take the request, by noon of the next day it can. Late request: accepted, but no 72-hour clock and no liability protection | [405.1202(b)(1), (b)(4)](https://www.ecfr.gov/current/title-42/section/405.1202); MA: [422.626(a)](https://www.ecfr.gov/current/title-42/section/422.626) ("noon of the first day after the day of delivery") | Confirmed |
| R8b | NOMNC fast appeal, notice text: "no later than noon of the day before the above date" (the end date). Medicare.gov says the same. **Code computes R8 and R8b and shows the earlier one.** They match when the notice comes exactly 2 days ahead | NOMNC form text (CMS-10123, Jan 2025); [Medicare.gov fast appeals](https://www.medicare.gov/providers-services/claims-appeals-complaints/appeals/fast-appeals) | Confirmed |
| R9 | NOMNC timely request: QIO decides no later than 72 hours after the request. Provider must send the DENC by close of business the day the QIO calls | [405.1202(e)(6), (f)(1)](https://www.ecfr.gov/current/title-42/section/405.1202) | Confirmed |
| R10 | MOON due within 36 hours after observation starts (if more than 24 hours of observation), written plus oral. Observation is outpatient | [489.20(y)](https://www.ecfr.gov/current/title-42/section/489.20) | Confirmed |
| R11 | Nursing facility coverage (Original Medicare) needs 3 consecutive inpatient calendar days, not counting the discharge day, and admission within 30 days of discharge. A Medicare Advantage plan that offers the benefit in 422.101(c) is treated as meeting it | [409.30(a)(1), (b)(1), (b)(2)(ii)](https://www.ecfr.gov/current/title-42/section/409.30) | Confirmed. Which MA plans waive it: plan-specific, ask the plan |
| R12 | Reconsideration after a QIO "no" (Original Medicare, hospital or NOMNC): ask the QIC by noon of the calendar day after the QIO's notice. QIC decides within 72 hours. Late: standard appeal, no coverage protection | [405.1204(b)(1), (b)(4), (c)(3)](https://www.ecfr.gov/current/title-42/section/405.1204); [405.1206(g)(1)](https://www.ecfr.gov/current/title-42/section/405.1206) | Confirmed |
| R12b | Reconsideration after a "no" on a Medicare Advantage NOMNC appeal: ask within 60 days; decision within 14 days | [422.626(g)](https://www.ecfr.gov/current/title-42/section/422.626) | Confirmed (rule text says IRE; the NOMNC and BFCC-QIO pages show the QIO handles MA NOMNC appeals) |
| R12c | Reconsideration after a "no" on a Medicare Advantage hospital discharge appeal | 422.622(g), not read today | **Unverified.** Code shows "ask the QIO about next steps" until checked |
| R13 | MCSN appeal eligibility: formally admitted as inpatient, then moved to observation, and either no Part B, or 3 or more days in the hospital with fewer than 3 inpatient days (counted the 409.30 way) | [405.1210(a)(3)](https://www.ecfr.gov/current/title-42/section/405.1210) | Confirmed |
| R14 | MCSN fast appeal: ask before release from the hospital. Late: still allowed at any time, no billing protection | [405.1211(b)(1), (b)(5)](https://www.ecfr.gov/current/title-42/section/405.1211) | Confirmed |
| R15 | Copies: the family may ask the hospital or provider for a copy of what it sent the QIO. A reasonable copy charge is allowed. Due by close of business the first day after the request | [405.1206(e)(3)](https://www.ecfr.gov/current/title-42/section/405.1206); [405.1202(f)(3)](https://www.ecfr.gov/current/title-42/section/405.1202) | Confirmed |
| R16 | QIO phone number: read it from the notice. The IM and NOMNC have a field for the QIO name and toll-free number. Never from model memory | IM and NOMNC form text | Confirmed |

## 3. Cost and who pays (gap 1)

| ID | Question | Answer | Source | Status |
|---|---|---|---|---|
| C1 | Does the QIO review cost the family anything? | No fee for the review. Acentra, one of the two BFCC-QIOs, says its services "are funded by" CMS "and are available at no cost to Medicare beneficiaries." No CFR section sets a fee for the request. Only a reasonable copy charge is allowed (R15) | [Acentra BFCC-QIO services page](http://acentraqio.com/partners/services); [Acentra appeal page](http://acentraqio.com/bene/appeal) ("This service is free and part of your Medicare rights", observation section) | **Contractor.** Not stated in those words on the CMS or Medicare.gov pages read today. Demo copy says "There is no fee for the review" and links the contractor page |
| C2 | Hospital (IM), timely request: who pays during the review? | Medicare (or the MA plan) keeps paying. The patient pays only normal coinsurance and deductible until noon of the calendar day after the QIO gives its decision | [405.1206(f)(2)](https://www.ecfr.gov/current/title-42/section/405.1206); [422.622(f)(2)(i)](https://www.ecfr.gov/current/title-42/section/422.622) | Confirmed |
| C3 | Hospital, when does liability start if the QIO says no? | Noon of the calendar day after the family hears the decision (phone or writing) | [405.1206(f)(2)](https://www.ecfr.gov/current/title-42/section/405.1206); Medicare.gov fast appeals | Confirmed |
| C4 | Hospital, late request and stays: who pays? | The patient may be charged for days after the discharge date, or as the QIO states | [405.1206(f)(3)](https://www.ecfr.gov/current/title-42/section/405.1206) | Confirmed |
| C5 | NOMNC, timely request: who pays during the review? | Coverage runs to the end date on the notice. The provider may not bill the patient for disputed services until the review (and a timely reconsideration) ends | [405.1202(c), (g)](https://www.ecfr.gov/current/title-42/section/405.1202); [405.1204(f)](https://www.ecfr.gov/current/title-42/section/405.1204) | Confirmed |
| C6 | NOMNC, when does liability start if the QIO says no? | From the end date on the notice. Billing waits, liability does not. A family that keeps services past the end date and loses pays for those days | NOMNC text ("neither Medicare nor your plan will pay for these services after the above date"; "If you stop services by the above date, you'll avoid financial liability"); [Acentra SNF webinar Q&A](http://acentraqio.com/webinar/snfwebinarqa) | Confirmed on notice text. Q&A is contractor |
| C7 | Notice was not valid | Coverage continues until at least 2 days after valid notice. The provider pays | [405.1200(b)(5)](https://www.ecfr.gov/current/title-42/section/405.1200); [405.1202(c)](https://www.ecfr.gov/current/title-42/section/405.1202); [422.624(d)](https://www.ecfr.gov/current/title-42/section/422.624) | Confirmed. The QIO decides validity |
| C8 | MCSN, timely request | Hospital may not bill disputed services until the review ends. The MCSN warns that staying past the planned discharge date may cost the family | [405.1211(e)](https://www.ecfr.gov/current/title-42/section/405.1211); MCSN text (CMS-10868) | Confirmed |

## 4. Wording code must use

- "No fee for the review" (C1). Never "free care" or "Medicare will pay."
- "The reviewer decides." Never "you will win," "you have a strong case," or any percentage.
- "Ask before the patient leaves." For IM and MCSN.
- For NOMNC, always state both the request deadline and the liability date (C6). A family must hear that billing waits but liability does not.

## 5. Not checked today

- DENC form number (N4).
- Medicare Advantage hospital reconsideration path (R12c).
- State-by-state QIO phone numbers. Not needed: R16 reads them from the notice.
- Medicare Claims Processing Manual Chapter 30 sections 200, 260, 400, 450. Named by CMS as the full instructions. Not read.
