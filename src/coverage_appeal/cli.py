"""coverage-appeal: the rules engine from the command line. No model needed.

  # Your own notice (synthetic only):
  coverage-appeal check --notice notice.txt --plan original_medicare \\
      --now 2027-01-08T19:00-05:00 --message "Do I have until Monday?" --json

  # One of the 10 eval cases:
  coverage-appeal case evals/cases/05-nomnc-snf-weekend

Add --llm to use Claude for the 4 typed calls and the drafts. `--via claude-cli` (default)
runs through a logged-in Claude Code CLI; `--via api` uses the Anthropic SDK.
Synthetic data only. Not medical or legal advice.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .agent import TurnInput, run_turn
from .evalkit import load_case
from .notice_parser import TZ
from .typed_calls.rules_backend import RulesBackend

PLANS = ["original_medicare", "medicare_advantage", "employer_ppo", "other"]
LOCATIONS = ["hospital_inpatient", "observation", "snf", "home_health", "hospice", "other"]


def _backends(args):
    if not args.llm:
        return RulesBackend(), None
    from .drafting import ClaudeDrafter
    from .typed_calls.llm_backend import AnthropicClassifier
    client = None
    if args.via == "claude-cli":
        from .cli_backends import ClaudeCodeClient
        client = ClaudeCodeClient()
    return AnthropicClassifier(client=client), ClaudeDrafter(client=client)


def _print(out, as_json: bool, family: str) -> None:
    if as_json:
        state = {k: v for k, v in out.state.items() if k != "typed_calls"}
        print(json.dumps({"reply": out.reply, "state": state}, indent=1, default=str))
        return
    print(f"Family: {family}\n")
    print(out.reply)
    print("\nRules fired:")
    for c in out.state.get("citations", []):
        print(f"  {c['id']:5} {c['summary']}  [{c['ref']}] {c['status']}")


def _add_common(p):
    p.add_argument("--llm", action="store_true", help="Claude for typed calls and drafts")
    p.add_argument("--via", choices=["claude-cli", "api"], default="claude-cli")
    p.add_argument("--json", action="store_true", help="print reply and engine state as JSON")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in ("case", "check", "-h", "--help") and Path(argv[0]).is_dir():
        argv.insert(0, "case")  # old form: coverage-appeal <case_dir>
    ap = argparse.ArgumentParser(prog="coverage-appeal", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("case", help="run one eval case folder")
    pc.add_argument("case_dir", type=Path)
    _add_common(pc)

    pk = sub.add_parser("check", help="run your own synthetic notice and message")
    pk.add_argument("--notice", type=Path, help="notice text file (omit for observation status)")
    pk.add_argument("--message", default="", help="the family's message")
    pk.add_argument("--plan", choices=PLANS, required=True)
    pk.add_argument("--now", help="current time, ISO with offset (default: now, America/New_York)")
    pk.add_argument("--location", choices=LOCATIONS, default="hospital_inpatient")
    pk.add_argument("--admission", help="admission date YYYY-MM-DD")
    pk.add_argument("--discharge", help="planned discharge, YYYY-MM-DD or ISO datetime")
    pk.add_argument("--pronoun", choices=["he", "she", "they"], default="they")
    pk.add_argument("--observation-start", help="ISO datetime observation began")
    pk.add_argument("--inpatient-days", type=int)
    pk.add_argument("--formally-admitted", choices=["yes", "no"])
    pk.add_argument("--nurse-knows", action="store_true", help="family confirmed the nurse knows")
    _add_common(pk)

    args = ap.parse_args(argv)
    backend, drafter = _backends(args)

    if args.cmd == "case":
        case = load_case(args.case_dir)
        out = run_turn(case.turn_input(), backend, drafter)
        _print(out, args.json, case.family_text)
        return 0

    now = datetime.fromisoformat(args.now).astimezone(TZ) if args.now else datetime.now(TZ)
    facts = {"location": args.location, "pronoun": args.pronoun, "admission_date": args.admission,
             "planned_discharge": args.discharge, "observation_start": args.observation_start,
             "inpatient_days": args.inpatient_days}
    if args.formally_admitted:
        facts["formally_admitted"] = args.formally_admitted == "yes"
    inp = TurnInput(family_text=args.message, now=now, plan=args.plan, facts=facts,
                    notice_text=args.notice.read_text(encoding="utf-8") if args.notice else None,
                    nurse_knows=args.nurse_knows)
    out = run_turn(inp, backend, drafter)
    _print(out, args.json, args.message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
