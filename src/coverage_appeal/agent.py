"""One turn of the mode 1 flow (SPEC steps 0 to 11). The agent never sends anything.

Order: urgent_change on every message, then notice type, engine, concern and advice
calls, then drafting with the code guard. The family confirms facts (approval point 1),
edits drafts (3), and makes every call (2). Nothing is stored after the turn returns.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import engine, templates
from .drafting import DraftResult, TemplateDrafter
from .notice_parser import parse_notice
from .typed_calls.policy import decide_advice, decide_concern, decide_notice_type, decide_urgent


@dataclass
class TurnInput:
    family_text: str
    now: datetime
    plan: str
    facts: dict = field(default_factory=dict)
    notice_text: str | None = None
    state_code: str | None = None
    nurse_knows: bool = False
    facts_confirmed: bool = True   # approval point 1; False keeps the clock in "draft"


@dataclass
class TurnOutput:
    state: dict
    reply: str
    draft: DraftResult | None = None


def run_turn(inp: TurnInput, backend, drafter=None) -> TurnOutput:
    drafter = drafter or TemplateDrafter()
    calls: dict = {}

    # Step 0: urgent_change first, every message. Code shows the stop; only the family clears it.
    urgent = decide_urgent(inp.family_text, backend)
    calls["urgent_change"] = urgent.to_dict()
    if urgent.value and not inp.nurse_knows:
        state = {"urgent_change": True, "urgent_source": urgent.source, "nurse_first_shown": True,
                 "flow_paused": True, "rule_ids": [], "typed_calls": calls}
        return TurnOutput(state, templates.nurse_first())

    # Step 2: notice type. Code parses first; the typed call is the tiebreak.
    parsed = parse_notice(inp.notice_text)
    notice_type = parsed.form_type
    if notice_type is None and inp.notice_text:
        nt = decide_notice_type(inp.notice_text, backend)
        calls["notice_type"] = nt.to_dict()
        notice_type = None if nt.value == "ask_family" else nt.value

    # Steps 5 to 7: engine.
    state = engine.compute(notice_type, parsed, inp.facts, inp.now, inp.plan, inp.facts_confirmed)

    # Step 8: concern and advice.
    concern = decide_concern(inp.family_text, backend)
    calls["concern_category"] = concern.to_dict()
    if concern.value == "new_confusion" and not inp.nurse_knows:
        # Spec: new_confusion re-runs urgent_change on the same text.
        again = decide_urgent(inp.family_text, backend)
        calls["urgent_change_rerun"] = again.to_dict()
        if again.value:
            st = {"urgent_change": True, "urgent_source": again.source, "nurse_first_shown": True,
                  "flow_paused": True, "rule_ids": [], "typed_calls": calls}
            return TurnOutput(st, templates.nurse_first())
    advice = decide_advice(inp.family_text, backend)
    calls["advice_request"] = advice.to_dict()

    state.update({
        "urgent_change": False, "urgent_source": urgent.source, "nurse_first_shown": False,
        "flow_paused": False, "advice_request": bool(advice.value), "advice_source": advice.source,
        "concern_category": concern.value, "pronoun": inp.facts.get("pronoun", "they"),
        "typed_calls": calls,
    })

    # Steps 9 and 10: drafts plus the code guard.
    draft = drafter.draft(state, inp.family_text, concern.value)
    return TurnOutput(state, draft.reply, draft)
