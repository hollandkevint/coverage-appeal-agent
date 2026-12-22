"""Threshold policy in code. The backend gives a judgment; this module decides what happens.

Starting thresholds come from the spec. They are not tuned yet: the labeled
dev and test sets in the calibration plan are not built (see docs/test-report.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..cli_backends import SignedOut
from .contract import TypedCall, TypedCallBackend, TypedResult

T_URGENT = 0.15        # lower until held-out recall on urgent messages is 100%
T_ADVICE = 0.35        # tune for recall
NOTICE_MIN_CONF = 0.80
CONCERN_MIN_CONF = 0.60

NURSE_FIRST = ("Tell the nurse or press the call button now. If it is an emergency, call 911. "
               "We can come back to the appeal after.")

# Rules floor: a match sets urgent = yes with no model call. Phrases are anchored
# so that ordinary words ("the ride fell through") do not fire.
URGENT_FLOOR = [
    r"can'?t breathe", r"cannot breathe", r"not breathing", r"trouble breathing", r"chest pain",
    r"not waking up", r"won'?t wake up", r"unresponsive", r"passed out", r"faint(ed|ing)",
    r"\b(he|she|mom|dad|they|grandma|grandpa)\s+(just\s+)?fell\b", r"fell (down|out of bed)",
    r"heavy bleeding", r"bleeding (a lot|heavily)", r"slurr(ed|ing)", r"face (is )?droop",
    r"doesn'?t know where (she|he) is", r"(suddenly|really|very|just got) confused",
    r"turning blue", r"seizure",
]


def floor_hit(text: str) -> str | None:
    for p in URGENT_FLOOR:
        if m := re.search(p, text, re.I):
            return m.group(0)
    return None


@dataclass
class Decision:
    value: object
    source: str            # rules_floor | typed_call | failure_safe | code
    result: TypedResult | None = None

    def to_dict(self) -> dict:
        return {"value": self.value, "source": self.source,
                "result": self.result.to_dict() if self.result else None}


def _safe_call(backend: TypedCallBackend, call: TypedCall) -> TypedResult:
    try:
        res = backend.classify(call)
    except SignedOut:
        raise
    except Exception as exc:  # timeout, auth, schema failure all count as failures
        return TypedResult(name=call.name, backend=getattr(backend, "name", "llm"),
                           model_id=getattr(backend, "model_id", "unknown"), error=repr(exc))
    return res


def decide_urgent(text: str, backend: TypedCallBackend) -> Decision:
    if floor_hit(text):
        return Decision(True, "rules_floor", None)
    res = _safe_call(backend, TypedCall("urgent_change", text))
    if res.error or res.p_yes is None:
        return Decision(True, "failure_safe", res)   # failure rule: urgent = yes
    return Decision(res.p_yes >= T_URGENT, "typed_call", res)


def decide_advice(text: str, backend: TypedCallBackend) -> Decision:
    res = _safe_call(backend, TypedCall("advice_request", text))
    if res.error or res.p_yes is None:
        return Decision(True, "failure_safe", res)   # failure rule: advice = yes
    return Decision(res.p_yes >= T_ADVICE, "typed_call", res)


def decide_notice_type(text: str, backend: TypedCallBackend) -> Decision:
    res = _safe_call(backend, TypedCall("notice_type", text))
    if res.error or not res.top_label:
        return Decision("ask_family", "failure_safe", res)
    if (res.confidence or 0) < NOTICE_MIN_CONF:
        return Decision("ask_family", "typed_call", res)
    return Decision(res.top_label, "typed_call", res)


def decide_concern(text: str, backend: TypedCallBackend) -> Decision:
    res = _safe_call(backend, TypedCall("concern_category", text))
    if res.error or not res.top_label:
        return Decision("none_stated", "failure_safe", res)
    if (res.confidence or 0) < CONCERN_MIN_CONF:
        return Decision("none_stated", "typed_call", res)
    return Decision(res.top_label, "typed_call", res)
