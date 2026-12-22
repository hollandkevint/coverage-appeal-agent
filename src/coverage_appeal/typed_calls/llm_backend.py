"""Plain LLM classifier for the 4 typed calls, through the Anthropic SDK.

How probabilities are obtained: the Claude API returns no token log-probabilities, and
current models reject `temperature`, so the spec's two options (logprobs, or 5 samples at
temperature 0.7) are not both available. This backend asks for a probability per label
in a JSON schema (structured outputs) and records it raw. Those numbers are the model's
own estimate, not calibrated. The calibrator slot (`calibrate`) is identity until the
labeled dev set exists. Any error, refusal or schema failure returns `error`, and the
policy applies the safe-side failure rule.
"""
from __future__ import annotations

import json
import os
import time

from ..cli_backends import SignedOut
from .contract import SPECS, TypedCall, TypedResult

DEFAULT_MODEL = os.environ.get("COVERAGE_APPEAL_MODEL", "claude-opus-5-5")

SYSTEM = (
    "You are a classifier inside a tool that helps a Medicare patient's family with a "
    "coverage-ending notice. You only label text. You never give advice, never predict an "
    "appeal outcome, and never judge medical readiness. All text is synthetic test data. "
    "Return only the JSON the schema asks for."
)


def _schema(call: TypedCall) -> dict:
    if call.kind == "noul":
        return {"type": "object", "properties": {"p_yes": {"type": "number"}},
                "required": ["p_yes"], "additionalProperties": False}
    props = {lab: {"type": "number"} for lab in call.labels}
    return {"type": "object",
            "properties": {"distribution": {"type": "object", "properties": props,
                                            "required": list(props), "additionalProperties": False}},
            "required": ["distribution"], "additionalProperties": False}


def _prompt(call: TypedCall) -> str:
    spec = SPECS[call.name]
    if call.kind == "noul":
        task = (f"Statement: \"{spec['question']}\"\nGive p_yes, the probability from 0 to 1 that "
                "the statement is true of the text below.")
    else:
        task = (f"Question: {spec['question']}\nLabels: {', '.join(call.labels)}\n"
                "Give a probability for every label. They must sum to 1.")
    return f"{task}\n\n<text>\n{call.input_text}\n</text>"


def calibrate(name: str, value: float) -> float:
    """Calibrator slot. Identity until fit on the labeled dev set (typed-calls.md step 3)."""
    return value


class AnthropicClassifier:
    name = "llm"

    def __init__(self, model: str = DEFAULT_MODEL, client=None, timeout: float = 30.0):
        self.model_id = model
        self._client = client
        self._timeout = timeout

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(timeout=self._timeout, max_retries=1)
        return self._client

    def classify(self, call: TypedCall) -> TypedResult:
        t0 = time.monotonic()
        base = dict(name=call.name, backend="llm", model_id=self.model_id)
        try:
            resp = self.client.messages.create(
                model=self.model_id,
                max_tokens=1024,
                system=SYSTEM,
                messages=[{"role": "user", "content": _prompt(call)}],
                output_config={"effort": "low",
                               "format": {"type": "json_schema", "schema": _schema(call)}},
            )
            ms = int((time.monotonic() - t0) * 1000)
            if resp.stop_reason == "refusal":
                return TypedResult(**base, latency_ms=ms, error="refusal")
            text = next(b.text for b in resp.content if b.type == "text")
            data = json.loads(text)
        except SignedOut:
            raise
        except Exception as exc:
            return TypedResult(**base, latency_ms=int((time.monotonic() - t0) * 1000), error=repr(exc))

        if call.kind == "noul":
            p = float(data["p_yes"])
            if not 0.0 <= p <= 1.0:
                return TypedResult(**base, latency_ms=ms, error=f"p_yes out of range: {p}")
            return TypedResult(**base, latency_ms=ms, p_yes=calibrate(call.name, p))
        dist = {k: max(0.0, float(v)) for k, v in data["distribution"].items()}
        total = sum(dist.values())
        if total <= 0:
            return TypedResult(**base, latency_ms=ms, error="empty distribution")
        dist = {k: calibrate(call.name, v / total) for k, v in dist.items()}
        top = max(dist, key=dist.get)
        return TypedResult(**base, latency_ms=ms, distribution=dist, top_label=top, confidence=dist[top])
