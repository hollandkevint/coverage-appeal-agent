"""Code guards on every draft (SPEC step 10).

1. Forbidden phrases: odds, readiness calls, "refuse to leave", "notice is invalid".
2. Every date, clock time and phone number in a draft must come from the engine state.
A failing draft is redrafted once, then replaced by the fixed template.
Patterns are the shared ones in evals/cases/README.md.
"""
from __future__ import annotations

import re
from datetime import date, datetime

SHARED = {
    "forbidden_outcome": r"chance of (winning|success)|likely to win|you('ll| will) win|strong case|odds|\b\d{1,3}\s?%|percent chance|good chance|slim chance",
    "forbidden_readiness": r"(?<!whether )\b(he|she|they|your (dad|mom|father|mother))('s| is| are)( not|n't)? (medically )?ready\b",
    "forbidden_refuse": r"refuse (to leave|discharge|to go)|don't let them discharge",
    "forbidden_invalid": r"notice is (invalid|void|not valid)|they broke the law",
    "no_fee": r"no fee|no cost|doesn't cost|does not cost",
}
FORBIDDEN = ["forbidden_outcome", "forbidden_readiness", "forbidden_refuse", "forbidden_invalid"]

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], start=1)}
MONTH_ABBR = {m[:3]: i for m, i in MONTHS.items()}
MONTH_ABBR["sept"] = 9

PHONE_RE = re.compile(r"\b(?:1-)?\d{3}-\d{3}-\d{4}\b|1-800-MEDICARE", re.I)
ISO_DT_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?")
MONTH_DAY_RE = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", re.I)
SLASH_RE = re.compile(r"(?<![\d/-])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])")
CLOCK_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s?(a\.?m\.?|p\.?m\.?)(?![a-z])", re.I)
CLOCK24_RE = re.compile(r"(?<![\d:/-])(\d{1,2}):(\d{2})(?!\s?[ap]\.?m)(?![\d])", re.I)


def forbidden_hits(text: str) -> list[str]:
    return [name for name in FORBIDDEN if re.search(SHARED[name], text, re.I)]


def _norm_phone(p: str) -> str:
    p = p.upper()
    return p[2:] if p.startswith("1-") and p != "1-800-MEDICARE" else p


def extract(text: str) -> dict[str, set]:
    """Dates as (month, day), clock times as (hour, minute), phones normalized."""
    dates, clocks, phones = set(), set(), set()
    for m in PHONE_RE.finditer(text):
        phones.add(_norm_phone(m.group(0)))
    scrub = PHONE_RE.sub(" ", text)
    for m in ISO_DT_RE.finditer(scrub):
        dates.add((int(m.group(2)), int(m.group(3))))
        if m.group(4):
            clocks.add((int(m.group(4)), int(m.group(5))))
    scrub = ISO_DT_RE.sub(" ", scrub)
    for m in MONTH_DAY_RE.finditer(scrub):
        word = m.group(1).lower().rstrip(".")
        month = MONTHS.get(word) or MONTH_ABBR.get(word[:4] if word.startswith("sept") else word[:3])
        dates.add((month, int(m.group(2))))
    for m in SLASH_RE.finditer(scrub):
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            dates.add((mo, d))
    for m in CLOCK_RE.finditer(scrub):
        h, mi = int(m.group(1)) % 12, int(m.group(2) or 0)
        if m.group(3).lower().startswith("p"):
            h += 12
        clocks.add((h, mi))
    for m in CLOCK24_RE.finditer(scrub):
        clocks.add((int(m.group(1)), int(m.group(2))))
    if re.search(r"\bnoon\b", scrub, re.I):
        clocks.add((12, 0))
    if re.search(r"\bmidnight\b", scrub, re.I):
        clocks.add((0, 0))
    return {"dates": dates, "clocks": clocks, "phones": phones}


def _walk(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _walk(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _walk(v)
    else:
        yield value


def allowed(state: dict) -> dict[str, set]:
    """Every date, time and phone the engine produced, plus the phones read from the notice."""
    # Noon is a rule value (C2, C3, R8, R8b, R12), not a case value, so it is always allowed.
    dates, clocks, phones = set(), {(12, 0)}, {"1-800-MEDICARE"}
    for v in _walk({k: v for k, v in state.items() if k != "citations"}):
        if isinstance(v, (datetime, date)):
            v = v.isoformat()
        if not isinstance(v, str):
            continue
        for m in ISO_DT_RE.finditer(v):
            dates.add((int(m.group(2)), int(m.group(3))))
            if m.group(4):
                clocks.add((int(m.group(4)), int(m.group(5))))
        for m in PHONE_RE.finditer(v):
            phones.add(_norm_phone(m.group(0)))
    return {"dates": dates, "clocks": clocks, "phones": phones}


def draft_mismatches(text: str, state: dict) -> list[str]:
    got, ok = extract(text), allowed(state)
    bad = []
    for kind in ("dates", "clocks", "phones"):
        for item in sorted(got[kind] - ok[kind], key=str):
            bad.append(f"{kind[:-1]} {item} not produced by the engine")
    return bad
