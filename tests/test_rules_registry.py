"""Every rule in code cites a line in the references file, and the line is the right row."""
import re

import pytest

from coverage_appeal.rules import RULES, citation, reference_lines


@pytest.mark.parametrize("rule_id", sorted(RULES))
def test_ref_line_points_at_the_rule_row(rule_id):
    line = reference_lines()[RULES[rule_id].ref_line - 1]
    assert line.startswith(f"| {rule_id} |"), line[:40]


def test_every_row_in_the_references_file_is_in_code():
    ids = {m.group(1) for ln in reference_lines() if (m := re.match(r"\| ([NRC]\d+b?|R12[bc]) \|", ln))}
    assert ids == set(RULES)


@pytest.mark.parametrize("rule_id", sorted(RULES))
def test_citation_has_status_and_check_date(rule_id):
    c = citation(rule_id)
    assert c["status"] and c["checked"] == "2026-12-16"
    assert c["ref"].endswith(f":{RULES[rule_id].ref_line}")


def test_unverified_rules_are_marked_unverified():
    assert "Unverified" in citation("R12c")["status"]
    assert "unverified" in citation("N4")["status"]
