"""Date and time helpers. One time zone per session; every eval case uses America/New_York."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from .notice_parser import TZ


def iso(value: datetime | date | None) -> str | None:
    """ISO text with minutes and a colon offset: 2027-01-09T12:00-05:00, or 2027-01-09 for a date."""
    if value is None:
        return None
    if isinstance(value, datetime):
        s = value.strftime("%Y-%m-%dT%H:%M%z")
        return s[:-2] + ":" + s[-2:]
    return value.isoformat()


def parse_fact(value) -> datetime | date | None:
    """Facts arrive as 'YYYY-MM-DD' or 'YYYY-MM-DDTHH:MM-05:00'."""
    if value in (None, ""):
        return None
    if isinstance(value, (datetime, date)):
        return value
    s = str(value)
    if "T" in s:
        return datetime.fromisoformat(s).astimezone(TZ)
    return date.fromisoformat(s)


def day_of(value: datetime | date) -> date:
    return value.date() if isinstance(value, datetime) else value


def noon(d: date) -> datetime:
    return datetime.combine(d, time(12, 0), tzinfo=TZ)


def plus_days(d: date, n: int) -> date:
    return d + timedelta(days=n)


def long_date(value: datetime | date) -> str:
    """'Tuesday, January 12'."""
    d = day_of(value)
    return f"{d.strftime('%A')}, {d.strftime('%B')} {d.day}"


def clock(dt: datetime) -> str:
    """'noon', '4 pm', '4:30 pm'."""
    if dt.hour == 12 and dt.minute == 0:
        return "noon"
    h = dt.hour % 12 or 12
    ampm = "am" if dt.hour < 12 else "pm"
    return f"{h} {ampm}" if dt.minute == 0 else f"{h}:{dt.minute:02d} {ampm}"


def relative_day(target: datetime | date, now: datetime) -> str | None:
    delta = (day_of(target) - now.date()).days
    return {0: "today", 1: "tomorrow", -1: "yesterday"}.get(delta)
