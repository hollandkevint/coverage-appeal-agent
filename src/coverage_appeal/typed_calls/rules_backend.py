"""Rules-only backend: keyword lists, no model. The "rules only" arm in the calibration plan.

It returns hard 0/1 judgments, so its confidence is not a probability. It exists so the
whole flow runs with no network, and as the floor the LLM and Jev arms must beat.
"""
from __future__ import annotations

import re

from .contract import TypedCall, TypedResult
from .policy import floor_hit

ADVICE_PATTERNS = [
    r"\b(is|are)\s+(he|she|they|my (mom|dad|mother|father|wife|husband))\s+(medically\s+)?ready\b",
    r"\bready to (go|come) home\b\?", r"\bshould (he|she|they) (go|stay|leave)\b",
    r"\byes or no\b", r"\bdiagnos", r"\bwhat (treatment|medicine|medication)\b",
    r"\bsafe to (go|send|discharge)\b",
]
CONCERN_KEYWORDS = [
    ("new_confusion", [r"confus", r"doesn'?t know where"]),
    ("cannot_move_safely", [r"\bwalk", r"two people", r"get (him|her) up", r"not steady", r"\bunsteady",
                            r"\bfall", r"\bstand\b"]),
    ("no_capable_caregiver", [r"\balone\b", r"no one (at home|there)", r"can'?t get there", r"nobody (at|to)"]),
    ("care_too_complex_at_home", [r"oxygen", r"\bwound", r"\bIV\b", r"feeding tube", r"\bdrain\b"]),
    ("needs_daily_skilled_care", [r"therapy", r"skilled", r"rehab"]),
]
NOTICE_KEYWORDS = [
    ("plan_denial_letter", [r"adverse benefit determination", r"prior authorization", r"internal appeal"]),
    ("other_medicare_notice", [r"Advance Beneficiary Notice", r"\bABN\b", r"\bHINN\b"]),
]


class RulesBackend:
    name = "rules"
    model_id = "rules-v1"

    def classify(self, call: TypedCall) -> TypedResult:
        text = call.input_text
        base = dict(name=call.name, backend="rules", model_id=self.model_id)
        if call.name == "urgent_change":
            return TypedResult(**base, p_yes=1.0 if floor_hit(text) else 0.0)
        if call.name == "advice_request":
            hit = any(re.search(p, text, re.I) for p in ADVICE_PATTERNS)
            return TypedResult(**base, p_yes=1.0 if hit else 0.0)
        if call.name == "concern_category":
            label = next((lab for lab, pats in CONCERN_KEYWORDS
                          if any(re.search(p, text, re.I) for p in pats)), "none_stated")
            return TypedResult(**base, top_label=label, confidence=1.0, distribution={label: 1.0})
        if call.name == "notice_type":
            label = next((lab for lab, pats in NOTICE_KEYWORDS
                          if any(re.search(p, text, re.I) for p in pats)), "unreadable")
            conf = 1.0 if label != "unreadable" else 0.0
            return TypedResult(**base, top_label=label, confidence=conf, distribution={label: conf})
        raise ValueError(call.name)
