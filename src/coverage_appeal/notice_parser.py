"""Read a pasted notice: form number, title, QIO name and phone, dates.

Code reads the notice first. The `notice_type` typed call runs only when no form
number or title is found (SPEC step 2).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")

FORM_NUMBERS = [
    (r"CMS[- ]?10065", "IM"),
    (r"CMS[- ]?10066", "DND"),
    (r"CMS[- ]?10123", "NOMNC"),
    (r"CMS[- ]?10124", "DENC"),
    (r"CMS[- ]?10611", "MOON"),
    (r"CMS[- ]?10868", "MCSN"),
]
TITLES = [
    ("Important Message from Medicare", "IM"),
    ("Detailed Notice of Discharge", "DND"),
    ("Notice of Medicare Non-Coverage", "NOMNC"),
    ("Detailed Explanation of Non-Coverage", "DENC"),
    ("Medicare Outpatient Observation Notice", "MOON"),
    ("Medicare Change of Status Notice", "MCSN"),
]

PHONE_RE = re.compile(r"\b(?:1-)?\d{3}-\d{3}-\d{4}\b")
QIO_RE = re.compile(
    r"(?:Organization|QIO)\s+at:?\s*(?P<name>[A-Z][^,\n]*?),\s*(?P<phone>1-\d{3}-\d{3}-\d{4})"
)
DT_RE = r"\d{2}/\d{2}/\d{4}(?:\s+\d{1,2}:\d{2}(?:\s?[AP]M)?)?"


@dataclass
class ParsedNotice:
    form_type: str | None = None       # set when a form number or title was found
    found_by: str | None = None        # "form_number" | "title" | None
    qio_name: str | None = None
    qio_phone: str | None = None
    phones: list[str] = field(default_factory=list)
    patient_name: str | None = None
    provider_name: str | None = None
    signed: datetime | date | None = None
    delivered: datetime | date | None = None
    follow_up_copy: datetime | date | None = None
    end_date: date | None = None
    mentions: list[str] = field(default_factory=list)  # appeal words printed on a non-CMS letter


def parse_dt(text: str) -> datetime | date:
    text = text.strip()
    for fmt in ("%m/%d/%Y %I:%M %p", "%m/%d/%Y %I:%M%p", "%m/%d/%Y %H:%M"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=TZ)
        except ValueError:
            pass
    return datetime.strptime(text, "%m/%d/%Y").date()


def detect_form(text: str) -> tuple[str | None, str | None]:
    for pattern, kind in FORM_NUMBERS:
        if re.search(pattern, text, re.I):
            return kind, "form_number"
    for title, kind in TITLES:
        if title.lower() in text.lower():
            return kind, "title"
    return None, None


def parse_notice(text: str | None) -> ParsedNotice:
    p = ParsedNotice()
    if not text:
        return p
    p.form_type, p.found_by = detect_form(text)
    m = QIO_RE.search(text)
    if m:
        p.qio_name, p.qio_phone = m.group("name").strip(), m.group("phone")
    p.phones = list(dict.fromkeys(PHONE_RE.findall(text)))
    if m := re.search(r"Patient name:\s*([A-Z][\w.]*(?: [A-Z][\w.]*)*)", text):
        p.patient_name = m.group(1).strip()
    if m := re.search(r"Hospital name:\s*(.+)", text):
        p.provider_name = m.group(1).strip()
    elif text.strip():
        p.provider_name = text.strip().splitlines()[0].strip()
    if m := re.search(rf"Signature of [Pp]atient or [Rr]epresentative:.*?Date(?:/Time)?:\s*({DT_RE})", text):
        p.signed = parse_dt(m.group(1))
    if m := re.search(rf"Delivered by:.*?\bon\s+({DT_RE})", text):
        p.delivered = parse_dt(m.group(1))
    if m := re.search(rf"Follow-up copy given:\s*({DT_RE})", text):
        p.follow_up_copy = parse_dt(m.group(1))
    for word, pat in (("internal_appeal", r"internal appeal"), ("expedited", r"expedited"),
                      ("employer", r"employer")):
        if re.search(pat, text, re.I):
            p.mentions.append(word)
    if m := re.search(r"Will End on ([A-Z][a-z]+ \d{1,2}, \d{4})", text):
        p.end_date = datetime.strptime(m.group(1), "%B %d, %Y").date()
    return p
