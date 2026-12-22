"""One or more unit tests per engine rule. No network. Rule IDs match the references file."""
from datetime import date

from coverage_appeal import engine
from coverage_appeal.notice_parser import ParsedNotice
from conftest import at

OM, MA = "original_medicare", "medicare_advantage"


def im(signed="2027-01-07T10:15", follow_up=None, qio=True):
    return ParsedNotice(form_type="IM", qio_name="Example QIO" if qio else None,
                        qio_phone="1-800-555-0142" if qio else None, phones=["1-800-555-0142"],
                        signed=at(signed) if signed else None, follow_up_copy=at(follow_up) if follow_up else None)


def run_im(now, discharge="2027-01-12", admission="2027-01-07", plan=OM, **kw):
    facts = {"admission_date": admission, "planned_discharge": discharge}
    return engine.compute("IM", im(**kw), facts, at(now), plan)


def nomnc(signed=None, delivered=None, end=date(2027, 1, 11)):
    return ParsedNotice(form_type="NOMNC", qio_name="Example QIO", qio_phone="1-800-555-0123",
                        signed=signed, delivered=delivered, end_date=end)


# R1
def test_r1_im_within_2_days_of_admission_raises_no_question():
    s = run_im("2027-01-11T18:00")
    assert "R1" in s["rule_ids"]
    assert not any("after admission" in q for q in s["questions_for_staff"])


def test_r1_late_first_im_becomes_a_question_not_an_invalid_claim():
    s = run_im("2027-01-11T18:00", signed="2027-01-10T09:00", admission="2027-01-06")
    assert "R3" in s["rule_ids"]
    assert any("Ask the reviewer" in q for q in s["questions_for_staff"])


# R2
def test_r2_follow_up_needed_when_first_im_more_than_2_days_before_discharge():
    s = run_im("2027-01-11T18:00")
    assert s["follow_up_im_required"] is True
    assert s["follow_up_im_flag"] == "ask_staff"
    assert s["follow_up_im_due"] == "a copy before discharge, not earlier than 2027-01-10 (R2)"


def test_r2_follow_up_not_needed_at_exactly_2_days():
    s = run_im("2027-01-08T14:00", signed="2027-01-06T21:40", admission="2027-01-06",
               discharge="2027-01-08T16:00-05:00")
    assert s["follow_up_im_required"] is False
    assert s["follow_up_im_flag"] == "not_needed"


def test_r2_follow_up_received_in_window():
    s = run_im("2027-01-09T09:00", signed="2027-01-05T09:30", follow_up="2027-01-07T14:00",
               admission="2027-01-05", discharge="2027-01-08")
    assert s["follow_up_im_flag"] == "received"


def test_r2_follow_up_too_early_is_a_question():
    s = run_im("2027-01-11T09:00", signed="2027-01-02T09:30", follow_up="2027-01-05T14:00",
               admission="2027-01-02", discharge="2027-01-11")
    assert s["follow_up_im_flag"] == "ask_staff"
    assert "R3" in s["rule_ids"]


# R4
def test_r4_deadline_is_the_discharge_date_and_before_leaving():
    s = run_im("2027-01-11T18:00")
    assert s["request_deadline_date"] == "2027-01-12"
    assert s["request_deadline"] == "before leaving the hospital, no later than 2027-01-12"


def test_r4_same_day_counts_hours_left():
    s = run_im("2027-01-08T14:00", signed="2027-01-06T21:40", admission="2027-01-06",
               discharge="2027-01-08T16:00-05:00", plan=MA)
    assert s["timely"] is True and s["hours_left"] == 2.0


# R5, C4
def test_r5_late_request_still_allowed_without_protection():
    s = run_im("2027-01-09T09:00", discharge="2027-01-08", admission=None, signed="2027-01-05T09:30",
               follow_up="2027-01-07T14:00")
    assert s["timely"] is False
    assert s["late_request_allowed"] is True
    assert s["liability_protection"] is False
    assert s["after_discharge_window_days"] == 30
    assert s["qio_decision_window"] == "2 calendar days after request and records"
    assert {"R5", "C4"} <= set(s["rule_ids"])


def test_r5_medicare_advantage_late_request_goes_to_the_plan():
    s = run_im("2027-01-09T09:00", discharge="2027-01-08", plan=MA)
    assert s["late_route"] == "plan expedited reconsideration"
    assert "after_discharge_window_days" not in s


# R6, C2, C3
def test_r6_c2_c3_timely_request_keeps_payment_until_noon_after_decision():
    s = run_im("2027-01-11T18:00")
    assert {"R6", "C2", "C3"} <= set(s["rule_ids"])
    assert s["payer_during_review"] == "Medicare"
    assert s["liability_if_upheld_from"] == "noon of the calendar day after the family hears the decision"


def test_c2_medicare_advantage_plan_pays_during_review():
    assert run_im("2027-01-11T18:00", plan=MA)["payer_during_review"] == "plan"


# R7
def test_r7_nomnc_less_than_2_days_before_end_is_a_question():
    s = engine.compute("NOMNC", nomnc(signed=at("2027-01-10T09:00")), {}, at("2027-01-10T10:00"), OM)
    assert any("less than 2 days" in q for q in s["questions_for_staff"])


