# coverage-appeal-agent

**Synthetic data only. Not medical or legal advice.** Every person, notice, phone number and date in this repo is made up.

A hospital tells a Medicare family that coverage ends tomorrow. The family has a right to a fast, no-fee review, but the window closes in hours and most families never hear about it.
This agent reads the notice, computes the exact deadline in code with a cited rule for every line, and gives the family the reviewer's number from their own paper, a call script and questions for the care team.
The family makes every call and signs everything. The agent never contacts anyone, never judges whether the patient is ready to leave, and never gives a "chance of winning."

## How it is built

| Layer | What it does | Where |
|---|---|---|
| Rules in code | Notice type to deadline, who pays during the review, what the family must do, the earlier date when the notice text and the regulation differ. Each rule cites its line in the references file | `src/coverage_appeal/engine.py`, `rules.py` |
| 4 typed calls | `urgent_change`, `notice_type`, `concern_category`, `advice_request`. One contract, three backends: rules-only, Claude classifier, Jev slot (not wired). Thresholds and the safe-side failure rule live in code | `src/coverage_appeal/typed_calls/` |
| Drafting | Call script, care-team questions, read-back, group-chat note. A code guard blocks any date, time or phone number the engine did not produce, and any odds or readiness call | `drafting.py`, `templates.py`, `guards.py` |
| Skill | Agent Skills format | `skill/coverage-appeal/` |
| Evals | 10 cases with code checks and rubrics | `evals/cases/`, `evals/run.py` |

Results so far: `docs/test-report.md`. Build spec: `docs/SPEC.md`.

## Use it in your agent

The skill is a plain Agent Skill folder: `skill/coverage-appeal/` (`SKILL.md` plus `references/`). The CLI runs the rules engine with no model, so any agent can call it for free.

```sh
git clone https://github.com/hollandkevint/coverage-appeal-agent
cd coverage-appeal-agent && uv sync          # or: uv tool install git+https://github.com/hollandkevint/coverage-appeal-agent
```

- **Claude Code:** copy or symlink the skill into your skills folder, then ask about a discharge notice.
  `ln -s "$PWD/skill/coverage-appeal" ~/.claude/skills/coverage-appeal`
- **Codex, Cursor and other AGENTS.md agents:** open the repo. `AGENTS.md` at the root points the agent to the skill and the CLI.
- **Hermes or any other agent runtime:** point it at the `skill/coverage-appeal` folder if it loads Agent Skills, or have it call the CLI and read the JSON:
  `coverage-appeal check --notice notice.txt --plan original_medicare --now 2027-01-11T18:00-05:00 --discharge 2027-01-12 --json`

Whatever the agent, the dates and phone numbers should come from the CLI output or the notice, never from the model's memory.

## Run it

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pytest                                              # unit tests, no network
uv run coverage-appeal case evals/cases/05-nomnc-snf-weekend   # one case, no model
uv run coverage-appeal check --help                       # your own synthetic notice, no model
uv run python evals/run.py --arms template --no-judge      # all 10 cases, no model
```

With a model, through CLIs you are already logged in to (no API key needed):

```sh
uv run coverage-appeal case evals/cases/01-sudden-discharge-im --llm   # Claude via `claude -p`
uv run python evals/run.py              # all arms, 3 runs each; Claude via `claude -p`, judge via `codex exec`
```

`--backend api` (eval runner) or `--via api` (CLI) uses the Anthropic SDK instead, with `ant auth login` or `ANTHROPIC_API_KEY`.

CI runs only the deterministic tests. It uses no secrets and makes no API calls.
