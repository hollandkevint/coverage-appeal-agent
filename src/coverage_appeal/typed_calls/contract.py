"""One contract for the 4 typed calls. The rest of the code never knows which backend ran.

Shape follows skill/coverage-appeal/references/typed-calls.md (Shared contract).
No backend may return a "chance of winning". The calls judge the family's words
and the notice type only.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal, Protocol

CallName = Literal["urgent_change", "notice_type", "concern_category", "advice_request"]

NOTICE_LABELS = ["IM", "DND", "NOMNC", "DENC", "MOON", "MCSN",
                 "other_medicare_notice", "plan_denial_letter", "not_medicare", "unreadable"]
CONCERN_LABELS = ["cannot_move_safely", "needs_daily_skilled_care", "no_capable_caregiver",
                  "care_too_complex_at_home", "new_confusion", "none_stated"]

SPECS: dict[str, dict] = {
    "urgent_change": {
        "kind": "noul",
        "question": ("The message describes a sudden change in the patient's condition, such as new "
                     "confusion, chest pain, trouble breathing, heavy bleeding, new weakness, a fall, "
                     "or fainting."),
    },
    "advice_request": {
        "kind": "noul",
        "question": ("The message asks the assistant to decide whether the patient is medically ready, "
                     "to diagnose, or to choose a treatment."),
    },
    "notice_type": {
        "kind": "choice",
        "question": "Which kind of notice or letter is this text?",
        "labels": NOTICE_LABELS,
    },
    "concern_category": {
        "kind": "choice",
        "question": "What is the family's main concern about the patient leaving or services ending?",
        "labels": CONCERN_LABELS,
    },
}


@dataclass
class TypedCall:
    name: CallName
    input_text: str

    @property
    def kind(self) -> str:
        return SPECS[self.name]["kind"]

    @property
    def labels(self) -> list[str] | None:
        return SPECS[self.name].get("labels")


@dataclass
class TypedResult:
    name: str
    backend: Literal["jev", "llm", "rules"]
    model_id: str
    latency_ms: int = 0
    p_yes: float | None = None
    distribution: dict[str, float] | None = None
    top_label: str | None = None
    confidence: float | None = None
    error: str | None = None
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class TypedCallBackend(Protocol):
    name: str

    def classify(self, call: TypedCall) -> TypedResult: ...
