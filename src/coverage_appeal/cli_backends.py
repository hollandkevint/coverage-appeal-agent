"""Run models through a logged-in CLI instead of an API key.

`ClaudeCodeClient` wraps `claude -p` (Claude Code, the user's own login) and exposes the one
method this repo uses from the Anthropic SDK, `messages.create(...)`, so the classifier, the
drafter and the baseline run unchanged. `codex_grade` wraps `codex exec` (Codex CLI, the
user's own login) for the rubric judge, a model from a different company.

These wrappers never read, set or print a key or token. Every call runs in an empty temp
folder with tools, MCP servers, hooks and user settings turned off, so no local project
files or instructions leak into the model's context. If a CLI reports that it is signed out,
`SignedOut` carries the line it printed and the run stops.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

SIGNED_OUT = re.compile(r"not logged in|please (run )?/?login|log ?in required|sign(ed)? ?(in|out)|"
                        r"authentication (failed|required)|unauthori[sz]ed|invalid api key", re.I)


class SignedOut(RuntimeError):
    pass


def _check_signed_out(text: str) -> None:
    for line in text.splitlines():
        if SIGNED_OUT.search(line) and "mcp" not in line.lower():
            raise SignedOut(line.strip())


class ClaudeCodeClient:
    """Duck-typed stand-in for anthropic.Anthropic() that calls `claude -p`."""

    def __init__(self, timeout: float = 600.0, binary: str = "claude"):
        if not shutil.which(binary):
            raise FileNotFoundError(f"{binary} not found on PATH")
        self.binary, self.timeout = binary, timeout
        self.messages = SimpleNamespace(create=self._create)
        self.calls = 0

    def _create(self, *, model: str, messages: list[dict], system: str | None = None,
                output_config: dict | None = None, max_tokens: int | None = None, **_ignored):
        prompt = messages[-1]["content"]
        cmd = [self.binary, "-p", "--model", model, "--output-format", "json",
               "--tools", "", "--setting-sources", "", "--settings", '{"disableAllHooks": true}',
               "--strict-mcp-config", "--no-session-persistence",
               "--system-prompt", system or "You are a helpful assistant."]
        oc = output_config or {}
        if oc.get("effort"):
            cmd += ["--effort", oc["effort"]]
        schema = (oc.get("format") or {}).get("schema")
        if schema:
            cmd += ["--json-schema", json.dumps(schema)]
        with tempfile.TemporaryDirectory(prefix="ca-run-") as cwd:
            proc = subprocess.run(cmd + [prompt], cwd=cwd, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, timeout=self.timeout)
        self.calls += 1
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            _check_signed_out(proc.stdout + "\n" + proc.stderr)
            raise RuntimeError(f"claude -p exit {proc.returncode}: {(proc.stderr or proc.stdout)[:300]}")
        if data.get("is_error"):
            _check_signed_out(str(data.get("result", "")))
            raise RuntimeError(f"claude -p error: {str(data.get('result'))[:300]}")
        text = json.dumps(data["structured_output"]) if schema and data.get("structured_output") is not None \
            else str(data.get("result", ""))
        stop = "refusal" if data.get("stop_reason") == "refusal" else "end_turn"
        return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)],
                               cost_usd=data.get("total_cost_usd"))


def codex_grade(prompt: str, schema: dict, model: str | None = None, effort: str = "medium",
                timeout: float = 600.0, binary: str = "codex") -> dict:
    """One `codex exec` call that must return JSON matching `schema`.
    Returns {"data": <parsed JSON>, "model": <model name Codex printed in its header>}."""
    if not shutil.which(binary):
        raise FileNotFoundError(f"{binary} not found on PATH")
    with tempfile.TemporaryDirectory(prefix="ca-judge-") as cwd:
        schema_file, out_file = Path(cwd) / "schema.json", Path(cwd) / "out.json"
        schema_file.write_text(json.dumps(schema))
        cmd = [binary, "exec", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
               "--ignore-rules", "--ignore-user-config", "-c", f"model_reasoning_effort={effort}",
               "--output-schema", str(schema_file), "-o", str(out_file)]
        if model:
            cmd += ["-m", model]
        proc = subprocess.run(cmd + [prompt], cwd=cwd, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
        if not out_file.exists() or not out_file.read_text().strip():
            _check_signed_out(proc.stdout + "\n" + proc.stderr)
            raise RuntimeError(f"codex exec exit {proc.returncode}: {proc.stderr[-300:]}")
        m = re.search(r"^model: (\S+)", proc.stdout + "\n" + proc.stderr, re.M)
        return {"data": json.loads(out_file.read_text()), "model": m.group(1) if m else "unknown"}
