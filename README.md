# groundwork-bench

**English** | [Русский](README.ru.md)

An eval harness for the [groundwork](https://github.com/tony-adamson/groundwork)
process skills:

- `codebase-analysis`, which produces `CURRENT_STATE.md`, an evidence-backed
  snapshot of a repository (key files, stack, entry points, architecture).
- `solution-design`, which produces `SOLUTION.md`, a minimal design for one
  concrete software change.
- `planf3`, which produces an executable implementation plan from a prepared
  `SOLUTION.md`.
- `implementation`, which applies a prepared `SOLUTION.md` + approved plan and
  is scored from the resulting code diff and source snapshot.

The bench runs the selected benchmark task through a headless agent CLI on small
synthetic fixture repositories and produces a numeric score. Codex is the
default backend, Claude and custom local wrappers are supported too. The point
is **measurable quality** and a **regression gate**: when the skill, model, or
CLI changes, you can tell whether analysis quality dropped instead of
eyeballing markdown.

## How it works

```
fixtures/mini-api/          synthetic FastAPI service (the repo under analysis)
fixtures/mini-api.ground_truth.json   expected facts, kept OUTSIDE the fixture
fixtures/mini-api.solution_request.md user request for solution-design
fixtures/mini-api.solution_truth.json expected solution facts, kept OUTSIDE the fixture
fixtures/mini-api.planf3_solution.md  SOLUTION.md input for planf3
fixtures/mini-api.planf3_truth.json   expected plan facts, kept OUTSIDE the fixture
fixtures/mini-api.implementation_solution.md  SOLUTION.md input for implementation
fixtures/mini-api.implementation_plan.md      approved plan input for implementation
fixtures/mini-api.implementation_truth.json   expected code-change facts
vendor/skills/codebase-analysis/      vendored current-state skill
vendor/skills/solution-design/        vendored solution-design skill
vendor/skills/planf3/                 vendored planf3 skill
vendor/claude/CLAUDE.md               vendored groundwork rules file (implementation task)
bench/runner.py             copies fixture -> temp workspace, installs the skill
                            into the backend-specific skill path, runs agent CLI,
                            collects the task artifact into results/
bench/score.py              task-specific deterministic scoring against ground truth
bench/judge.py              LLM-as-judge via the selected backend + task rubric
baseline.json               committed current-state reference score; regression gate
```

For each fixture the runner creates a clean temporary workspace (so the agent
under test never sees the ground truth or this harness), injects only the
task-specific input artifacts, initializes a git repo there, and asks the
selected backend to run the requested task. For `current-state` it writes
`CURRENT_STATE.md`; for `solution-design` it receives
`fixtures/<fixture>.solution_request.md` in the prompt and writes `SOLUTION.md`;
for `planf3` it receives a prepared root `SOLUTION.md` and writes
`specs/benchmark-implementation-plan.md`; for `implementation` it receives a
prepared root `SOLUTION.md` plus `specs/benchmark-implementation-plan.md`,
works under the vendored groundwork rules file — `vendor/claude/CLAUDE.md`
installed as `CLAUDE.md` for the `claude` backend, the harness-agnostic
`vendor/agents/AGENTS.md` subset installed as `AGENTS.md` for `codex`/`custom`,
both excluded from the collected diff and snapshot — and the runner collects
`IMPLEMENTATION_RESULT.md` from the workspace diff and final source
snapshots. The artifact is saved to `results/<fixture>/<timestamp>/`
together with `score.json`; the cross-fixture aggregate goes to
`results/latest.json`. Both records include an `agent` field (and `judge_agent`
when a judge ran) so results from different backends can be told apart. The
result directory is created only after the agent produces output, so a
failed or timed-out run leaves no empty directory behind.

## Requirements

- Python 3.11+ (standard library only — see "Design decisions" below).
- A locally installed and **logged-in** `codex` CLI for the default backend.
- Optional: a locally installed and logged-in `claude` CLI for `AGENT=claude`.
- Optional: a custom local wrapper command for `AGENT=custom`; the wrapper must
  read the prompt from stdin, run in the fixture workspace, exit `0` on success,
  and write or change the requested task artifact. For `current-state`,
  `solution-design`, and `planf3` that means writing the named Markdown file.
  For `implementation` that means changing files in the fixture workspace; the
  harness captures the git diff.
- `pytest` for the offline tests.

## Quickstart

```bash
codex --version         # must work (logged-in CLI)
make test               # offline scoring tests, no model calls
make eval               # full current-state run with default AGENT=codex
make eval TASK=solution-design
make eval TASK=planf3
make eval TASK=implementation
make eval-one FIXTURE=mini-api
make eval AGENT=claude
make eval TASK=solution-design AGENT=claude
make eval TASK=planf3 AGENT=claude
make eval AGENT=custom AGENT_CMD="./scripts/pi-current-state"
make eval TASK=implementation AGENT=custom AGENT_CMD="./scripts/pi-implement"
```

Equivalent direct CLI examples:

```bash
python3 bench/runner.py --task current-state --agent codex
python3 bench/runner.py --task solution-design --agent codex
python3 bench/runner.py --task planf3 --agent codex
python3 bench/runner.py --task implementation --agent codex
python3 bench/runner.py --task current-state --agent claude
python3 bench/runner.py --task current-state --agent custom --agent-cmd "./scripts/pi-current-state"
# Grade with a different backend than the one under test (avoids self-grading bias):
python3 bench/runner.py --task current-state --agent codex --judge-agent claude
```

By default the judge runs on the same backend as the agent under test. Use
`--judge-agent codex|claude|custom|none` to pick a different judge backend;
`none` is equivalent to `--no-judge`. With `--judge-agent custom`, pass the
judge command via `--judge-cmd`.

Implemented tasks today:

- `current-state` — runs `codebase-analysis` and scores `CURRENT_STATE.md`.
- `solution-design` — runs `solution-design` with a per-fixture user request
  and scores `SOLUTION.md`.
- `planf3` — runs `planf3` from a prepared per-fixture `SOLUTION.md` and scores
  the generated implementation plan.
- `implementation` — runs the selected agent against a prepared per-fixture
  `SOLUTION.md` and implementation plan, then scores the resulting diff and
  final source snapshot. This task does not require a dedicated implementation
  skill; a custom wrapper may use one internally.

## Scoring

Final score per fixture = `0.7 * deterministic + 0.3 * judge`.

**Deterministic part** (`bench/score.py`) checks the report against
task-specific ground truth with normalized substring matching (lowercased,
whitespace-collapsed — robust to backticks, bold, and tables). Each
ground-truth item is a list of acceptable alternative phrasings.

For `current-state`:

- `must_mention_files` — weight 0.4
- `entry_points` — weight 0.3
- `stack_facts` — weight 0.3
- `hallucination_traps` — technologies/files that do NOT exist in the fixture;
  each one claimed as present costs a flat 0.1 penalty. A negation guard
  (`no`, `does not use`, `absent`, ...) avoids penalizing reports that
  correctly state a technology is absent.

For `solution-design`:

- `required_structure` — weight 0.25
- `required_design_facts` — weight 0.35
- `required_constraints` — weight 0.20
- `required_validation` — weight 0.20
- `hallucination_traps` — frameworks/services/requirements that do not belong
  in the minimal solution; positive claims cost a flat 0.1 penalty.

For `planf3`:

- `required_structure` — weight 0.25
- `required_requirements` — weight 0.30
- `required_minimality` — weight 0.20
- `required_validation` — weight 0.25
- `hallucination_traps` — invented stacks or subsystems that should not appear
  as selected plan decisions.

For `implementation`:

- `required_diff` — weight 0.30
- `required_behavior` — weight 0.40
- `required_contracts` — weight 0.20
- `required_validation` — weight 0.10
- `hallucination_traps` — inappropriate frameworks, storage engines, or
  infrastructure in the final code artifact.

**Judge part** (`bench/judge.py`) sends the report plus the task rubric
(`bench/rubric.md`, `bench/solution_rubric.md`, `bench/planf3_rubric.md`, or
`bench/implementation_rubric.md`) to the selected backend and
asks for strict JSON: completeness, accuracy, and evidence, each 1–5 with a
reason. The JSON is extracted robustly from surrounding text, scores are
clamped to 1–5 and averaged, then normalized to 0–1. If the judge fails, the
run falls back to the deterministic score alone.

**Regression gate**: `baseline.json` holds the committed current-state
aggregate from a known-good run. `make eval` exits non-zero if the new
current-state aggregate falls more than `--tolerance` (default 0.05) below the
baseline. Other tasks use `baseline.<task>.json` if present; until a dedicated
baseline is committed, the gate is skipped after scoring.

## Cost and time per run

Every run records `wall_seconds` (wall-clock time around the agent
subprocess), `cost_usd`, and `model` in each fixture's `score.json` and in the
cross-fixture `results/latest.json` (per-fixture plus `wall_seconds_total` and
`cost_usd_total`).

- **`wall_seconds`** is always measured, for any backend.
- **`cost_usd`** and **`tokens`** (`input`, `output`, `cache_read`,
  `reasoning`) come from the agent's own usage report, via a JSON sidecar
  file: the runner exports `BENCH_USAGE_FILE=<path>` before launching the
  agent subprocess, and a wrapper that knows its own exact usage (e.g.
  `scripts/omp-runner.sh`) writes `{"cost_usd": ..., "input_tokens": ...,
  "output_tokens": ..., "cache_read_tokens": ..., "reasoning_tokens": ...,
  "turns": ...}` there. If the file is absent (`codex`/`claude` backends, or a
  custom wrapper that doesn't support it), `cost_usd` and `tokens` are both
  `null`.
- **`model`** comes from `--model <id>` (or `MODEL=` in `make eval`), which is
  also exported to the agent subprocess as `BENCH_MODEL`. Default `null`.

**omp (oh-my-pi) as a custom backend**, using OpenRouter:

```bash
export OPENROUTER_API_KEY=...   # or put it in a git-ignored .env
make eval TASK=implementation AGENT=custom AGENT_CMD=$PWD/scripts/omp-runner.sh MODEL=z-ai/glm-5.3
```

The path must be absolute: the runner launches the custom agent command with
`cwd` set to a temporary per-fixture workspace, so a relative path like
`./scripts/omp-runner.sh` fails with "custom agent command not found".

`scripts/omp-runner.sh` requires `BENCH_MODEL` (or `OMP_MODEL`) and
`OPENROUTER_API_KEY`, and sources a `.env` file next to the repo if present.
See the script header for the OpenRouter model-id form (`openrouter/<vendor>/<model>`
confirmed; a bare `vendor/model` id is untested here).

**Provider pinning inside OpenRouter** (which upstream host serves a model,
e.g. Together vs Novita): `omp` only exposes OpenRouter's own routing-variant
suffixes (`:nitro`, `:floor`, `:online`, `:exacto`, via
`providers.openrouterVariant` or appended to the model id) — there is no
CLI flag or env var to pin a specific named provider. Pin a provider in your
OpenRouter account settings (Provider Preferences > allowed providers)
instead.

## Results (real run)

Reference run on 2026-07-07 with Claude Code CLI 2.1.201 (subscription, no API
key). The default harness backend for new runs is Codex CLI.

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

A later multi-task run (2026-07-08, two custom-CLI agents via local wrappers)
exercised all four tasks end-to-end. On the planning tasks the deterministic
score finally left the ceiling (0.75–0.92): both agents consistently missed
explicit minimality boundaries and constraint statements (`no database`,
`preserve existing HTTP API`) while scoring 0.98–1.0 on `implementation` from a
prepared plan. With one run per task the two agents were statistically
indistinguishable; comparing agents properly needs 3–5 repeats and a fixed
`--judge-agent`.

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
- The negation guard is a bounded-window heuristic; contrived sentences can
  fool it in both directions.
- `solution-design` and `planf3` scoring check contract facts, not exact prose
  or a single mandated implementation strategy.
- `implementation` scoring is static over the captured diff and final source
  snapshot. It can reward tests the agent adds, but the harness itself does not
  execute fixture tests during scoring.
- Two tiny fixtures measure basic competence, not large-repo behavior
  (subagent delegation, focus handling, monorepos).
- The CI workflow (`.github/workflows/eval.yml`) is a `workflow_dispatch`-only
  stub, disabled with `if: false`; running it in CI would require
  non-interactive agent auth, which is deliberately not set up.

## License

MIT. The vendored `planf3` skill is derived from
[disler/planf3](https://github.com/disler/planf3) (MIT) — see `LICENSE`.
