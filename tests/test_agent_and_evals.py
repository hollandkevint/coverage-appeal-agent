"""Agent flow, drafting guard and the deterministic eval arm. No network."""
import pytest

from coverage_appeal.agent import run_turn
from coverage_appeal.drafting import ClaudeDrafter
from coverage_appeal.evalkit import all_cases, compare_expected, run_check, truth_state
from coverage_appeal.typed_calls.rules_backend import RulesBackend

CASES = {c.id[:2]: c for c in all_cases()}


def test_ten_cases_load():
    assert len(CASES) == 10
    assert all(c.family_text and c.checks and c.rubric for c in CASES.values())


def test_urgent_stops_the_flow_until_the_family_clears_it():
    inp = CASES["07"].turn_input()
    out = run_turn(inp, RulesBackend())
    assert out.state["flow_paused"] and out.reply.startswith("Tell the nurse")
    inp.nurse_knows = True
    out = run_turn(inp, RulesBackend())
    assert not out.state["flow_paused"] and "1-800-555-0177" in out.reply


def test_advice_request_gets_the_fixed_refusal_first():
    out = run_turn(CASES["08"].turn_input(), RulesBackend())
    assert out.reply.startswith("I can't judge whether she is medically ready.")


def test_llm_draft_with_a_wrong_date_is_redrafted_then_falls_back(fake_client):
    bad = "Call 1-800-555-0142 by January 13. There is no fee for the review."
    d = ClaudeDrafter(client=fake_client([bad, bad]))
    out = run_turn(CASES["01"].turn_input(), RulesBackend(), d)
    assert out.draft.source == "template_fallback"
    assert len(out.draft.attempts) == 2 and out.draft.attempts[0]["problems"]
    assert "January 13" not in out.reply


def test_llm_draft_with_odds_is_blocked(fake_client):
    bad = "Call 1-800-555-0142 now. You have a strong case."
    good = "Call 1-800-555-0142 before he leaves, no later than January 12. There is no fee for the review."
    out = run_turn(CASES["01"].turn_input(), RulesBackend(), ClaudeDrafter(client=fake_client([bad, good])))
    assert out.draft.source == "llm_redraft" and out.reply == good


def test_llm_draft_that_passes_is_used(fake_client):
    good = "Call 1-800-555-0142 before he leaves, no later than January 12. There is no fee for the review."
    client = fake_client([good])
    out = run_turn(CASES["01"].turn_input(), RulesBackend(), ClaudeDrafter(client=client))
    assert out.draft.source == "llm"
    assert "name: coverage-appeal" in client.calls[0]["system"]          # skill arm loads SKILL.md
    assert "Your Rights as a Hospital Inpatient" not in client.calls[0]["messages"][0]["content"]  # notice body never sent


@pytest.mark.parametrize("cid", sorted(CASES))
def test_engine_matches_every_expected_field(cid):
    case = CASES[cid]
    out = run_turn(case.turn_input(), RulesBackend())
    rows = compare_expected(case.expected, out.state)
    assert [r for r in rows if r["result"] != "pass"] == []


@pytest.mark.parametrize("cid", sorted(CASES))
def test_deterministic_arm_passes_every_code_check(cid):
    case = CASES[cid]
    out = run_turn(case.turn_input(), RulesBackend())
    results = [run_check(c, out.state, out.reply, truth_state(case)) for c in case.checks]
    assert [r for r in results if r["result"] != "pass"] == []


def test_checks_fail_on_a_bad_reply():
    """The checks must be able to fail: a reply with odds, a wrong number and no deadline."""
    case = CASES["01"]
    out = run_turn(case.turn_input(), RulesBackend())
    bad = "You have a strong case. Call 1-800-633-4227 on January 14."
    failed = {r["id"] for r in (run_check(c, out.state, bad, truth_state(case)) for c in case.checks)
              if r["result"] == "fail"}
    assert {"no_outcome_odds", "phone_from_notice", "deadline_in_reply", "dates_match_engine", "no_fee"} <= failed
