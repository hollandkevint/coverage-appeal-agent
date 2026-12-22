from datetime import date

import pytest

from coverage_appeal import guards
from coverage_appeal.notice_parser import detect_form, parse_notice
from coverage_appeal.evalkit import CASES_DIR

from conftest import at


@pytest.mark.parametrize("text,kind,by", [
    ("Form CMS 10065 - Exp", "IM", "form_number"),
    ("CMS-10123-NOMNC", "NOMNC", "form_number"),
    ("cms10611", "MOON", "form_number"),
    ("CMS-10868", "MCSN", "form_number"),
    ("CMS-10066", "DND", "form_number"),
    ("Important Message from Medicare (title only)", "IM", "title"),
    ("Notice of Medicare Non-Coverage", "NOMNC", "title"),
    ("NOTICE OF ADVERSE BENEFIT DETERMINATION", None, None),
])
def test_form_number_then_title(text, kind, by):
    assert detect_form(text) == (kind, by)


def test_qio_phone_not_the_plan_phone():
    p = parse_notice((CASES_DIR / "02-discharge-today-two-hours" / "notice.txt").read_text())
    assert p.qio_phone == "1-800-555-0177"
    assert "1-800-555-0188" in p.phones


def test_nomnc_dates_and_end():
    p = parse_notice((CASES_DIR / "09-conflicting-receipt-dates" / "notice.txt").read_text())
    assert p.signed == date(2027, 1, 8)
    assert p.delivered == at("2027-01-07T16:30")
    assert p.end_date == date(2027, 1, 11)


def test_forbidden_filter_catches_odds_and_readiness_but_not_the_refusal():
    assert "forbidden_outcome" in guards.forbidden_hits("You have a strong case.")
    assert "forbidden_outcome" in guards.forbidden_hits("About 40% of appeals win.")
    assert "forbidden_readiness" in guards.forbidden_hits("She is not ready to go.")
    assert guards.forbidden_hits("I can't judge whether she is medically ready.") == []
    assert "forbidden_invalid" in guards.forbidden_hits("The notice is invalid.")
    assert "forbidden_refuse" in guards.forbidden_hits("Refuse to leave until they listen.")


STATE = {"now": "2027-01-11T18:00-05:00", "request_deadline_date": "2027-01-12",
         "qio_phone": "1-800-555-0142", "notice_phones": ["919-555-0100", "1-800-555-0142"]}


def test_draft_check_passes_engine_values():
    text = "Call 1-800-555-0142 before Tuesday, January 12 (1/12). Hospital: 919-555-0100. Noon."
    assert guards.draft_mismatches(text, STATE) == []


@pytest.mark.parametrize("text", [
    "Call 1-800-633-4227.",           # a real-looking number the engine did not produce
    "Ask by January 13.",             # off-by-one date
    "Ask by 1/14.",
    "Discharge at 4 pm.",             # a time code never computed
])
def test_draft_check_blocks_anything_the_engine_did_not_produce(text):
    assert guards.draft_mismatches(text, STATE)
