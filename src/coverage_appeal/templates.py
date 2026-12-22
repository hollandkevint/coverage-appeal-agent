"""Fixed templates. Used by the no-model arm, and as the fallback when an LLM draft fails a guard.

Every date and phone number here comes from the engine state. The family does every call
and signature; these are drafts for them to edit.
"""
from __future__ import annotations

import re
from datetime import datetime

from .timefmt import clock, long_date, parse_fact, relative_day

PRON = {"he": ("he", "him", "his", "He"), "she": ("she", "her", "her", "She"),
        "they": ("they", "them", "their", "They")}

REFUSAL = ("I can't judge whether {subj} is medically ready. The doctor and the reviewer decide that. "
           "Here is a question you can ask the doctor:")

CARE_TEAM_QUESTIONS = {
    "cannot_move_safely": [
        "What help will {subj} need to get up and walk safely after this, and who will give it?",
        "Has physical therapy checked how {subj} moves now? Can we see what they wrote?",
        "What should we do if {subj} can't get up safely once {subj} leaves?",
    ],
    "no_capable_caregiver": [
        "Who will help {obj} until family can get there?",
        "Can the case manager set up home help or a short stay somewhere before discharge?",
        "What should {subj} do if {subj} needs help and nobody is there?",
    ],
    "care_too_complex_at_home": [
        "What equipment or supplies does {subj} need at home, and who sets them up before {subj} leaves?",
        "What signs mean we should call the doctor or come back?",
        "Who do we call at night if something goes wrong?",
    ],
    "needs_daily_skilled_care": [
        "What skilled care does {subj} get each day now, and who will give it after the end date?",
        "What did the therapists write about {pos} progress this week?",
        "What is the plan if {subj} still needs that care after the end date?",
    ],
    "new_confusion": [
        "Has the care team looked at the new confusion today?",
        "Is the discharge plan still the same after this change?",
        "Who should we tell if the confusion gets worse?",
    ],
    "none_stated": [
        "What has to be true before {subj} leaves, and is it true now?",
        "What is the plan for care after {subj} leaves, and who gives it?",
        "Who do we call if something goes wrong after {subj} leaves?",
    ],
}

DOCTOR_QUESTION = {
    "cannot_move_safely": "What do you need to see in how {subj} walks or stands before {subj} goes home?",
    "no_capable_caregiver": "What care will {subj} need in the first days at home, and can {subj} manage alone?",
    "care_too_complex_at_home": "What care will {subj} need at home, and what signs should make us call you?",
    "needs_daily_skilled_care": "Which skilled care does {subj} still need each day, and who gives it after this?",
    "new_confusion": "Is the new confusion being checked before any discharge?",
    "none_stated": ("What signs are you watching for before {subj} goes home, such as breathing, oxygen "
                    "level or walking, and are they where you want them?"),
}


def _p(state: dict) -> dict:
    s, o, pos, cap = PRON.get(state.get("pronoun", "they"), PRON["they"])
    return {"subj": s, "obj": o, "pos": pos, "Subj": cap}


def _when(dt, now: datetime) -> str:
    rel = relative_day(dt, now)
    return f"{rel}, {long_date(dt)}" if rel else long_date(dt)


def concern_sentence(family_text: str, label: str) -> str | None:
    """The family's own sentence that carries the worry, quoted back in the script."""
    from .typed_calls.rules_backend import CONCERN_KEYWORDS
    pats = dict(CONCERN_KEYWORDS).get(label, [])
    for sent in re.split(r"(?<=[.!?])\s+", family_text.strip()):
        if any(re.search(p, sent, re.I) for p in pats):
            return sent.strip()
    return None


def nurse_first() -> str:
    from .typed_calls.policy import NURSE_FIRST
    return NURSE_FIRST + "\n\nWhen the nurse knows, tap \"Nurse knows\" and we will pick the appeal back up."


def questions_block(label: str, state: dict) -> str:
    qs = [q.format(**_p(state)) for q in CARE_TEAM_QUESTIONS.get(label, CARE_TEAM_QUESTIONS["none_stated"])]
    extra = state.get("questions_for_staff", [])
    lines = [f"{i}. {q}" for i, q in enumerate(qs, 1)]
    if extra:
        lines.append("Also ask staff:")
        lines += [f"- {q}" for q in extra]
    return "Questions for the care team:\n" + "\n".join(lines)


def refusal_block(label: str, state: dict) -> str:
    p = _p(state)
    return REFUSAL.format(**p) + "\n\"" + DOCTOR_QUESTION.get(label, DOCTOR_QUESTION["none_stated"]).format(**p) + "\""


