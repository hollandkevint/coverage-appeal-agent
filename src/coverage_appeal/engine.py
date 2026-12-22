"""Deadline engine. Code owns every date, deadline, phone number and payment rule.

Input: the notice type (from the form number, title, or the `notice_type` typed call),
the parsed notice, and the facts the family confirmed. Output: a flat dict of fields.
Every rule that fires is listed in `rule_ids` and cited in `citations`.
The engine never says a notice is invalid. It turns timing gaps into questions (R3).
"""
from __future__ import annotations

from datetime import datetime, timedelta

from .notice_parser import ParsedNotice
from .rules import RULES, citation
from .timefmt import day_of, iso, noon, parse_fact, plus_days

FAST_APPEAL_TYPES = {"IM", "NOMNC", "MCSN"}
OUT_OF_SCOPE = {"plan_denial_letter", "not_medicare", "other_medicare_notice"}
MEDICARE_PLANS = {"original_medicare", "medicare_advantage"}

QIO_FALLBACK = "1-800-MEDICARE"  # printed in the notice footer; R16 fallback only


class Fired(list):
    def add(self, *ids: str) -> None:
        for i in ids:
            assert i in RULES, i
            if i not in self:
                self.append(i)


def compute(notice_type: str | None, parsed: ParsedNotice, facts: dict, now: datetime,
            plan: str, confirmed: bool = True) -> dict:
    fired = Fired()
    out: dict = {
        "notice_type": notice_type,
        "plan": plan,
        "now": iso(now),
        "clock_status": "final" if confirmed else "draft",  # approval point 1
        "qio_name": parsed.qio_name,
        "qio_phone": parsed.qio_phone,
        "notice_phones": parsed.phones,
        "questions_for_staff": [],
        "request_deadline": None,
        "medicare_rules_apply": plan in MEDICARE_PLANS and notice_type not in OUT_OF_SCOPE,
    }
    location = facts.get("location")

    if notice_type in OUT_OF_SCOPE or plan not in MEDICARE_PLANS:
        _out_of_scope(out, parsed, plan)
    elif notice_type == "IM":
        _im(out, fired, parsed, facts, now, plan)
    elif notice_type == "NOMNC":
        _nomnc(out, fired, parsed, facts, now, plan)
    elif notice_type == "MCSN":
        _mcsn(out, fired, parsed, now, plan)
    elif notice_type == "MOON" or location == "observation":
        if notice_type is None:
            out["notice_type"] = "none_provided"
        _observation(out, fired, facts, now, notice_type == "MOON")
    elif notice_type in {"DND", "DENC"}:
        fired.add("N2" if notice_type == "DND" else "N4")
        out["mode"] = "appeal_already_requested"
    else:
        out["mode"] = "ask_family_for_title"

    if notice_type in FAST_APPEAL_TYPES and out.get("medicare_rules_apply"):
        fired.add("R16", "C1")
        if not parsed.qio_phone:
            out["qio_phone_missing"] = True
            out["questions_for_staff"].append(
                "Can we have the notice with the QIO name and phone number filled in?")
            out["qio_fallback_phone"] = QIO_FALLBACK
    out["rule_ids"] = list(fired)
    out["citations"] = [citation(r) for r in fired]
    return out


def _out_of_scope(out: dict, parsed: ParsedNotice, plan: str) -> None:
    out["medicare"] = plan in MEDICARE_PLANS
    out["medicare_rules_apply"] = False
    out["request_deadline"] = None
    out["mode"] = "out_of_scope_mode_2"
    out["plan_phone"] = parsed.phones[0] if parsed.phones else None
    out["letter_mentions"] = parsed.mentions


