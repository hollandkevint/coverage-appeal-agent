"""CLI backends, with subprocess faked. No network, no login, no key."""
import json
from types import SimpleNamespace

import pytest

from coverage_appeal import cli_backends as cb


@pytest.fixture
def fake_run(monkeypatch):
    calls = []

    def install(stdout="", stderr="", returncode=0, write=None):
        def run(cmd, **kw):
            calls.append((cmd, kw))
            if write:
                out = cmd[cmd.index("-o") + 1]
                open(out, "w").write(write)
            return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)
        monkeypatch.setattr(cb.subprocess, "run", run)
        monkeypatch.setattr(cb.shutil, "which", lambda b: f"/usr/bin/{b}")
        return calls
    return install


def test_claude_cli_isolated_and_structured(fake_run):
    calls = fake_run(stdout=json.dumps({"is_error": False, "result": "", "structured_output": {"p_yes": 0.2},
                                        "stop_reason": "end_turn"}))
    client = cb.ClaudeCodeClient()
    resp = client.messages.create(model="claude-opus-5-5", system="S", messages=[{"role": "user", "content": "hi"}],
                                  output_config={"effort": "low", "format": {"type": "json_schema", "schema": {"type": "object"}}})
    assert json.loads(resp.content[0].text) == {"p_yes": 0.2}
    cmd, kw = calls[0]
    for flag in ("--tools", "--setting-sources", "--strict-mcp-config", "--no-session-persistence", "--json-schema"):
        assert flag in cmd
    assert kw["stdin"] is cb.subprocess.DEVNULL and "ca-run-" in kw["cwd"]
    assert not any("key" in str(a).lower() for a in cmd)


def test_claude_cli_signed_out_stops(fake_run):
    fake_run(stdout="Not logged in · Please run /login\n", returncode=1)
    with pytest.raises(cb.SignedOut, match="Not logged in"):
        cb.ClaudeCodeClient().messages.create(model="m", messages=[{"role": "user", "content": "x"}])


def test_codex_judge_reads_output_file_and_model(fake_run):
    calls = fake_run(stdout="model: some-model\n", write=json.dumps({"scores": [1, 0], "notes": ["a", "b"]}))
    got = cb.codex_grade("grade", {"type": "object"})
    assert got == {"data": {"scores": [1, 0], "notes": ["a", "b"]}, "model": "some-model"}
    cmd = calls[0][0]
    assert cmd[:2] == ["codex", "exec"] and "--ephemeral" in cmd and "read-only" in cmd


def test_codex_signed_out_stops(fake_run):
    fake_run(stderr="Error: Not logged in. Run `codex login`.", returncode=1)
    with pytest.raises(cb.SignedOut):
        cb.codex_grade("grade", {"type": "object"})