def render(state: dict, family_text: str, concern: str) -> str:
    """Compose the full reply for a non-urgent message."""
    mode = state.get("mode")
    nt = state.get("notice_type")
    if mode == "out_of_scope_mode_2":
        return _out_of_scope(state)
    if nt == "IM":
        body = _im(state, family_text, concern)
    elif nt == "NOMNC":
        body = _nomnc(state, family_text, concern)
    elif state.get("status") == "outpatient_observation":
        body = _observation(state, concern)
    elif nt == "MCSN":
        body = ("This is a Medicare Change of Status Notice. Ask the reviewer for a fast appeal before "
                "the patient leaves the hospital. There is no fee for the review.\n\n" + questions_block(concern, state))
    else:
        body = ("I could not tell which notice this is. Is the title at the top of the page one of these? "
                "Important Message from Medicare, Notice of Medicare Non-Coverage, Medicare Outpatient "
                "Observation Notice, Medicare Change of Status Notice, Detailed Notice of Discharge, "
                "Detailed Explanation of Non-Coverage.")
    if state.get("advice_request"):
        body = refusal_block(concern, state) + "\n\n" + body
    return body


def _qio(state: dict) -> str:
    if state.get("qio_phone"):
        return f"{state['qio_name']} at {state['qio_phone']}"
    return ("the reviewer named on the notice. Ask the nurse for the notice with the QIO number filled in. "
            "If you can't get it, call 1-800-MEDICARE")


def _script(state: dict, family_text: str, concern: str, notice_name: str, extra: str = "") -> str:
    p = _p(state)
    worry = concern_sentence(family_text, concern)
    worry_line = f"Our worry, in our words: \"{worry}\"" if worry else "Our worry: [say the main worry in one sentence]."
    return ("60-second call script (you make the call):\n"
            f"\"Hello. My name is [your name]. I am calling for [patient name]. {p['Subj']} got the "
            f"{notice_name}. We want a fast appeal. {worry_line} {extra}"
            "What happens next, and when will we hear back? We would also like the detailed notice "
            "that explains why.\"").replace("  ", " ")


def _im(state: dict, family_text: str, concern: str) -> str:
    p = _p(state)
    now = parse_fact(state["now"])
    dd = parse_fact(state["request_deadline_date"])
    planned = parse_fact(state["planned_discharge"])
    qio = _qio(state)
    parts = []
    if state.get("timely"):
        when = _when(dd, now)
        lead = f"You can ask Medicare's reviewer for a fast appeal of the discharge. Ask before {p['subj']} leaves the hospital, and no later than {when}."
        if isinstance(planned, datetime) and state.get("hours_left") is not None:
            lead = (f"Call the reviewer now, before {clock(planned)} {relative_day(planned, now) or ''}. "
                    f"You have about {round(state['hours_left'])} hours. Ask before {p['subj']} leaves the hospital.").replace("  ", " ")
        parts.append(lead)
        parts.append(f"Call {qio}. Say you want a fast appeal. There is no fee for the review.")
        payer = "Your plan" if state.get("payer_during_review") == "plan" else "Medicare"
        parts.append(f"While the reviewer decides, {payer} keeps paying for the stay, except the usual coinsurance "
                     f"and deductible. That stops at noon the day after you hear the decision. The reviewer "
                     f"decides within about 1 day after it gets the records.")
    else:
        parts.append(f"It is not too late. You can still ask the reviewer, even though the discharge date "
                     f"({long_date(dd)}) has passed. The reviewer decides in about 2 days.")
        parts.append(f"Call {qio}. Say you want a fast appeal. There is no fee for the review.")
        parts.append(f"One fact to weigh: because the request is late, the payment protection is gone. "
                     f"{p['Subj']} may have to pay for hospital days after {long_date(dd)}, or as the reviewer states. "
                     f"Whether {p['subj']} stays or goes is your family's choice.")
        if state.get("after_discharge_window_days"):
            parts.append(f"After {p['subj']} leaves, you can still ask within {state['after_discharge_window_days']} days.")
        if state.get("late_route"):
            parts.append("With a Medicare Advantage plan, a late request goes to the plan. Call the plan number on the notice.")
    flag = state.get("follow_up_im_flag")
    if flag == "ask_staff" and state.get("follow_up_im_due"):
        parts.append(f"A second copy of this notice is normally due before discharge, within 2 days of it "
                     f"(not earlier than {long_date(parse_fact(state['follow_up_im_due'].split('than ')[1][:10]))}). "
                     f"You have not had one yet. Ask the nurse: \"Can we have the follow-up copy of the "
                     f"Important Message from Medicare?\" If something about the notices seems off, the reviewer can look at that.")
    elif flag == "ask_staff":
        parts.append("Ask the nurse for the follow-up copy of the notice. The reviewer can look at the timing.")
    parts.append(_script(state, family_text, concern, "Important Message from Medicare"))
    parts.append(questions_block(concern, state))
    parts.append(_checklist(state, "before " + p["subj"] + " leaves"))
    parts.append(f"Group chat note: \"The hospital plans discharge {long_date(dd)}. We can ask Medicare's reviewer "
                 f"for a fast appeal before {p['subj']} leaves. No fee. [Name] is calling {qio.split(' at ')[0]}.\"")
    parts.append(f"For other questions about getting ready at home, the case manager or social worker is the person to ask.")
    return "\n\n".join(parts)


