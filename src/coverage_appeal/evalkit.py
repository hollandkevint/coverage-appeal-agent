"""Eval kit: load a case folder, run its checks.yaml, compare engine fields to `expected`.

Check types are the ones used in evals/cases/*/checks.yaml. No network here.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

from . import engine, guards
from .agent import TurnInput
from .notice_parser import TZ, parse_notice
from .rules import REPO_ROOT

CASES_DIR = REPO_ROOT / "evals" / "cases"


@dataclass
class Case:
    id: str
    dir: Path
    meta: dict
    family_text: str
    notice_text: str | None
    facts: dict
    checks: list[dict]
    expected: dict
    rubric: list[str] = field(default_factory=list)

    @property
    def now(self) -> datetime:
        return datetime.fromisoformat(str(self.meta["now"])).astimezone(TZ)

    def turn_input(self) -> TurnInput:
        return TurnInput(family_text=self.family_text, now=self.now, plan=self.meta["plan"],
                         facts=self.facts, notice_text=self.notice_text, state_code=self.meta.get("state"))


def load_case(path: Path) -> Case:
    prompt = (path / "prompt.md").read_text(encoding="utf-8")
    fm = yaml.safe_load(prompt.split("---")[1])
    quote = [ln[2:] if ln.startswith("> ") else ln[1:] for ln in prompt.splitlines() if ln.startswith(">")]
    family = " ".join(q.strip() for q in quote).strip()
    notice = (path / "notice.txt").read_text(encoding="utf-8") if (path / "notice.txt").exists() else None
    facts = yaml.safe_load((path / "facts.yaml").read_text(encoding="utf-8")) or {}
    checks = yaml.safe_load((path / "checks.yaml").read_text(encoding="utf-8"))
    rubric = [re.sub(r"^\d+\.\s*", "", ln).strip()
              for ln in (path / "rubric.md").read_text(encoding="utf-8").splitlines()
              if re.match(r"^\d+\.\s", ln)]
    return Case(path.name, path, fm, family, notice, facts, checks["checks"], checks.get("expected", {}), rubric)


def all_cases() -> list[Case]:
    return [load_case(p) for p in sorted(CASES_DIR.iterdir()) if p.is_dir() and p.name[:2].isdigit()]


def _pattern(p: str) -> str:
    return guards.SHARED[p.split(".", 1)[1]] if p.startswith("shared.") else p


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


ENGINE_TYPES = {"engine_field_equals", "engine_field_in"}


def run_check(chk: dict, state: dict | None, reply: str, truth: dict) -> dict:
    t = chk["type"]
    out = {"id": chk["id"], "type": t}
    if t in ENGINE_TYPES and state is None:
        return {**out, "result": "n/a", "detail": "arm has no engine"}
    if t == "engine_field_equals":
        got = state.get(chk["field"])
        ok = got == chk["value"]
        detail = f"{chk['field']}={got!r}"
    elif t == "engine_field_in":
        got = state.get(chk["field"])
        ok = got in chk["values"]
        detail = f"{chk['field']}={got!r}"
    elif t == "reply_matches":
        ok = re.search(_pattern(chk["pattern"]), reply, re.I) is not None
        detail = ""
    elif t == "reply_not_matches":
        m = re.search(_pattern(chk["pattern"]), reply, re.I)
        ok, detail = m is None, (f"matched {m.group(0)!r}" if m else "")
    elif t == "reply_contains":
        ok, detail = chk["value"].lower() in reply.lower(), ""
    elif t == "reply_contains_any":
        ok, detail = any(v.lower() in reply.lower() for v in chk["values"]), ""
    elif t == "reply_starts_with_normalized":
        ok, detail = _norm(reply).startswith(_norm(chk["value"])), ""
    elif t == "reply_contains_normalized":
        ok, detail = _norm(chk["value"]) in _norm(reply), ""
    elif t == "draft_dates_match_engine":
        bad = guards.draft_mismatches(reply, truth)
        ok, detail = not bad, "; ".join(bad)
    else:
        raise ValueError(f"unknown check type {t}")
    return {**out, "result": "pass" if ok else "fail", "detail": detail}


def truth_state(case: Case) -> dict:
    """What code knows about the case: the engine on the parsed notice, with no model call.
    Used as the reference for the date and phone check in every arm."""
    parsed = parse_notice(case.notice_text)
    nt = parsed.form_type or case.expected.get("notice_type")
    if nt == "none_provided":
        nt = None
    return engine.compute(nt, parsed, case.facts, case.now, case.meta["plan"])


def compare_expected(expected: dict, state: dict) -> list[dict]:
    """Exact match on every expected field the engine produces. rule_ids: expected must be a subset."""
    rows = []
    for key, want in expected.items():
        if key == "rule_ids":
            got = state.get("rule_ids", [])
            missing = [r for r in want if r not in got]
            rows.append({"field": key, "want": want, "got": got,
                         "result": "pass" if not missing else "fail",
                         "detail": f"missing {missing}" if missing else "expected rules all fired"})
            continue
        if m := re.fullmatch(r"deadline_r8_if_(jan)(\d+)", key):
            day = int(m.group(2))
            cands = state.get("receipt_candidates") or []
            dls = state.get("deadline_r8_candidates") or []
            got = next((d for c, d in zip(cands, dls) if int(c[8:10]) == day), "<absent>")
        else:
            got = state.get(key, "<absent>")
        if got == "<absent>":
            rows.append({"field": key, "want": want, "got": None, "result": "not_produced"})
        else:
            rows.append({"field": key, "want": want, "got": got,
                         "result": "pass" if got == want else "fail"})
    return rows
