"""Rule registry.

Every rule the engine uses points at its row in the references file by line number.
`tests/test_rules_registry.py` proves each line number still lands on the right row,
so a citation can never drift silently.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
# In a repo checkout the skill lives at skill/coverage-appeal. In an installed wheel it is
# packaged next to this file (see pyproject force-include).
SKILL_DIR = (REPO_ROOT / "skill" / "coverage-appeal"
             if (REPO_ROOT / "skill" / "coverage-appeal" / "SKILL.md").exists()
             else Path(__file__).resolve().parent / "skill")
REFERENCES_FILE = SKILL_DIR / "references" / "medicare-coverage-ending-rules.md"
REFERENCES_REL = "skill/coverage-appeal/references/medicare-coverage-ending-rules.md"
CHECKED = "2026-12-16"


@dataclass(frozen=True)
class Rule:
    id: str
    ref_line: int  # 1-indexed line in REFERENCES_FILE
    summary: str   # plain-words summary the engine relies on

    @property
    def cite(self) -> str:
        return f"{REFERENCES_REL}:{self.ref_line}"


_RULES = [
    Rule("N1", 23, "IM (CMS-10065): hospital inpatient notice, triggers the fast appeal of discharge"),
    Rule("N2", 24, "DND (CMS-10066): given only after the family appeals"),
    Rule("N3", 25, "NOMNC (CMS-10123): SNF, home health, hospice, CORF notice, triggers the fast appeal"),
    Rule("N4", 26, "DENC (CMS-10124, form number unverified): given only after the family appeals"),
    Rule("N5", 27, "MOON (CMS-10611): observation notice, no appeal"),
    Rule("N6", 28, "MCSN (CMS-10868): inpatient moved to observation, fast appeal"),
    Rule("R1", 36, "IM due no later than 2 calendar days after admission"),
    Rule("R2", 37, "Follow-up IM due before discharge, not more than 2 calendar days before; not needed if the first IM came within 2 calendar days of discharge"),
    Rule("R3", 38, "Notice validity and receipt date; the QIO decides validity"),
    Rule("R4", 39, "Hospital fast appeal: ask before the patient leaves, no later than the day of discharge"),
    Rule("R5", 40, "Hospital late request: still decided within 2 calendar days, no liability protection; after discharge ask within 30 days"),
    Rule("R6", 41, "Hospital timely request: QIO decides within 1 calendar day after it has the records"),
    Rule("R7", 42, "NOMNC due no later than 2 days before services end"),
    Rule("R8", 43, "NOMNC fast appeal (regulation): by noon of the calendar day after receipt"),
    Rule("R8b", 44, "NOMNC fast appeal (notice text): by noon of the day before the end date; code shows the earlier of R8 and R8b"),
    Rule("R9", 45, "NOMNC timely request: QIO decides within 72 hours"),
    Rule("R10", 46, "MOON due within 36 hours after observation starts"),
    Rule("R11", 47, "SNF coverage needs 3 inpatient days, not counting the discharge day"),
    Rule("R12", 48, "Reconsideration after a QIO no (Original Medicare): ask the QIC by noon the day after"),
    Rule("R12b", 49, "Reconsideration after a no on an MA NOMNC appeal: within 60 days"),
    Rule("R12c", 50, "MA hospital reconsideration path: unverified, ask the QIO about next steps"),
    Rule("R13", 51, "MCSN appeal eligibility: formally admitted, then moved to observation, plus criteria"),
    Rule("R14", 52, "MCSN fast appeal: ask before release from the hospital"),
    Rule("R15", 53, "Family may ask for a copy of what the provider sent the QIO"),
    Rule("R16", 54, "QIO phone number comes from the notice, never from memory"),
    Rule("C1", 60, "No fee for the QIO review (contractor source)"),
    Rule("C2", 61, "IM timely: Medicare or the plan keeps paying until noon the day after the decision"),
    Rule("C3", 62, "IM: liability starts noon the day after the family hears a no"),
    Rule("C4", 63, "IM late request: patient may be charged for days after the discharge date"),
    Rule("C5", 64, "NOMNC timely: provider may not bill disputed services during the review"),
    Rule("C6", 65, "NOMNC: liability runs from the end date if the QIO says no"),
    Rule("C7", 66, "Notice not valid: coverage continues; the QIO decides validity"),
    Rule("C8", 67, "MCSN timely: hospital may not bill disputed services during the review"),
]

RULES: dict[str, Rule] = {r.id: r for r in _RULES}


@lru_cache(maxsize=1)
def reference_lines() -> list[str]:
    return REFERENCES_FILE.read_text(encoding="utf-8").splitlines()


def source_of(rule_id: str) -> str:
    """The Source column of the rule's row, read live from the references file."""
    line = reference_lines()[RULES[rule_id].ref_line - 1]
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    # Notices table: ID|Notice|Form|Who|When|Triggers|Source|Status. Rules: ID|Rule|Source|Status.
    # Cost table: ID|Question|Answer|Source|Status. Source is always second from the end.
    return cells[-2]


def status_of(rule_id: str) -> str:
    line = reference_lines()[RULES[rule_id].ref_line - 1]
    return [c.strip() for c in line.strip().strip("|").split("|")][-1]


def citation(rule_id: str) -> dict:
    r = RULES[rule_id]
    links = re.findall(r"\((https?://[^)]+)\)", source_of(rule_id))
    return {"id": r.id, "summary": r.summary, "ref": r.cite, "links": links,
            "status": status_of(rule_id), "checked": CHECKED}