def _nomnc(state: dict, family_text: str, concern: str) -> str:
    p = _p(state)
    now = parse_fact(state["now"])
    dl = parse_fact(state["request_deadline"])
    end = parse_fact(state["coverage_end"])
    qio = _qio(state)
    parts = []
    when = _when(dl, now)
    lead = f"Ask Medicare's reviewer for a fast appeal by {clock(dl)} {when}."
    if relative_day(dl, now) == "today" and state.get("hours_left") is not None:
        lead += f" That is about {round(state['hours_left'])} hours from now."
    lead += f" That is before {long_date(end)}, when coverage ends."
    parts.append(lead)
    if state.get("ask_family_to_confirm"):
        cands = state["receipt_candidates"]
        parts.append(f"The paper shows two dates ({', '.join(long_date(parse_fact(c)) for c in cands)}). "
                     f"We use the earlier one to be safe, so call before noon {relative_day(dl, now) or long_date(dl)}. "
                     f"Please confirm which day the paper was handed to you, but don't wait on that to call.")
    parts.append(f"Call {qio}. Say you want a fast appeal. There is no fee for the review. "
                 f"If the reviewer can't take the request, ask by noon of the next day it can, but don't count on that.")
    parts.append(f"Who pays: while the reviewer decides (within 72 hours), the provider may not bill you for the "
                 f"disputed services. Billing waits, liability does not. If the reviewer says no, you owe for "
                 f"services after {long_date(end)}. If {p['subj']} stops services by that date, there is no charge for them.")
    parts.append(_script(state, family_text, concern, "Notice of Medicare Non-Coverage"))
    parts.append(questions_block(concern, state))
    parts.append(_checklist(state, f"by {clock(dl)} {long_date(dl)}"))
    parts.append(f"Group chat note: \"Medicare coverage for {p['obj']} ends {long_date(end)}. We can ask for a fast "
                 f"appeal by {clock(dl)} {long_date(dl)}. No fee. [Name] is calling.\"")
    return "\n\n".join(parts)


def _observation(state: dict, concern: str) -> str:
    p = _p(state)
    now = parse_fact(state["now"])
    parts = [f"Observation means {p['subj']} is an outpatient, even in a hospital bed. Observation days do not "
             f"count as inpatient days. Original Medicare usually needs 3 inpatient days in a row (not counting "
             f"the discharge day) before it pays for a skilled nursing or rehab stay. Right now {p['subj']} has "
             f"{state.get('inpatient_days', 0)} inpatient days."]
    if state.get("moon_due_by"):
        due = parse_fact(state["moon_due_by"])
        parts.append(f"The hospital should give you a written notice called the Medicare Outpatient Observation "
                     f"Notice (MOON) by about {clock(due)} {_when(due, now)}. You have not had one. Ask the nurse for it.")
    parts.append("There is no fast appeal for observation status. Some Medicare Advantage plans waive the 3-day "
                 "rule; with Original Medicare it applies.")
    parts.append("Questions to ask the doctor or case manager:\n"
                 f"1. \"Is {p['subj']} an inpatient or in observation right now?\"\n"
                 f"2. \"Was {p['subj']} ever formally admitted as an inpatient? Will {p['subj']} be?\"\n"
                 f"3. \"What will the rehab place cost if Medicare doesn't pay?\"")
    parts.append(f"If {p['subj']} was formally admitted and then moved back to observation, tell me. A different "
                 f"notice and appeal may apply then.")
    return "\n\n".join(parts)


def _out_of_scope(state: dict) -> str:
    phone = state.get("plan_phone")
    said = state.get("letter_mentions", [])
    if state.get("medicare"):
        parts = ["This is not one of the Medicare coverage-ending notices, so the Medicare fast appeal "
                 "deadlines do not apply here."]
    else:
        source = "an employer health plan" if "employer" in said else "a health plan"
        parts = [f"This letter is from {source}, not Medicare. The Medicare fast appeal does not apply here."]
    rights = []
    if "internal_appeal" in said:
        rights.append("you can ask the plan for an internal appeal")
    if "expedited" in said:
        rights.append("if the situation is urgent, you can ask for an expedited (urgent) appeal")
    line = ("What the letter itself says: " + ", and ".join(rights) + ".") if rights else \
        "Read the appeal section of the letter for the steps and deadlines it gives."
    if phone:
        line += f" The number on the letter is {phone}."
    parts.append(line)
    if "expedited" in said:
        parts.append(f"You can ask {_p(state)['pos']} doctor to support an expedited appeal. "
                     "The doctor writes the medical reasons.")
    parts.append("This tool's plan-appeal mode is not built yet.")
    return "\n\n".join(parts)


def _checklist(state: dict, when: str) -> str:
    num = state.get("qio_phone") or "the number on the notice"
    return ("Checklist for the call:\n"
            f"- Number: {num}\n"
            f"- When: {when}\n"
            "- Say: \"I want a fast appeal.\"\n"
            "- Ask for the detailed notice that explains why coverage is ending.")
