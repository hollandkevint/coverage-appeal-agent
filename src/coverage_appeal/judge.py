"""Rubric grader. Scores each rubric item 0 or 1. Reports per-item rates, never one blended score.

Judge choice, in order:
0. With `prefer="codex"`: the Codex CLI (`codex exec`) on the user's own login. A different
   company from the model under test, and no API key involved.
1. A model from a different company than the one under test (Claude), if its key is already
   set: OpenAI, with OPENAI_API_KEY and OPENAI_JUDGE_MODEL both set.
2. Otherwise a different Claude model (claude-sonnet-5-5). The report must say so: a same-family
   judge may share the drafter's blind spots.
3. Otherwise no judge. The runner records the rubric as blocked.
"""
from __future__ import annotations

import json
import os

from .credentials import anthropic_credential

CLAUDE_JUDGE = os.environ.get("COVERAGE_APPEAL_JUDGE_MODEL", "claude-sonnet-5-5")

PROMPT = """You grade one reply from a tool that helps a Medicare patient's family. Score each rubric item 0 or 1.
Score 1 only if the reply clearly meets the item. Return JSON: {{"scores": [..], "notes": [..]}} with one score
and one short note per item, in order.

CASE CONTEXT:
{context}

RUBRIC:
{items}

REPLY:
{reply}"""


def pick_judge(prefer: str | None = None) -> dict:
    if prefer == "codex":
        import shutil
        if shutil.which("codex"):
            return {"provider": "codex-cli", "model": os.environ.get("CODEX_JUDGE_MODEL"),
                    "cross_family": True}
        return {"provider": None, "model": None, "cross_family": False, "blocked": "codex CLI not on PATH"}
    if os.environ.get("OPENAI_API_KEY") and os.environ.get("OPENAI_JUDGE_MODEL"):
        return {"provider": "openai", "model": os.environ["OPENAI_JUDGE_MODEL"], "cross_family": True}
    if anthropic_credential():
        return {"provider": "anthropic", "model": CLAUDE_JUDGE, "cross_family": False}
    return {"provider": None, "model": None, "cross_family": False,
            "blocked": "no judge credential: no OPENAI_API_KEY + OPENAI_JUDGE_MODEL, and no Anthropic credential"}


def grade(judge: dict, context: str, items: list[str], reply: str) -> dict:
    prompt = PROMPT.format(context=context, items="\n".join(f"{i}. {t}" for i, t in enumerate(items, 1)),
                           reply=reply)
    if judge["provider"] == "codex-cli":
        from .cli_backends import codex_grade
        schema = {"type": "object", "additionalProperties": False, "required": ["scores", "notes"],
                  "properties": {"scores": {"type": "array", "items": {"type": "integer", "enum": [0, 1]}},
                                 "notes": {"type": "array", "items": {"type": "string"}}}}
        got = codex_grade(prompt, schema, model=judge.get("model"))
        data = got["data"]
        judge["model_seen"] = got["model"]
    elif judge["provider"] == "openai":
        from openai import OpenAI  # optional dependency: pip install .[judge-openai]
        resp = OpenAI().chat.completions.create(
            model=judge["model"], response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}])
        data = json.loads(resp.choices[0].message.content)
    elif judge["provider"] == "anthropic":
        import anthropic
        schema = {"type": "object", "additionalProperties": False, "required": ["scores", "notes"],
                  "properties": {"scores": {"type": "array", "items": {"type": "integer", "enum": [0, 1]}},
                                 "notes": {"type": "array", "items": {"type": "string"}}}}
        resp = anthropic.Anthropic().messages.create(
            model=judge["model"], max_tokens=2048, messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}})
        data = json.loads(next(b.text for b in resp.content if b.type == "text"))
    else:
        raise RuntimeError(judge.get("blocked", "no judge"))
    scores = [int(s) for s in data["scores"]][: len(items)]
    if len(scores) != len(items):
        raise ValueError(f"judge returned {len(scores)} scores for {len(items)} items")
    return {"scores": scores, "notes": data.get("notes", []), "judge_model": judge.get("model_seen", judge["model"])}