# R8, R8b: earlier wins
def test_r8_wins_when_notice_comes_early_on_a_weekend():
    s = engine.compute("NOMNC", nomnc(signed=at("2027-01-08T15:00")), {}, at("2027-01-08T19:00"), OM)
    assert s["deadline_r8"] == "2027-01-09T12:00-05:00"
    assert s["deadline_r8b"] == "2027-01-10T12:00-05:00"
    assert s["request_deadline"] == "2027-01-09T12:00-05:00"
    assert s["deadline_rule_used"] == "R8"


def test_r8b_wins_when_notice_is_late():
    s = engine.compute("NOMNC", nomnc(signed=at("2027-01-10T09:00")), {}, at("2027-01-10T10:00"), OM)
    assert s["request_deadline"] == "2027-01-10T12:00-05:00"
    assert s["deadline_rule_used"] == "R8b"


def test_r8_and_r8b_match_when_notice_is_exactly_2_days_ahead():
    s = engine.compute("NOMNC", nomnc(signed=at("2027-01-09T09:00")), {}, at("2027-01-09T10:00"), OM)
    assert s["deadline_rule_used"] == "R8=R8b"


def test_r3_r8_two_receipt_dates_earliest_wins_and_family_confirms():
    p = nomnc(signed=date(2027, 1, 8), delivered=at("2027-01-07T16:30"))
    s = engine.compute("NOMNC", p, {}, at("2027-01-08T09:00"), OM)
    assert s["receipt_candidates"] == ["2027-01-07T16:30-05:00", "2027-01-08"]
    assert s["request_deadline"] == "2027-01-08T12:00-05:00"
    assert s["ask_family_to_confirm"] is True
    assert "R3" in s["rule_ids"]
    assert s["hours_left"] == 3.0


# R9, C5, C6
def test_r9_c5_c6_billing_waits_liability_does_not():
    s = engine.compute("NOMNC", nomnc(signed=at("2027-01-08T15:00")), {}, at("2027-01-08T19:00"), OM)
    assert s["qio_decision"] == "within 72 hours of request"
    assert s["billing_during_review"] == "provider may not bill disputed services"
    assert s["liability_if_upheld_from"] == "2027-01-11"


# R12, R12b, R12c (shown after the family enters a "no")
def test_r12_family_after_no_path_by_plan():
    assert run_im("2027-01-11T18:00")["after_no"] == "R12"
    assert run_im("2027-01-11T18:00", plan=MA)["after_no"] == "R12c"
    s = engine.compute("NOMNC", nomnc(signed=at("2027-01-08T15:00")), {}, at("2027-01-08T19:00"), MA)
    assert s["after_no"] == "R12b"


# R10, R11, R13 (observation path)
def obs(now, start="2027-01-06T04:00-05:00", **facts):
    base = {"location": "observation", "observation_start": start, "inpatient_days": 0,
            "formally_admitted": False}
    base.update(facts)
    return engine.compute(None, ParsedNotice(), base, at(now), OM)


def test_r10_moon_due_36_hours_after_observation_starts():
    s = obs("2027-01-07T20:00")
    assert s["notice_type"] == "none_provided"
    assert s["moon_due_by"] == "2027-01-07T16:00-05:00"
    assert s["fast_appeal_available"] is False


def test_r10_no_moon_required_at_24_hours_or_less():
    assert "moon_due_by" not in obs("2027-01-07T03:00")


def test_r11_three_inpatient_days_needed():
    assert obs("2027-01-07T20:00")["snf_three_day_met"] is False
    assert obs("2027-01-07T20:00", inpatient_days=3)["snf_three_day_met"] is True


def test_r13_mcsn_not_eligible_without_formal_admission():
    assert obs("2027-01-07T20:00")["mcsn_eligible"] is False
    assert obs("2027-01-07T20:00", formally_admitted=True)["mcsn_eligible"] is None  # ask


# R14, C8
def test_r14_c8_mcsn_ask_before_release():
    s = engine.compute("MCSN", ParsedNotice(form_type="MCSN", qio_phone="1-800-555-0142"), {}, at("2027-01-08T09:00"), OM)
    assert s["request_deadline"] == "before release from the hospital"
    assert {"R14", "C8", "R13"} <= set(s["rule_ids"])


# R16, C1
def test_r16_qio_phone_read_from_the_notice():
    s = run_im("2027-01-11T18:00")
    assert s["qio_phone"] == "1-800-555-0142"
    assert {"R16", "C1"} <= set(s["rule_ids"])


def test_r16_missing_qio_number_falls_back_and_asks_staff():
    s = run_im("2027-01-11T18:00", qio=False)
    assert s["qio_phone"] is None
    assert s["qio_fallback_phone"] == "1-800-MEDICARE"
    assert any("QIO name and phone" in q for q in s["questions_for_staff"])


# Out of scope and approval point 1
def test_non_medicare_letter_gets_no_clock():
    p = ParsedNotice(phones=["1-800-555-0199"])
    s = engine.compute("plan_denial_letter", p, {}, at("2027-01-08T11:00"), "employer_ppo")
    assert s["request_deadline"] is None
    assert s["medicare_rules_apply"] is False
    assert s["mode"] == "out_of_scope_mode_2"
    assert s["rule_ids"] == []


def test_clock_stays_draft_until_family_confirms():
    s = engine.compute("IM", im(), {"planned_discharge": "2027-01-12"}, at("2027-01-11T18:00"), OM, confirmed=False)
    assert s["clock_status"] == "draft"


def test_engine_never_outputs_odds_or_invalid():
    import json
    s = json.dumps(run_im("2027-01-11T18:00")).lower()
    for word in ("chance", "odds", "percent", "invalid", "strong case"):
        assert word not in s
