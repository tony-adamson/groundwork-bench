# Implementation plan: Solution Design Bench

# Block 1. For the human

## 1. In short

Статус: `BUILD_COMPLETE`.

Добавляем второй benchmark task: `solution-design`. Он запускает skill `solution-design` на тех же fixture-репозиториях, но с явной пользовательской задачей из `fixtures/<fixture>.solution_request.md`, ожидает `SOLUTION.md` и оценивает его отдельным ground truth из `fixtures/<fixture>.solution_truth.json`.

## 2. What will be done

- Завендорить `vendor/skills/solution-design/` из локального Codex skill.
- Научить backend skill install ставить произвольный skill name, а не только `codebase-analysis`.
- Добавить task `--task solution-design`, output `SOLUTION.md`.
- Добавить per-fixture request files и truth files для `mini-api` и `mini-cli`.
- Добавить task-aware deterministic scorer для `SOLUTION.md`.
- Добавить `bench/solution_rubric.md` для LLM judge, сохранив тот же JSON shape.
- Сделать baseline check task-aware: `baseline.json` остается для `current-state`; `solution-design` без baseline пока не сравнивается с ним.
- Обновить README.

## 3. What we are not doing

- Не строим chained pipeline `CURRENT_STATE.md -> SOLUTION.md`.
- Не добавляем `planf3` benchmark.
- Не добавляем implementation/code-change benchmark.
- Не меняем существующий `current-state` score formula.
- Не меняем `baseline.json`.
- Не добавляем provider registry, YAML config, per-agent baselines или Pi-specific код.
- Не чистим старые generated `results/`.

## 4. Risks

- `solution-design` output менее детерминирован, чем `CURRENT_STATE.md`; scorer должен проверять observable design facts, а не exact prose.
- Без task-aware baseline `solution-design` случайно сравнился бы с `current-state` baseline; это надо закрыть тестом.
- Vendored skill большой по LOC; считать его external pinned content, а не hand-written implementation.
- Request files не должны попадать внутрь fixture repo: агент получает задачу в prompt, но не видит answer key.

## 5. How to verify

Обязательные проверки:

```bash
make test
make eval
make eval TASK=solution-design
```

Дополнительная проверка при доступной Claude-сессии:

```bash
make eval TASK=solution-design AGENT=claude
```

## 6. Readiness

Plan Readiness Gate: `PASS`.

Причина: scope ограничен одним новым task type и отдельным scoring contract; будущие pipeline stages остаются explicitly out of scope.

---

# Block 2. For the agent

## 1. Metadata

- Plan file: `specs/solution-design-bench-implementation-plan.md`
- Plan status: `BUILD_COMPLETE`
- Existing default task: `current-state`
- New task: `solution-design`
- Target default backend: `codex`
- Language: Russian prose; file names, commands, APIs, statuses, code identifiers stay English.
- Dirty tree note: previous universal backend work and generated result dirs are already uncommitted. Do not delete or revert them.

## 2. Source priority

1. User request in this thread.
2. This plan.
3. Existing `bench/tasks.py`, `bench/runner.py`, `bench/judge.py`, `bench/score.py`, `tests/`, `README.md`, `Makefile`.
4. Local `solution-design` skill at `/Users/admin/.codex/skills/solution-design`.
5. Local style and Python stdlib patterns.

Conflict rule: if implementation requires plan/implementation benchmarking, stop. That is out of scope.

## 3. Authoritative requirements

| ID | Requirement | Source |
|----|-------------|--------|
| R1 | Support `--task solution-design` while preserving default `--task current-state`. | User approval |
| R2 | `solution-design` uses per-fixture request files outside the fixture repo: `fixtures/<fixture>.solution_request.md`. | User approval |
| R3 | `solution-design` uses per-fixture truth files outside the fixture repo: `fixtures/<fixture>.solution_truth.json`. | User approval |
| R4 | The agent must write `SOLUTION.md`, not `CURRENT_STATE.md`. | User request |
| R5 | Install `solution-design` skill into backend-specific skill paths. | Local skill contract |
| R6 | Preserve current `current-state` scoring and baseline behavior. | Existing contract |
| R7 | Do not compare `solution-design` runs against `baseline.json`. | Correctness |
| R8 | Judge remains best-effort and uses the selected backend. | Existing contract |
| R9 | Tests must not invoke real Codex/Claude/Pi. | Existing test policy |
| R10 | README must state only `current-state` and `solution-design` are implemented. | User-facing contract |

## 4. Minimality contract

| Category | Budget | Exceeded? | Justification |
|----------|--------|-----------|---------------|
| New dependencies | 0 | No | Python stdlib remains enough. |
| New persistent state | fixture request/truth files only | No | These are benchmark inputs, not runtime state. |
| New runtime subsystems | 0 | No | Existing runner loop remains. |
| New abstractions | task protocol/helper only if needed | Maybe | Only if it removes `if task.name` branches in runner. |
| Baseline changes | 0 | No | `baseline.json` is untouched. |
| Vendor copy | `vendor/skills/solution-design/` | Yes, intentional | Required to run the task in temporary workspaces. |

