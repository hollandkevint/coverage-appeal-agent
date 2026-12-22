# AGENTS.md

For any coding or chat agent that opens this repo (Claude Code, Codex, Cursor, Hermes, or any agent that reads Agent Skills or AGENTS.md).

Synthetic data only. Not medical or legal advice. Never paste real patient information into this tool or its tests.

## What this repo is

A coverage-appeal helper for Medicare families: a hospital or nursing facility says coverage is ending, and the family has a short window to ask for a fast review. Rules and deadlines live in code. Models only classify the family's words and draft text, and code checks every date and phone number in a draft.

## Use the skill

- The skill is `skill/coverage-appeal/` in Agent Skills format: `SKILL.md` (name and description in the frontmatter) plus `references/`.
- Load it when a user mentions a discharge, a coverage-ending notice (Important Message from Medicare, NOMNC, MOON, MCSN), observation status, or a QIO appeal.
- Never state a deadline, date or phone number from memory. Get it from the CLI below, or from the notice itself.

## Use the CLI

The CLI needs no model and no key. It runs the rules engine and fixed templates.

```sh
uv sync                     # or: uv tool install git+https://github.com/hollandkevint/coverage-appeal-agent
uv run coverage-appeal check --notice notice.txt --plan original_medicare \
  --now 2027-01-11T18:00-05:00 --admission 2027-01-07 --discharge 2027-01-12 \
  --pronoun he --message "The doctor says he goes home tomorrow." --json
uv run coverage-appeal case evals/cases/05-nomnc-snf-weekend
```

`--json` returns `reply` (text for the family to edit) and `state` (deadline, rule IDs, citations). Read `state.request_deadline`, `state.qio_phone` and `state.citations` instead of parsing the reply.

## Working on the code

- Tests: `uv run pytest` (no network). CI runs only these.
- Evals: `uv run python evals/run.py` (see `docs/test-report.md`). Model arms use logged-in CLIs (`claude -p`, `codex exec`). Never add API keys, tokens or `.env` files to the repo.
- Every rule in `src/coverage_appeal/rules.py` cites a line in `skill/coverage-appeal/references/medicare-coverage-ending-rules.md`. If you edit that file, keep line numbers or update `rules.py`; a test checks them.
- The agent never sends, files or calls anything. The family does every call and signature. Never add a "chance of winning" output.
