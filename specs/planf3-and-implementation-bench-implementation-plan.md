# Implementation plan: PlanF3 and Implementation Bench

# Block 1. For the human

## 1. In short

Status: `BUILD_COMPLETE`.

Добавлены два независимых benchmark task:

- `planf3`: получает подготовленный `SOLUTION.md` и оценивает созданный implementation plan.
- `implementation`: получает подготовленные `SOLUTION.md` и approved plan, запускает агента на fixture repo и оценивает captured diff + final source snapshot.

Задачи не образуют pipeline: плохой `SOLUTION.md` или плохой план из одного этапа не подмешивается в следующий этап.

## 2. What will be done

- Завендорить `vendor/skills/planf3/`.
- Добавить `PlanF3Task` и `ImplementationTask` в `bench/tasks.py`.
- Научить runner готовить task-specific workspace inputs и собирать не только Markdown output, но и implementation diff/snapshot.
- Добавить scorer functions и judge rubrics для `planf3` и `implementation`.
- Добавить per-fixture inputs/truth для `mini-api` и `mini-cli`.
- Обновить README и offline tests.

## 3. What we are not doing

- Не строим chained pipeline `CURRENT_STATE.md -> SOLUTION.md -> plan -> implementation`.
- Не запускаем тесты/eval в этом проходе.
- Не тестируем Claude.
- Не добавляем baseline files для новых задач.
- Не угадываем отдельный implementation skill: task работает как generic agent implementation; custom wrapper может использовать любой локальный skill внутри себя.
- Не добавляем зависимости, YAML config, provider registry или Pi-specific код.

## 4. Risks

- Implementation scoring пока static: он проверяет diff/snapshot, но сам harness не исполняет fixture tests.
- У implementation task нет отдельного skill source; это осознанный generic task, пока не указан конкретный implementation skill.
- New truth files substring-based, поэтому их нужно расширять при появлении валидных альтернативных реализаций.
- Result artifact для implementation больше обычного Markdown, потому что содержит diff и final source snapshots.

## 5. How to verify

По текущему пользовательскому ограничению эти команды не запускались:

```bash
make test
make eval TASK=planf3
make eval TASK=implementation
```

Опционально позже:

```bash
make eval TASK=planf3 AGENT=claude
make eval TASK=implementation AGENT=custom AGENT_CMD="./scripts/pi-implement"
```

## 6. Readiness

Plan Readiness Gate: `PASS`.

Причина: task boundaries независимы, inputs/truth живут вне fixture repos, runner не требует новых dependencies, а implementation side effects остаются внутри временного workspace.

---

# Block 2. For the agent

## 1. Metadata

- Plan file: `specs/planf3-and-implementation-bench-implementation-plan.md`
- Plan status: `BUILD_COMPLETE`
- Existing tasks: `current-state`, `solution-design`
- New tasks: `planf3`, `implementation`
- Output for `planf3`: `specs/benchmark-implementation-plan.md`, stored as `IMPLEMENTATION_PLAN.md`
- Output for `implementation`: captured `IMPLEMENTATION_RESULT.md`
- Default backend: `codex`
- Validation status: skipped by explicit user request in this pass.

## 2. Source priority

1. User request and confirmations in this thread.
2. Existing `SOLUTION.md` and previous specs for universal backend and solution-design.
3. Existing code: `bench/tasks.py`, `bench/runner.py`, `bench/score.py`, `bench/judge.py`, `README.md`, `tests/`.
4. Local `planf3` skill at `/Users/admin/.codex/skills/planf3`.
5. Minimal sufficient change.

## 3. Authoritative requirements

| ID | Requirement | Source |
|----|-------------|--------|
| R1 | Add independent `--task planf3`. | User request |
| R2 | Add independent `--task implementation`. | User request |
| R3 | `planf3` receives prepared per-fixture `SOLUTION.md`. | Design approval |
| R4 | `implementation` receives prepared per-fixture `SOLUTION.md` and approved plan. | Design approval |
| R5 | Do not chain generated outputs across tasks in v1. | Design approval |
| R6 | Preserve Codex/Claude/custom backend support. | Existing contract |
| R7 | Do not run tests or eval in this pass. | User request |
| R8 | Do not test Claude in this pass. | User request |
| R9 | Keep new task baselines optional. | Existing baseline pattern |
| R10 | Keep fixture truth outside fixture repos. | Existing harness rule |

## 4. Minimality contract

| Category | Budget | Exceeded? | Justification |
|----------|--------|-----------|---------------|
| New dependencies | 0 | No | Stdlib only. |
| New persistent state | fixture inputs/truth only | No | Benchmark data, not runtime state. |
| New runtime subsystems | 0 | No | Existing runner loop remains. |
| New global abstractions | task hooks only | Yes, small | Needed because implementation has diff output, not a file written by the agent. |
| Baseline changes | 0 | No | Missing `baseline.<task>.json` skips gate. |
| Vendor copy | `vendor/skills/planf3/` | Yes | Required to run `planf3` task in temp workspace. |

Rejected overengineering:

- no task registry DSL;
- no YAML config;
- no pipeline orchestrator;
- no per-agent baselines;
- no Pi-specific adapter beyond existing `AGENT=custom`;
- no automatic execution of fixture tests inside scorer.