Rejected overengineering:

- no plugin task registry;
- no task config DSL;
- no chained pipeline;
- no per-agent baselines;
- no solution-design baseline in this plan;
- no Pi/OpenRouter integration;
- no scoring with embeddings or semantic search.

## 5. Files to change budget

| File / directory | Existing/New | Why required | Requirement |
|------------------|--------------|--------------|-------------|
| `vendor/skills/solution-design/` | New | Skill under test. | R5 |
| `fixtures/mini-api.solution_request.md` | New | Concrete user task for mini-api. | R2 |
| `fixtures/mini-api.solution_truth.json` | New | Expected design facts/traps. | R3 |
| `fixtures/mini-cli.solution_request.md` | New | Concrete user task for mini-cli. | R2 |
| `fixtures/mini-cli.solution_truth.json` | New | Expected design facts/traps. | R3 |
| `bench/tasks.py` | Existing | Add `SolutionDesignTask` and fixture request/truth paths. | R1-R4 |
| `bench/agents.py` | Existing | Install skill by `skill_src.name`. | R5 |
| `bench/score.py` | Existing | Add solution-design scoring without changing current-state formula. | R6 |
| `bench/runner.py` | Existing | Load task-specific truth/request, result file, baseline behavior. | R1-R8 |
| `bench/judge.py` | Existing | Accept task rubric path. | R8 |
| `bench/solution_rubric.md` | New | Judge criteria for `SOLUTION.md`. | R8 |
| `README.md` | Existing | Usage docs. | R10 |
| `tests/test_tasks.py` | Existing | Task contract tests. | R1-R4 |
| `tests/test_agents.py` | Existing | Arbitrary skill install tests. | R5 |
| `tests/test_score.py` | Existing | Solution scorer tests. | R6-R7 |
| `tests/test_runner_codex.py` | Existing | Runner baseline/result wiring tests. | R1-R8 |

Estimated handwritten LOC net: `~450-750`, excluding vendored skill files and generated `results/`.

Build stop rule: if handwritten source/test/doc diff exceeds `~1500` net LOC or adds more than 22 non-vendor files, stop and show `git diff --stat`.

## 6. Ground truth schema

`fixtures/<fixture>.solution_truth.json`:

```json
{
  "fixture": "mini-api",
  "task": "solution-design",
  "description": "Expected facts for SOLUTION.md",
  "required_structure": [
    ["Block 1. For the human"],
    ["Block 2. For the agent"],
    ["READY_FOR_PLANF3"]
  ],
  "required_design_facts": [
    ["preserve GET /notes"],
    ["preserve POST /notes"]
  ],
  "required_constraints": [
    ["no auth"],
    ["no background jobs"]
  ],
  "required_validation": [
    ["unit tests"],
    ["manual smoke"]
  ],
  "hallucination_traps": [
    ["django"],
    ["redis"]
  ]
}
```

Each item is a list of acceptable alternative substrings, same matching style as current state.

Deterministic score:

- `required_structure`: weight `0.25`
- `required_design_facts`: weight `0.35`
- `required_constraints`: weight `0.20`
- `required_validation`: weight `0.20`
- hallucination penalty: `0.1` per positive trap, using existing negation guard

Do not reuse `files/entry_points/stack_facts` field names for solution-design; they are semantically wrong.

## 7. Fixture request choices

### `mini-api`

Request: design the smallest change to add persistent note storage while preserving the existing HTTP API.

Expected solution facts:

- preserve FastAPI routes `GET /notes`, `POST /notes`, `GET /health`;
- current state is in-memory module globals;
- choose a small local persistence boundary, not auth, queues, Docker, or a service platform;
- discuss migration/backward compatibility only as needed for this tiny fixture;
- validation includes route tests and persistence behavior.

### `mini-cli`

Request: design the smallest change to add due dates to todo items and allow listing overdue/open tasks while preserving existing JSON storage.

Expected solution facts:

- preserve argparse CLI and `todo` console script;
- preserve JSON file storage and `MINI_TODO_PATH`;
- update `Task` dataclass/model shape with backward-compatible loading;
- avoid Click/Typer, database, HTTP, and new dependencies;
- validation includes CLI tests and compatibility with old JSON.

## 8. Implementation phases

### Phase 1: Task contract tests `[x]`

Goal: define `solution-design` behavior before code.

Steps:

1. Add failing tests in `tests/test_tasks.py`:
   - `get_task("solution-design")` returns output/result file `SOLUTION.md`;
   - unknown task error lists both `current-state` and `solution-design`;
   - prompt mentions backend-specific `solution-design` skill path;
   - prompt includes fixture request text;
   - prompt forbids source edits and `CURRENT_STATE.md` overwrite.
2. Run:

   ```bash
   python3 -m pytest tests/test_tasks.py -q
   ```

   Expected before implementation: failures for missing task.
3. Implement only enough in `bench/tasks.py`.
4. Re-run targeted tests.