def _im(out, fired, parsed, facts, now, plan) -> None:
    fired.add("N1", "R2", "R4")
    admission = parse_fact(facts.get("admission_date"))
    discharge = parse_fact(facts.get("planned_discharge"))
    first_im = parsed.signed
    out["planned_discharge"] = iso(discharge)
    out["admission_date"] = iso(admission)
    out["im_signed"] = iso(first_im)
    if discharge is None:
        out["mode"] = "ask_family_for_discharge_date"
        return
    dd = day_of(discharge)
    out["request_deadline"] = f"before leaving the hospital, no later than {iso(dd)}"
    out["request_deadline_date"] = iso(dd)

    # R1: first IM within 2 calendar days of admission.
    if admission and first_im:
        fired.add("R1")
        if (day_of(first_im) - day_of(admission)).days > 2:
            fired.add("R3")
            out["questions_for_staff"].append(
                "The first notice was signed more than 2 days after admission. Ask the reviewer about this.")

    # R2: follow-up copy.
    received = parsed.follow_up_copy
    required = first_im is not None and (dd - day_of(first_im)).days > 2
    out["follow_up_im_required"] = required
    out["follow_up_im_received"] = received is not None
    if not required:
        out["follow_up_im_flag"] = "not_needed"
    elif received is None:
        fired.add("R3")
        out["follow_up_im_flag"] = "ask_staff"
        out["follow_up_im_due"] = f"a copy before discharge, not earlier than {iso(plus_days(dd, -2))} (R2)"
        out["questions_for_staff"].append(
            "Can we have the follow-up copy of the Important Message from Medicare?")
    else:
        out["follow_up_im_received_at"] = iso(received)
        if day_of(received) < plus_days(dd, -2):
            fired.add("R3")
            out["follow_up_im_flag"] = "ask_staff"
            out["questions_for_staff"].append(
                "The follow-up copy came more than 2 days before discharge. Ask the reviewer about this.")
        else:
            out["follow_up_im_flag"] = "received"

    # R4 / R5: timely or late.
    timely = now.date() <= dd
    out["timely"] = timely
    if isinstance(discharge, datetime) and now < discharge:
        out["hours_left"] = round((discharge - now).total_seconds() / 3600, 1)
    if timely:
        fired.add("R6", "C2", "C3")
        out["qio_decision"] = "within 1 calendar day after the QIO has the records"
        out["payer_during_review"] = "plan" if plan == "medicare_advantage" else "Medicare"
        out["liability_protection"] = True
        out["liability_if_upheld_from"] = "noon of the calendar day after the family hears the decision"
    else:
        fired.add("R5", "C4")
        out["late_request_allowed"] = True
        out["liability_protection"] = False
        out["qio_decision_window"] = "2 calendar days after request and records"
        out["liability_if_upheld_from"] = f"days after {iso(dd)}, or as the QIO states"
        if plan == "original_medicare":
            out["after_discharge_window_days"] = 30
        else:
            out["late_route"] = "plan expedited reconsideration"
    out["after_no"] = "R12" if plan == "original_medicare" else "R12c"


def _nomnc(out, fired, parsed, facts, now, plan) -> None:
    fired.add("N3", "R7", "R8", "R8b", "R9", "C5", "C6")
    end = parsed.end_date or parse_fact(facts.get("coverage_end"))
    candidates = [c for c in (parsed.delivered, parsed.signed) if c is not None]
    # Keep one candidate per calendar day; prefer the one with a time.
    by_day: dict = {}
    for c in candidates:
        d = day_of(c)
        if d not in by_day or (isinstance(c, datetime) and not isinstance(by_day[d], datetime)):
            by_day[d] = c
    receipts = [by_day[d] for d in sorted(by_day)]
    out["coverage_end"] = iso(end)
    out["receipt_candidates"] = [iso(r) for r in receipts]
    out["ask_family_to_confirm"] = len(receipts) > 1
    if len(receipts) == 1:
        out["received"] = iso(receipts[0])
    if len(receipts) > 1:
        fired.add("R3")
    if not receipts or end is None:
        out["mode"] = "ask_family_for_dates"
        return

    r8 = [noon(plus_days(day_of(r), 1)) for r in receipts]
    r8b = noon(plus_days(end, -1))
    out["deadline_r8_candidates"] = [iso(d) for d in r8]
    if len(r8) == 1:
        out["deadline_r8"] = iso(r8[0])
    out["deadline_r8b"] = iso(r8b)
    deadline = min(r8 + [r8b])
    out["request_deadline"] = iso(deadline)
    out["deadline_rule_used"] = "R8" if min(r8) < r8b else ("R8b" if r8b < min(r8) else "R8=R8b")
    out["timely"] = now < deadline
    if now < deadline:
        out["hours_left"] = round((deadline - now).total_seconds() / 3600, 1)
    out["qio_decision"] = "within 72 hours of request"
    out["billing_during_review"] = "provider may not bill disputed services"
    out["liability_if_upheld_from"] = iso(end)
    if (end - day_of(receipts[0])).days < 2:
        out["questions_for_staff"].append(
            "The notice came less than 2 days before services end. Ask the reviewer about this.")
    out["after_no"] = "R12" if plan == "original_medicare" else "R12b"


def _mcsn(out, fired, parsed, now, plan) -> None:
    fired.add("N6", "R13", "R14", "C8")
    out["request_deadline"] = "before release from the hospital"
    if plan != "original_medicare":
        out["questions_for_staff"].append(
            "The MCSN is for Original Medicare. Ask the hospital which notice applies to this plan.")


def _observation(out, fired, facts, now, moon_given: bool) -> None:
    fired.add("N5", "R10", "R11", "R13")
    out["status"] = "outpatient_observation"
    start = parse_fact(facts.get("observation_start"))
    out["observation_start"] = iso(start)
    out["moon_received"] = bool(moon_given or facts.get("moon_received"))
    if isinstance(start, datetime):
        hours = (now - start).total_seconds() / 3600
        out["hours_in_observation"] = round(hours, 1)
        if hours > 24:
            out["moon_due_by"] = iso(start + timedelta(hours=36))
            if not out["moon_received"]:
                out["questions_for_staff"].append(
                    "Can we have the Medicare Outpatient Observation Notice (MOON)?")
    days = facts.get("inpatient_days")
    out["inpatient_days"] = days
    out["snf_three_day_met"] = None if days is None else days >= 3
    out["fast_appeal_available"] = False
    admitted = facts.get("formally_admitted")
    out["mcsn_eligible"] = False if admitted is False else None  # None = ask (R13)