## 5. Files to change budget

| File / directory | Existing/New | Why required | Requirement | Can be avoided? |
|------------------|--------------|--------------|-------------|-----------------|
| `vendor/skills/planf3/` | New | Skill under test. | R1 | No |
| `bench/tasks.py` | Existing | Add task definitions, workspace prep, result collection. | R1-R4 | No |
| `bench/runner.py` | Existing | Route new scorers and task hooks. | R1-R4 | No |
| `bench/score.py` | Existing | Add deterministic scoring for plan and implementation. | R1-R2 | No |
| `bench/judge.py` | Existing | Use generic artifact wording. | R1-R2 | Yes, but cleaner |
| `bench/planf3_rubric.md` | New | Judge rubric for plan output. | R1 | No |
| `bench/implementation_rubric.md` | New | Judge rubric for implementation artifact. | R2 | No |
| `fixtures/*.planf3_*` | New | Inputs/truth for `planf3`. | R1,R3,R10 | No |
| `fixtures/*.implementation_*` | New | Inputs/truth for `implementation`. | R2,R4,R10 | No |
| `README.md` | Existing | User-facing task contract. | R6 | No |
| `tests/*` | Existing | Offline contract/scoring coverage. | R1-R4 | No |

Estimated handwritten LOC net: `~650-950`, excluding vendored `planf3`.

## 6. Requirement traceability

| Requirement | Implementation evidence | Validation |
|-------------|-------------------------|------------|
| R1 | `PlanF3Task`, `planf3_rubric.md`, `*.planf3_truth.json` | `make test`; `make eval TASK=planf3` |
| R2 | `ImplementationTask`, `implementation_rubric.md`, `*.implementation_truth.json` | `make test`; `make eval TASK=implementation` |
| R3 | `PlanF3Task.prepare_workspace()` writes `SOLUTION.md` | `tests/test_tasks.py` |
| R4 | `ImplementationTask.prepare_workspace()` writes `SOLUTION.md` + plan | `tests/test_tasks.py` |
| R5 | No task calls another task output | Code review |
| R6 | Existing `AGENT=` plumbing unchanged | `tests/test_runner_codex.py` |
| R7 | No validation commands run in this pass | Final report |
| R8 | No Claude command run | Final report |
| R9 | Existing `baseline_path_for_task()` pattern used | `tests/test_runner_codex.py` |
| R10 | New truth/input files are outside fixture dirs | File layout review |

## 7. Operation semantics

`planf3`:

- Input: fixture repo + injected `SOLUTION.md`.
- Operation: selected backend applies vendored `planf3`.
- Output: `specs/benchmark-implementation-plan.md`.
- Missing output: runner fails the fixture.
- Side effects allowed: only plan file under `specs/`.

`implementation`:

- Input: fixture repo + injected `SOLUTION.md` + injected approved plan.
- Operation: selected backend changes fixture source/tests according to plan.
- Output: runner captures `IMPLEMENTATION_RESULT.md` from `git diff --binary` and final source snapshots.
- Empty diff: runner fails the fixture.
- Side effects allowed: source/test/doc changes inside temp fixture workspace only.

## 8. State lifecycle

- Fixture inputs are copied into the temp workspace before the baseline git commit.
- Generated task outputs are created after the baseline commit.
- Result artifacts are copied into `results/<fixture>/<timestamp>/`.
- `results/latest.json` points at the latest aggregate, as before.
- No production, cloud, global config, or persistent external state is touched.

## 9. Implementation phases

### Phase 1: Task model `[x]`

- Add task hooks for `prepare_workspace()` and `collect_result()`.
- Add `PlanF3Task`.
- Add `ImplementationTask`.

### Phase 2: Runner and scoring `[x]`

- Install skill only when task has `skill_src`.
- Route deterministic scoring by task name.
- Capture implementation diff/snapshot.
- Add `score_planf3()` and `score_implementation()`.

### Phase 3: Inputs, truth, rubrics `[x]`

- Add planf3 and implementation inputs/truth for `mini-api` and `mini-cli`.
- Add task-specific rubrics.
- Vendor `planf3`.

### Phase 4: Docs and tests `[x]`

- Update README.
- Add offline contract/scoring tests.
- Do not run tests in this pass.

## 10. Validation commands

Deferred by explicit user request:

```bash
make test
make eval TASK=planf3
make eval TASK=implementation
```

## 11. Stop conditions

Stop if:

- a real implementation skill path becomes mandatory but remains unknown;
- runner must execute production/network/deploy actions;
- new dependencies are required;
- task output needs chained outputs from another generated run;
- actual diff exceeds this plan by 2x without approval.

## 12. Verifier/review policy

- Required later: offline tests first (`make test`).
- Then run `planf3` and `implementation` with Codex.
- Claude remains optional and explicitly skipped in this pass.
- Review focus: task isolation, output capture correctness, scorer field names, fixture truth leakage, and static implementation scoring limitations.

## 13. Final report format

Report:

- `git diff --stat`;
- what changed;
- validation status and skipped commands;
- "Что проверить на ревью" with concrete risks;
- confirm no tests/eval/Claude commands were run.

## 14. Amendments

- If user provides a concrete implementation skill path later, add it as a vendored optional task skill or custom wrapper contract without changing `implementation` fixture independence.