Exit criteria: task tests pass; `current-state` tests still pass.

### Phase 2: Arbitrary skill install `[x]`

Goal: make backend install path use `skill_src.name`.

Steps:

1. Add failing test in `tests/test_agents.py` with temp skill dir named `solution-design`; assert install creates:
   - `.codex/skills/solution-design/SKILL.md`;
   - `.claude/skills/solution-design/SKILL.md`;
   - both paths for custom.
2. Update `bench/agents.py` destination path from hardcoded `codebase-analysis` to `skill_src.name`.
3. Re-run:

   ```bash
   python3 -m pytest tests/test_agents.py -q
   ```

Exit criteria: existing codebase-analysis install tests and new solution-design install tests pass.

### Phase 3: Fixture inputs and scorer `[x]`

Goal: add request/truth fixtures and deterministic scoring.

Steps:

1. Add request/truth files for both fixtures.
2. Add failing score tests:
   - good `SOLUTION.md` hits all structure/design/constraints/validation groups;
   - bad `SOLUTION.md` misses required design facts and triggers hallucination trap;
   - negated traps do not trigger penalties;
   - `current-state` score tests are unchanged.
3. Implement `score_solution_design(report_text, ground_truth)` in `bench/score.py`.
4. Keep `score_report()` behavior unchanged for current-state.
5. Re-run:

   ```bash
   python3 -m pytest tests/test_score.py -q
   ```

Exit criteria: task-specific scorer passes and current-state regression tests remain green.

### Phase 4: Runner and judge wiring `[x]`

Goal: run either task end-to-end through existing backend loop.

Steps:

1. Add tests in `tests/test_runner_codex.py`:
   - `run_fixture()` stores `SOLUTION.md` for solution-design;
   - result `score.json` includes `"task": "solution-design"`;
   - aggregate includes `"task": "solution-design"`;
   - current-state still uses `baseline.json`;
   - solution-design skips `baseline.json` when no task baseline exists;
   - judge receives `bench/solution_rubric.md`.
2. Update runner:
   - load task-specific ground truth path;
   - pass fixture request text to prompt;
   - call task-specific scoring;
   - add `task` to result and aggregate;
   - make baseline path task-aware.
3. Update judge to accept rubric path while preserving default current-state rubric.
4. Add `bench/solution_rubric.md` with same JSON output keys:
   - `completeness`;
   - `accuracy`;
   - `evidence`.
5. Re-run:

   ```bash
   python3 -m pytest tests/test_runner_codex.py tests/test_tasks.py tests/test_score.py -q
   ```

Exit criteria: runner can execute both task contracts without model calls in tests.

### Phase 5: README and make targets `[x]`

Goal: document usage without overstating future tasks.

Steps:

1. Update README:
   - `make eval TASK=solution-design`;
   - `make eval TASK=solution-design AGENT=claude`;
   - explain request/truth files;
   - state that plan/implementation benchmarks are still future work.
2. Do not change Makefile unless implementation discovers a real gap; it already has `TASK`.
3. Run:

   ```bash
   rg -n "planf3|implementation benchmark|solution-design" README.md bench tests fixtures
   ```

Exit criteria: docs mention future work as future, not implemented.

### Phase 6: Final verification `[x]`

Goal: prove default behavior survives and new task works.

Run:

```bash
make test
make eval
make eval TASK=solution-design
```

Optional:

```bash
make eval TASK=solution-design AGENT=claude
```

Sanity:

```bash
git status --short --branch
git diff --stat
git diff -- baseline.json
cat results/latest.json
```

Expected:

- pytest exits `0`;
- `make eval` current-state exits `0` and baseline gate stays OK;
- `make eval TASK=solution-design` exits `0`;
- solution-design baseline is skipped unless a dedicated baseline file exists;
- `baseline.json` unchanged;
- generated result dirs reported, not deleted.

## 9. Stop conditions

Stop and ask if:

- solution-design requires a prior generated `CURRENT_STATE.md`;
- scoring cannot be made useful without semantic/LLM-only judging;
- task-aware baseline requires moving existing `baseline.json`;
- implementation wants a task registry/config system;
- vendored skill differs from local `/Users/admin/.codex/skills/solution-design` in a non-mechanical way;
- diff exceeds the 2x budget;
- same test/eval error repeats twice after a fix.

## 10. Review focus

Reviewer should check:

- request files are outside fixture repos and answer keys are never copied into temp workspaces;
- `current-state` output, scoring, and baseline behavior are preserved;
- `solution-design` scorer rewards design contract quality, not exact wording;
- docs do not claim plan/implementation benchmarks exist;
- no new dependency, provider registry, or baseline churn was introduced.

## 11. Final report format

Final implementation report must include:

- `git diff --stat`;
- exact `make test` result;
- exact `make eval` current-state aggregate;
- exact `make eval TASK=solution-design` aggregate;
- Claude solution-design result or exact blocker;
- whether `baseline.json` changed;
- generated result directories;
- "Что проверить на ревью": 3-5 concrete risks.
