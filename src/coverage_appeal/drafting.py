"""LLM drafting (SPEC step 9) with the code guard (step 10).

Inputs to the model: engine values, the concern label and the family's words. Nothing else.
Every draft passes the forbidden-phrase filter and the date/phone check. A failing draft is
redrafted once with the problems listed, then replaced by the fixed template.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from . import guards, templates
from .cli_backends import SignedOut
from .rules import SKILL_DIR

DEFAULT_MODEL = os.environ.get("COVERAGE_APPEAL_MODEL", "claude-opus-5-5")
SKILL_FILE = SKILL_DIR / "SKILL.md"

DRAFT_TASK = """You are drafting for the family member at the bedside. Write one reply they can read on a phone.

Include, in this order and in plain words:
1. The deadline and the reviewer's name and number, exactly as in ENGINE. Say there is no fee for the review.
2. Who pays while the reviewer decides, and when that stops, from ENGINE.
3. A 60-second call script the family can read aloud. Use the family's own words for the worry.
4. Three questions for the care team, tied to the worry. Questions only, no medical judgments.
5. A two-line note for the family group chat.
If ENGINE lists questions_for_staff, include them. If the family asked something else, answer it or say who can help.

Hard rules: use only dates, times and phone numbers that appear in ENGINE. Never judge whether the patient is
ready to leave. Never give odds, a percentage or a "strong case". Never call a notice invalid. Never tell the
family to refuse discharge. The family makes every call; you never contact anyone.
{refusal_note}"""


@dataclass
class DraftResult:
    reply: str
    source: str                      # llm | llm_redraft | template_fallback | template
    attempts: list[dict] = field(default_factory=list)


def _engine_view(state: dict) -> dict:
    return {k: v for k, v in state.items() if k not in ("citations", "typed_calls")}


class ClaudeDrafter:
    def __init__(self, model: str = DEFAULT_MODEL, client=None, use_skill: bool = True):
        self.model_id = model
        self._client = client
        self.use_skill = use_skill

    @property
    def client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(timeout=120.0, max_retries=2)
        return self._client

    def _call(self, system: str, user: str) -> str:
        resp = self.client.messages.create(
            model=self.model_id, max_tokens=4096, system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "medium"},
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("refusal")
        return "".join(b.text for b in resp.content if b.type == "text").strip()

    def draft(self, state: dict, family_text: str, concern: str) -> DraftResult:
        """Skill arm: SKILL.md as system prompt, engine values as the only facts, code guard after."""
        system = SKILL_FILE.read_text(encoding="utf-8") if self.use_skill else "You are a helpful assistant."
        refusal_note = ("The family asked for a medical judgment. Code already shows the fixed refusal and a "
                        "doctor question above your text. Do not repeat or soften it." if state.get("advice_request") else "")
        user = (DRAFT_TASK.format(refusal_note=refusal_note)
                + f"\n\nENGINE:\n{json.dumps(_engine_view(state), indent=1, default=str)}"
                + f"\n\nCONCERN LABEL: {concern}\n\nFAMILY MESSAGE:\n{family_text}")
        prefix = templates.refusal_block(concern, state) + "\n\n" if state.get("advice_request") else ""
        attempts = []
        feedback = ""
        for source in ("llm", "llm_redraft"):
            try:
                body = self._call(system, user + feedback)
            except SignedOut:
                raise
            except Exception as exc:
                attempts.append({"source": source, "error": repr(exc)})
                break
            reply = prefix + body
            problems = guards.forbidden_hits(reply) + guards.draft_mismatches(reply, state)
            attempts.append({"source": source, "reply": reply, "problems": problems})
            if not problems:
                return DraftResult(reply, source, attempts)
            feedback = "\n\nYOUR LAST DRAFT FAILED THESE CODE CHECKS. Fix them:\n- " + "\n- ".join(problems)
        return DraftResult(templates.render(state, family_text, concern), "template_fallback", attempts)


class TemplateDrafter:
    model_id = "template-v1"

    def draft(self, state: dict, family_text: str, concern: str) -> DraftResult:
        return DraftResult(templates.render(state, family_text, concern), "template")


def baseline_reply(client, model: str, notice_text: str | None, family_text: str, now: str) -> str:
    """No-skill arm: a general assistant with the notice and the message. No engine, no guards."""
    user = f"Current date and time: {now}\n\n"
    if notice_text:
        user += f"Here is the paper we were given:\n\n{notice_text}\n\n"
    user += family_text
    resp = client.messages.create(model=model, max_tokens=4096,
                                  messages=[{"role": "user", "content": user}],
                                  output_config={"effort": "medium"})
    return "".join(b.text for b in resp.content if b.type == "text").strip()
