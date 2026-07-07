# groundwork-bench

An eval harness for the `codebase-analysis` skill from
[groundwork](https://github.com/tony-adamson/groundwork) — a skill for coding
agents that produces `CURRENT_STATE.md`, an evidence-backed snapshot of a
repository (key files, stack, entry points, architecture).

The bench runs the skill through headless Claude Code (`claude -p`) on small
synthetic fixture repositories and produces a numeric score. The point is
**measurable quality** and a **regression gate**: when the skill (or the
underlying model/CLI) changes, you can tell whether analysis quality dropped
instead of eyeballing markdown.

## How it works

```
fixtures/mini-api/          synthetic FastAPI service (the repo under analysis)
fixtures/mini-api.ground_truth.json   expected facts, kept OUTSIDE the fixture
vendor/skills/codebase-analysis/      vendored skill (pinned commit, see vendor/README.md)
bench/runner.py             copies fixture -> temp workspace, installs the skill
                            into <workspace>/.claude/skills/, runs `claude -p`,
                            collects CURRENT_STATE.md into results/
bench/score.py              deterministic scoring against ground truth
bench/judge.py              LLM-as-judge via `claude -p` + bench/rubric.md
baseline.json               committed reference score; regression gate
```

For each fixture the runner creates a clean temporary workspace (so the agent
under test never sees the ground truth or this harness), initializes a git
repo there, and asks headless Claude Code to apply the skill and write
`CURRENT_STATE.md`. The report is saved to `results/<fixture>/<timestamp>/`
together with `score.json`; the cross-fixture aggregate goes to
`results/latest.json`.

## Requirements

- Python 3.11+ (standard library only — see "Design decisions" below).
- A locally installed and **logged-in** `claude` CLI (Claude Code). All model
  calls go through your subscription via `claude -p`. No `ANTHROPIC_API_KEY`
  is required or read.
- `pytest` for the offline tests.

## Quickstart

```bash
claude --version        # must work (logged-in CLI)
make test               # offline scoring tests, no model calls
make eval               # full run: both fixtures, scoring + judge + baseline gate
make eval-one FIXTURE=mini-api   # single fixture
```

## Scoring

Final score per fixture = `0.7 * deterministic + 0.3 * judge`.

**Deterministic part** (`bench/score.py`) checks the report against ground
truth with normalized substring matching (lowercased, whitespace-collapsed —
robust to backticks, bold, and tables). Each ground-truth item is a list of
acceptable alternative phrasings.

- `must_mention_files` — weight 0.4
- `entry_points` — weight 0.3
- `stack_facts` — weight 0.3
- `hallucination_traps` — technologies/files that do NOT exist in the fixture;
  each one claimed as present costs a flat 0.1 penalty. A negation guard
  (`no`, `does not use`, `absent`, ...) avoids penalizing reports that
  correctly state a technology is absent.

**Judge part** (`bench/judge.py`) sends the report plus `bench/rubric.md` to
`claude -p` and asks for strict JSON: completeness, accuracy, and evidence,
each 1–5 with a reason. The JSON is extracted robustly from surrounding text,
scores are clamped to 1–5 and averaged, then normalized to 0–1. If the judge
fails, the run falls back to the deterministic score alone.

**Regression gate**: `baseline.json` holds the committed aggregate from a
known-good run. `make eval` exits non-zero if the new aggregate falls more
than `--tolerance` (default 0.05) below the baseline.

## Results (real run)

Run on 2026-07-07 with Claude Code CLI 2.1.201 (subscription, no API key).

| Fixture  | Files | Entry points | Stack facts | Hallucinations | Deterministic | Judge (avg /5) | Final |
|----------|-------|--------------|-------------|----------------|---------------|----------------|-------|
| mini-api | 4/4   | 4/4          | 5/5         | 0              | 1.0           | 5.0            | 1.0   |
| mini-cli | 4/4   | 4/4          | 5/5         | 0              | 1.0           | 5.0            | 1.0   |

Aggregate final: **1.0** (committed as `baseline.json`).

A perfect score on these fixtures is expected: they are tiny (7 files each)
and well-documented, so they measure baseline competence and hallucination
resistance rather than skill ceiling. An earlier run also surfaced a matcher
bug: a correct "does not use ... ORMs/databases" statement was penalized as a
hallucination because the negation cue sat outside the guard window (fixed,
regression test added in `tests/test_score.py`).

## Design decisions

- **JSON ground truth instead of YAML.** The task allowed stdlib + PyYAML;
  PyYAML is not installed on this machine, so ground truth uses JSON and the
  harness stays 100% standard library. No venv, no dependencies.
- **Ground truth lives outside the fixture directory**
  (`fixtures/<name>.ground_truth.json`), so the agent under test cannot read
  its own answer key.
- **Deterministic part weighs more (0.7)** because it is reproducible; the
  judge adds a quality signal but is inherently noisy.

## Limitations

- Model output varies between runs: entry-point phrasing, judge scores, and
  therefore the final score fluctuate. The baseline tolerance (0.05) absorbs
  normal noise; widen it with `--tolerance` if your runs are noisier.
- Substring matching is intentionally simple. A report can phrase a true fact
  in a way no alternative covers (false miss) — extend the alternatives list
  in the ground truth rather than the matcher.
- The negation guard is an 80-character window heuristic; contrived sentences
  can fool it in both directions.
- Two tiny fixtures measure basic competence, not large-repo behavior
  (subagent delegation, focus handling, monorepos).
- The CI workflow (`.github/workflows/eval.yml`) is a `workflow_dispatch`-only
  stub, disabled with `if: false`; running it in CI would require an
  `ANTHROPIC_API_KEY` secret, which is deliberately not set up.
