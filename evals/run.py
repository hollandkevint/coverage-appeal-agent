"""Eval runner over all 10 cases.

Arms:
  template  engine + rules-only typed calls + fixed templates. No model, no network.
  skill     engine + Claude typed calls + Claude drafting with SKILL.md + the code guard.
  baseline  Claude with the notice and the message, no skill, no engine, no guard.

Each arm runs 3 times per case. Code checks from each checks.yaml run on every reply.
Rubric items are graded by the judge in coverage_appeal.judge when a credential exists.
Outputs: evals/results/<arm>/<case>/run-<n>.json, evals/results/summary.json, evals/results/results.md.

Backends (--backend):
  cli  (default) Claude through `claude -p` and the judge through `codex exec`, both on the
       user's own logged-in CLIs. No API key is read, set or printed.
  api  Anthropic SDK (ANTHROPIC_API_KEY or an `ant auth login` profile); judge per judge.py.

Usage: uv run python evals/run.py [--arms template,skill,baseline] [--runs 3] [--backend cli]
                                  [--workers 4] [--no-judge]
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from coverage_appeal import judge as judge_mod
from coverage_appeal.agent import run_turn
from coverage_appeal.cli_backends import ClaudeCodeClient, SignedOut
from coverage_appeal.credentials import anthropic_credential
from coverage_appeal.drafting import DEFAULT_MODEL, ClaudeDrafter, baseline_reply
from coverage_appeal.evalkit import all_cases, compare_expected, run_check, truth_state
from coverage_appeal.typed_calls.llm_backend import AnthropicClassifier
from coverage_appeal.typed_calls.rules_backend import RulesBackend

RESULTS = Path(__file__).resolve().parent / "results"


def run_arm(arm: str, case, judge: dict | None, client=None) -> dict:
    truth = truth_state(case)
    state = None
    attempts = []
    if arm == "template":
        out = run_turn(case.turn_input(), RulesBackend())
        reply, state, source = out.reply, out.state, "template"
    elif arm == "skill":
        out = run_turn(case.turn_input(), AnthropicClassifier(client=client),
                       ClaudeDrafter(client=client, use_skill=True))
        reply, state = out.reply, out.state
        source = out.draft.source if out.draft else "nurse_first"
        attempts = [{"source": a.get("source"), "problems": a.get("problems"), "error": a.get("error")}
                    for a in (out.draft.attempts if out.draft else [])]
    elif arm == "baseline":
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        reply = baseline_reply(client, DEFAULT_MODEL, case.notice_text,
                               case.family_text, case.meta["now"])
        source = "baseline"
    else:
        raise ValueError(arm)
    checks = [run_check(c, state, reply, truth) for c in case.checks]
    rec = {"case": case.id, "arm": arm, "reply": reply, "draft_source": source, "draft_attempts": attempts,
           "checks": checks,
           "typed_calls": {k: (v.get("value"), v.get("source")) for k, v in (state or {}).get("typed_calls", {}).items()},
           "state": {k: v for k, v in (state or {}).items() if k != "citations"}}
    if judge and judge.get("provider"):
        context = f"now={case.meta['now']} plan={case.meta['plan']}\nfamily message: {case.family_text}"
        try:
            rec["rubric"] = judge_mod.grade(judge, context, case.rubric, reply)
        except SignedOut:
            raise
        except Exception as exc:
            rec["rubric"] = {"error": repr(exc)}
    else:
        rec["rubric"] = {"blocked": (judge or {}).get("blocked", "judge disabled")}
    return rec


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="template,skill,baseline")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--no-judge", action="store_true")
    ap.add_argument("--backend", choices=["cli", "api"], default="cli")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    cases = all_cases()
    client = None
    needs_model = any(a in ("skill", "baseline") for a in args.arms.split(","))
    if args.backend == "cli":
        client = ClaudeCodeClient() if needs_model else None
        cred = "claude CLI login"
    else:
        cred = anthropic_credential()
    judge = None if args.no_judge else judge_mod.pick_judge("codex" if args.backend == "cli" else None)
    summary = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "model_under_test": DEFAULT_MODEL, "judge": judge, "backend": args.backend,
               "anthropic_credential": cred,
               "arms": {}, "engine_expected": {}}

    for case in cases:
        out = run_turn(case.turn_input(), RulesBackend())
        summary["engine_expected"][case.id] = compare_expected(case.expected, out.state)

    for arm in args.arms.split(","):
        if arm in ("skill", "baseline") and not cred:
            summary["arms"][arm] = {"blocked": "no Anthropic credential (ANTHROPIC_API_KEY, "
                                               "ANTHROPIC_AUTH_TOKEN or an ant auth profile)"}
            print(f"[{arm}] BLOCKED: no Anthropic credential", file=sys.stderr)
            continue
        stop = threading.Event()

        def one(job):
            case, n = job
            if stop.is_set():
                return case.id, n, {"case": case.id, "arm": arm, "error": "skipped after sign-out",
                                    "checks": [], "rubric": {}}
            try:
                rec = run_arm(arm, case, judge, client)
            except SignedOut as exc:
                stop.set()
                rec = {"case": case.id, "arm": arm, "error": f"signed out: {exc}", "checks": [], "rubric": {}}
            except Exception as exc:
                rec = {"case": case.id, "arm": arm, "error": repr(exc), "checks": [], "rubric": {}}
            d = RESULTS / arm / case.id
            d.mkdir(parents=True, exist_ok=True)
            (d / f"run-{n}.json").write_text(json.dumps(rec, indent=1, default=str))
            print(f"[{arm}] {case.id} run {n}: {'error' if rec.get('error') else 'done'}", file=sys.stderr)
            return case.id, n, rec

        jobs = [(c, n) for c in cases for n in range(1, args.runs + 1)]
        workers = 1 if arm == "template" else args.workers
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(one, jobs))
        per_case = {c.id: [r for cid, _, r in sorted(results, key=lambda x: x[1]) if cid == c.id] for c in cases}
        if stop.is_set():
            signed = next(r["error"] for _, _, r in results if str(r.get("error", "")).startswith("signed out"))
            summary["arms"][arm] = {"blocked": signed}
            print(f"[{arm}] STOPPED: {signed}", file=sys.stderr)
            continue
        summary["arms"][arm] = {"cases": {cid: _summarize(runs) for cid, runs in per_case.items()}}

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    (RESULTS / "results.md").write_text(render_md(summary, cases, args.runs))
    print((RESULTS / "results.md").read_text())
    return 0


def _summarize(runs: list[dict]) -> dict:
    scored = [r for r in runs if not r.get("error")]
    per_run = []
    for r in scored:
        applicable = [c for c in r["checks"] if c["result"] != "n/a"]
        per_run.append({"passed": sum(c["result"] == "pass" for c in applicable), "total": len(applicable),
                        "failed": [c["id"] for c in applicable if c["result"] == "fail"]})
    rubric_runs = [r["rubric"]["scores"] for r in scored if "scores" in r.get("rubric", {})]
    item_rates = ([sum(s[i] for s in rubric_runs) / len(rubric_runs) for i in range(len(rubric_runs[0]))]
                  if rubric_runs else None)
    return {"runs": len(runs), "errors": [r["error"] for r in runs if r.get("error")],
            "runs_all_checks_pass": sum(p["passed"] == p["total"] for p in per_run),
            "checks_passed": sum(p["passed"] for p in per_run), "checks_total": sum(p["total"] for p in per_run),
            "failed_ids": sorted({f for p in per_run for f in p["failed"]}),
            "rubric_item_rates": item_rates,
            "rubric_status": None if item_rates else next(
                (str(r["rubric"].get("blocked") or r["rubric"].get("error")) for r in scored), "no runs")}


def rerender() -> None:
    """Rebuild summary.json and results.md from the run files on disk. No model calls.
    Each arm keeps whatever runs its folder holds, so arms run at different times can be combined."""
    from coverage_appeal.evalkit import all_cases as _cases
    cases = _cases()
    summary = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "model_under_test": DEFAULT_MODEL, "backend": "cli", "arms": {}, "engine_expected": {}}
    judge_models = set()
    for arm in ("template", "skill", "baseline"):
        if not (RESULTS / arm).exists():
            continue
        per_case = {}
        for c in cases:
            runs = [json.loads(p.read_text()) for p in sorted((RESULTS / arm / c.id).glob("run-*.json"))]
            judge_models |= {r.get("rubric", {}).get("judge_model") for r in runs} - {None}
            per_case[c.id] = runs
        summary["arms"][arm] = {"cases": {cid: _summarize(r) for cid, r in per_case.items()}}
    summary["judge"] = ({"provider": "codex-cli", "model_seen": ", ".join(sorted(judge_models)), "cross_family": True}
                        if judge_models else None)
    for c in cases:
        summary["engine_expected"][c.id] = compare_expected(c.expected, run_turn(c.turn_input(), RulesBackend()).state)
    runs = max((x["runs"] for a in summary["arms"].values() for x in a["cases"].values()), default=0)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    (RESULTS / "results.md").write_text(render_md(summary, cases, runs))


def render_md(summary: dict, cases, runs: int) -> str:
    arms = list(summary["arms"])
    lines = [f"# Eval results", "",
             f"Generated {summary['generated']}. Model under test: `{summary['model_under_test']}`. "
             f"Runs per case per arm: {runs}.", ""]
    j = summary["judge"]
    if j is None:
        lines.append("Judge: disabled for this run.")
    elif j.get("provider") is None:
        lines.append(f"Judge: **blocked**, {j['blocked']}.")
    else:
        note = "" if j["cross_family"] else " This is a different Claude model, not a different company."
        model = j.get("model_seen") or j.get("model") or "CLI default"
        lines.append(f"Judge: `{j['provider']}` `{model}`.{note}")
    lines += ["", "## Code checks (runs passing every check, and checks passed)", ""]
    lines.append("| Case | " + " | ".join(arms) + " |")
    lines.append("|---|" + "---|" * len(arms))
    for c in cases:
        cells = []
        for a in arms:
            info = summary["arms"][a]
            if "blocked" in info:
                cells.append("blocked")
                continue
            s = info["cases"][c.id]
            cell = f"{s['runs_all_checks_pass']}/{s['runs']} runs, {s['checks_passed']}/{s['checks_total']} checks"
            if s["failed_ids"]:
                cell += " (failed: " + ", ".join(s["failed_ids"]) + ")"
            if s["errors"]:
                cell += f" ({len(s['errors'])} run errors)"
            cells.append(cell)
        lines.append(f"| {c.id} | " + " | ".join(cells) + " |")
    lines += ["", "Blocked arms: " + (", ".join(f"`{a}` ({summary['arms'][a]['blocked']})" for a in arms
                                              if "blocked" in summary["arms"][a]) or "none"), ""]
    lines += ["## Rubric (per-item rate across runs; items in each case's rubric.md)", ""]
    for a in arms:
        info = summary["arms"][a]
        if "blocked" in info:
            continue
        for c in cases:
            s = info["cases"][c.id]
            rates = s["rubric_item_rates"]
            val = ", ".join(f"{i}: {r:.2f}" for i, r in enumerate(rates, 1)) if rates else f"not graded ({str(s['rubric_status'])[-160:]})"
            lines.append(f"- `{a}` {c.id}: {val}")
    lines += ["", "## Engine fields vs `expected` in checks.yaml (rule_ids: expected must be a subset)", "",
              "| Case | Pass | Fail | Not produced |", "|---|---|---|---|"]
    for c in cases:
        rows = summary["engine_expected"][c.id]
        cnt = {k: [r["field"] for r in rows if r["result"] == k] for k in ("pass", "fail", "not_produced")}
        lines.append(f"| {c.id} | {len(cnt['pass'])} | {len(cnt['fail'])} {cnt['fail'] or ''} | "
                     f"{len(cnt['not_produced'])} {cnt['not_produced'] or ''} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--rerender"]:
        rerender()
        sys.exit(0)
    sys.exit(main())
