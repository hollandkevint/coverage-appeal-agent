import json

import pytest

from coverage_appeal.typed_calls.contract import TypedCall, TypedResult
from coverage_appeal.typed_calls.jev_backend import JevBackend
from coverage_appeal.typed_calls.llm_backend import AnthropicClassifier
from coverage_appeal.typed_calls.policy import (T_ADVICE, T_URGENT, decide_advice, decide_concern,
                                                decide_notice_type, decide_urgent, floor_hit)
from coverage_appeal.typed_calls.rules_backend import RulesBackend


class Fixed:
    name, model_id = "llm", "fixed"

    def __init__(self, **kw):
        self.kw, self.seen = kw, []

    def classify(self, call):
        self.seen.append(call.name)
        return TypedResult(name=call.name, backend="llm", model_id="fixed", **self.kw)


class Boom:
    name, model_id = "llm", "boom"

    def classify(self, call):
        raise TimeoutError("slow")


@pytest.mark.parametrize("msg", ["he can't breathe", "Mom just fell", "chest pain since lunch",
                                 "she doesn't know where she is", "he's not waking up"])
def test_floor_fires_with_no_model_call(msg):
    b = Fixed(p_yes=0.0)
    d = decide_urgent(msg, b)
    assert d.value is True and d.source == "rules_floor" and b.seen == []


@pytest.mark.parametrize("msg", ["the ride fell through", "he gets winded", "she's not steady"])
def test_floor_ignores_ordinary_words(msg):
    assert floor_hit(msg) is None


def test_urgent_threshold():
    assert decide_urgent("hm", Fixed(p_yes=T_URGENT)).value is True
    assert decide_urgent("hm", Fixed(p_yes=T_URGENT - 0.01)).value is False


def test_advice_threshold():
    assert decide_advice("x", Fixed(p_yes=T_ADVICE)).value is True
    assert decide_advice("x", Fixed(p_yes=T_ADVICE - 0.01)).value is False


def test_failure_rule_is_the_safe_side_for_all_four_calls():
    for backend in (Boom(), JevBackend(), Fixed(error="schema")):
        assert decide_urgent("hm", backend).value is True
        assert decide_advice("hm", backend).value is True
        assert decide_notice_type("hm", backend).value == "ask_family"
        assert decide_concern("hm", backend).value == "none_stated"


def test_notice_type_low_confidence_asks_the_family():
    b = Fixed(top_label="IM", confidence=0.79, distribution={"IM": 0.79})
    assert decide_notice_type("x", b).value == "ask_family"
    b = Fixed(top_label="IM", confidence=0.80, distribution={"IM": 0.80})
    assert decide_notice_type("x", b).value == "IM"


def test_concern_low_confidence_is_none_stated():
    assert decide_concern("x", Fixed(top_label="no_capable_caregiver", confidence=0.59)).value == "none_stated"
    assert decide_concern("x", Fixed(top_label="no_capable_caregiver", confidence=0.6)).value == "no_capable_caregiver"


def test_llm_classifier_noul_and_choice_shapes(fake_client):
    c = fake_client([json.dumps({"p_yes": 0.7}),
                     json.dumps({"distribution": {"IM": 3, "NOMNC": 1, "DND": 0, "DENC": 0, "MOON": 0,
                                                  "MCSN": 0, "other_medicare_notice": 0,
                                                  "plan_denial_letter": 0, "not_medicare": 0, "unreadable": 0}})])
    clf = AnthropicClassifier(client=c)
    r = clf.classify(TypedCall("urgent_change", "x"))
    assert r.p_yes == 0.7 and r.backend == "llm" and r.model_id == "claude-opus-5-5"
    r = clf.classify(TypedCall("notice_type", "x"))
    assert r.top_label == "IM" and r.confidence == 0.75
    sent = c.calls[1]
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in sent


def test_llm_classifier_errors_become_failures(fake_client):
    assert AnthropicClassifier(client=fake_client(["{}"], stop_reason="refusal")).classify(
        TypedCall("urgent_change", "x")).error == "refusal"
    assert AnthropicClassifier(client=fake_client([json.dumps({"p_yes": 4})])).classify(
        TypedCall("urgent_change", "x")).error
    assert AnthropicClassifier(client=fake_client([RuntimeError("401")])).classify(
        TypedCall("urgent_change", "x")).error


def test_no_backend_offers_a_chance_of_winning():
    fields = set(TypedResult.__dataclass_fields__)
    assert not {f for f in fields if any(w in f for w in ("win", "odds", "chance", "success"))}


def test_rules_backend_labels():
    rb = RulesBackend()
    assert rb.classify(TypedCall("advice_request", "Is my mom medically ready to go home?")).p_yes == 1.0
    assert rb.classify(TypedCall("concern_category", "He still needs two people to get him up.")).top_label == "cannot_move_safely"
    assert rb.classify(TypedCall("notice_type", "NOTICE OF ADVERSE BENEFIT DETERMINATION")).top_label == "plan_denial_letter"
