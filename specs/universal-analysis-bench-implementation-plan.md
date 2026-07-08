# Implementation plan: Universal Analysis Bench

# Block 1. For the human

## 1. In short

Статус: `BUILD_COMPLETE`.

План компилирует утвержденный `SOLUTION.md` в минимальную реализацию: текущий bench продолжает проверять только задачу `current-state` (`codebase-analysis -> CURRENT_STATE.md`), но агентный backend становится выбираемым: `codex`, `claude`, `custom`.

## 2. What will be done

- Добавить узкий backend layer для запуска agent CLI без provider registry и без новой конфигурационной системы.
- Вынести `current-state` task contract отдельно от `runner.py`, чтобы позже можно было добавить `solution-design`, `plan`, `implementation`.
- Вернуть `claude -p` как built-in backend.
- Сохранить текущий `codex exec` как default.
- Добавить `custom --agent-cmd` для Pi/DeepSeek wrapper-ов без Pi-specific интеграции.
- Обновить `Makefile` и `README.md`.
- Проверить `make test`, `make eval`, и по возможности `make eval AGENT=claude`.

## 3. What we are not doing

- Не добавляем `solution-design` / `SOLUTION.md` benchmark.
- Не добавляем `planf3` benchmark.
- Не запускаем actual implementation benchmark.
- Не делаем Pi/OpenRouter provider integration.
- Не меняем `baseline.json`.
- Не добавляем per-agent baselines.
- Не чистим старые generated `results/` директории в рамках этого плана.

## 4. Risks

- `claude` end-to-end может упереться в session/subscription limit; это не блокирует unit wiring, но должно быть честно отражено.
- `custom --agent-cmd` не гарантирует judge JSON; при failure judge остается best-effort и final score падает на deterministic-only.
- Слишком широкий adapter layer легко превратить в plugin platform. Это запрещено планом: только три backend-а из `SOLUTION.md`.
- Старые untracked result dirs могут шуметь в `git status`; build не должен их удалять или использовать как источник истины.

## 5. How to verify

Обязательные проверки:

```bash
make test
make eval
```

Дополнительная проверка при доступной Claude-сессии:

```bash
make eval AGENT=claude
```

Если Claude недоступен, нужно сохранить точный stderr/stdout blocker в финальном отчете.

## 6. Readiness

Plan Readiness Gate: `PASS`.

Причина: все material requirements из `SOLUTION.md` имеют фазу, validation command и observable pass condition; новых архитектурных решений сверх `SOLUTION.md` не добавлено.

---

# Block 2. For the agent

## 1. Metadata

- Plan file: `specs/universal-analysis-bench-implementation-plan.md`
- Source solution: `SOLUTION.md`
- Source solution status: `READY_FOR_PLANF3`
- Plan status: `BUILD_COMPLETE`
- Target task: `current-state`
- Target default backend: `codex`
- Language: Russian prose; file names, commands, APIs, statuses, code identifiers stay English.
- Current dirty tree note: existing unrelated/generated `results/` dirs and previous bench edits may already be present. Do not delete or revert them unless explicitly instructed.

## 2. Source priority

1. User request in this thread.
2. `SOLUTION.md`.
3. This plan.
4. Existing `bench/runner.py`, `bench/judge.py`, `bench/score.py`, `tests/`, `README.md`, `Makefile`.
5. Local style and Python stdlib patterns.

If this plan conflicts with `SOLUTION.md`, stop with `BLOCKED_FOR_SOLUTION_AMENDMENT`.

## 3. Authoritative requirements

| ID | Requirement | Source |
|----|-------------|--------|
| R1 | Support `--agent codex`, defaulting to current `codex exec` behavior. | `SOLUTION.md` Built-in Backends / CLI Contract |
| R2 | Support `--agent claude` using the previous `claude -p` behavior and `.claude/skills/codebase-analysis`. | `SOLUTION.md` Built-in Backends |
| R3 | Support `--agent custom --agent-cmd "<cmd>"` with prompt on stdin and cwd set to fixture workspace. | `SOLUTION.md` custom |
| R4 | Keep only one task in v1: `--task current-state`. | `SOLUTION.md` Task Contract |
| R5 | Preserve `make eval` and `make eval-one FIXTURE=mini-api`, defaulting to Codex. | `SOLUTION.md` CLI Contract |
| R6 | Keep judge best-effort and use the selected backend by default. | `SOLUTION.md` Judge Contract |
| R7 | Do not change scoring formula or `baseline.json`. | `SOLUTION.md` Scoring and Baseline |
| R8 | Add tests before implementation for backend commands, skill installation, custom validation, and default behavior. | `SOLUTION.md` Testing Strategy |
| R9 | Do not implement future tasks (`solution-design`, `plan`, `implementation`). | `SOLUTION.md` Non-goals / Future Tasks |
| R10 | Error messages must name backend and include useful stderr/stdout context. | `SOLUTION.md` Error Handling |

## 4. Minimality contract

| Category | Budget | Exceeded? | Justification |
|----------|--------|-----------|---------------|
| New dependencies | 0 | No | Python stdlib is enough. |
| New persistent state | 0 | No | No new caches, registries, baseline stores, or config files. |
| New subsystems/workers/schedulers | 0 | No | Agent backends are local command adapters only. |
| New global abstractions | 2 files max | No | `bench/agents.py` and `bench/tasks.py` are explicitly required by `SOLUTION.md`. |
| New docs | README plus this plan only | No | README documents usage; plan is requested artifact. |
| New test framework | 0 | No | Continue using pytest. |

Rejected overengineering:

- no plugin registry;
- no YAML/TOML agent config;
- no per-agent baselines;
- no Pi provider policy code;
- no task stubs that do nothing;
- no CI auth changes;
- no cleanup/migration of historical results.

## 5. Files to change budget

| File / directory | Existing/New | Why required | Requirement | Can be avoided? |
|------------------|--------------|--------------|-------------|-----------------|
| `bench/agents.py` | New | Encapsulate `codex`, `claude`, `custom` command behavior and skill install paths. | R1, R2, R3, R6, R10 | No; `SOLUTION.md` calls for backend layer. |
| `bench/tasks.py` | New | Own `current-state` prompt, output file, skill source, result artifact contract. | R4, R9 | No; prevents runner from staying hardwired to one task. |
| `bench/runner.py` | Existing | Select task/backend, keep fixture loop and result aggregation. | R1-R5, R7, R10 | No. |
| `bench/judge.py` | Existing | Run judge through selected backend and keep JSON extraction. | R6, R10 | No. |
| `Makefile` | Existing | Expose `AGENT`, `TASK`, `AGENT_BIN`, `AGENT_CMD` while preserving defaults. | R5 | No. |
| `README.md` | Existing | Document universal agent usage and current task boundary. | R1-R9 | No. |
| `tests/test_agents.py` | New | Unit tests for backend command construction and skill installation. | R1, R2, R3, R8, R10 | No. |
| `tests/test_runner_codex.py` | Existing/untracked | Keep or adapt existing Codex regression tests if useful. | R1, R5, R8 | Maybe; may be superseded by `tests/test_agents.py`, but do not delete unless redundant. |
| `tests/test_score.py` | Existing | Should not need changes unless refactor breaks imports. | R7 | Yes; avoid changes unless necessary. |

Estimated LOC net: `~320-480` excluding generated `results/`.

Build stop rule: if actual diff exceeds `~960` net LOC or more than 16 touched source/test/doc files, stop and show `git diff --stat`.

## 6. Requirement traceability

| Requirement | Implementation phase | Validation | Pass condition |
|-------------|----------------------|------------|----------------|
| R1 | Phase 1, Phase 3 | `pytest tests/test_agents.py -q`; `make eval` | Codex command matches proven shape; default eval passes. |
| R2 | Phase 1, Phase 3 | `pytest tests/test_agents.py -q`; optional `make eval AGENT=claude` | Claude command and `.claude` skill install are correct; e2e passes or blocker reported. |
| R3 | Phase 1, Phase 3 | `pytest tests/test_agents.py -q` | Custom command requires `--agent-cmd`, uses stdin, cwd workspace, and compatibility skill paths. |
| R4 | Phase 2 | `pytest tests/ -q` | `--task current-state` exists; unknown tasks fail clearly. |
| R5 | Phase 3, Phase 4 | unit tests for Make variable construction plus real `make eval` | Existing make targets still run. |
| R6 | Phase 3 | `pytest tests/test_agents.py -q`; `make eval` | Judge uses selected backend and failure remains best-effort. |
| R7 | Phase 3, Phase 5 | `git diff -- baseline.json`; `make eval` | `baseline.json` unchanged; baseline gate still works. |
| R8 | Phase 1 first | Red/green pytest runs | New tests fail before implementation and pass after. |
| R9 | All phases | `rg -n "solution-design|planf3|implementation" bench tests README.md` | Only docs/future-task mentions, no executable task implementation. |
| R10 | Phase 1, Phase 3 | targeted tests with fake non-zero process | Errors include backend name and useful command output. |

## 7. Operation semantics

### Operation: run fixture with selected backend

- Inputs: fixture name, task name, backend name, optional agent binary, optional custom command, timeout.
- Preconditions: fixture exists; ground truth exists; backend command is available or custom command is supplied.
- Postcondition: result directory contains `CURRENT_STATE.md` and `score.json`, or runner exits with clear error.
- Repeat/retry/concurrency: repeated runs create timestamped directories; no shared mutable state except `results/latest.json` after aggregate write. No parallel fixture execution in this plan.
- Missing-target behavior: unknown fixture/task/backend exits before model run.
- Partial failure: generation failure aborts current eval; judge failure logs and falls back deterministic-only.
- Auth/safety: no production, cloud write, payment, deploy, or external system mutation is performed by harness itself; backend CLI may use user-local auth.
- Observable result: stdout shows fixture status, scores, aggregate, and baseline gate.

### Operation: install skill into temporary workspace

- Inputs: workspace path, `vendor/skills/codebase-analysis`.
- Preconditions: skill source exists.
- Postcondition: backend-specific skill path exists.
- Repeat/retry/concurrency: temp workspace is new per fixture; copy is deterministic.
- Missing-target behavior: missing skill source raises before model run.
- Partial failure: copy failure aborts fixture with filesystem error.
- Auth/safety: copies only local files into temp workspace.
- Observable result: tests assert expected `SKILL.md` paths.

### Operation: run judge

- Inputs: report text, rubric text, selected backend.
- Preconditions: report exists.
- Postcondition: normalized judge dict is returned, or failure is logged and ignored by runner.
- Repeat/retry/concurrency: no retry in v1.
- Missing-target behavior: backend missing causes judge failure message; fixture still scores deterministic-only.
- Partial failure: malformed JSON raises inside judge path and is caught by runner.
- Auth/safety: no workspace writes required for judge.
- Observable result: `score.json` has `judge` object or `null`.

## 8. State lifecycle

| State/artifact | Creation | Update | Deletion | Owner changes | Rollback/cleanup | Source of truth |
|----------------|----------|--------|----------|---------------|------------------|-----------------|
| Temp fixture workspace | Created per fixture in `tempfile.TemporaryDirectory()` | Backend installs skill; agent writes output | Deleted automatically by context manager | None | Automatic temp cleanup | Fixture source + backend output |
| `results/<fixture>/<timestamp>/CURRENT_STATE.md` | Written after generation | Never updated in same run | Not deleted by this plan | None | Manual only, outside plan | Agent output |
| `results/<fixture>/<timestamp>/score.json` | Written after scoring | Never updated in same run | Not deleted by this plan | None | Manual only, outside plan | Scorer/judge result |
| `results/latest.json` | Existing aggregate file | Updated after full runner aggregate | Not deleted | None | Can be restored from git if tracked | Latest successful runner aggregate |
| `baseline.json` | Existing tracked baseline | Not changed | Not deleted | None | No rollback needed | Committed baseline |

No new persistent state is introduced.

## 9. Implementation phases

### Phase 1: Backend adapter tests and implementation `[x]`

Goal: define the smallest executable backend layer for `codex`, `claude`, and `custom`.

Allowed files:

- `bench/agents.py`
- `tests/test_agents.py`
- optionally `tests/test_runner_codex.py`

Forbidden changes:

- no `runner.py` fixture loop rewrite yet;
- no README changes;
- no real CLI model calls in tests.

Tasks:

1. Write failing tests in `tests/test_agents.py`:
   - `CodexBackend.install_skill()` creates `.codex/skills/codebase-analysis/SKILL.md`;
   - `CodexBackend.run()` builds `codex --ask-for-approval never exec --cd <workspace> --sandbox workspace-write --ephemeral --color never -`;
   - `ClaudeBackend.install_skill()` creates `.claude/skills/codebase-analysis/SKILL.md`;
   - `ClaudeBackend.run()` builds `claude -p <prompt> --permission-mode acceptEdits --allowedTools ...`;
   - `CustomBackend` installs both `.codex` and `.claude` skill paths;
   - `CustomBackend` rejects missing `agent_cmd`;
   - non-zero backend process errors include backend name.
2. Run:

   ```bash
   python3 -m pytest tests/test_agents.py -q
   ```

   Expected before implementation: failures for missing `bench.agents`.
3. Implement minimal `bench/agents.py`.
4. Re-run:

   ```bash
   python3 -m pytest tests/test_agents.py -q
   ```

   Expected after implementation: pass.

Verifier focus:

- Commands match `SOLUTION.md`.
- No provider registry or config file appears.
- Tests do not invoke real Codex/Claude/Pi.

Exit criteria:

- Phase tests pass.
- `bench/agents.py` has no dependency beyond stdlib.

### Phase 2: Current-state task boundary `[x]`

Goal: move prompt/output/skill contract into a single current-state task without implementing future tasks.

Allowed files:

- `bench/tasks.py`
- `tests/test_agents.py` or a small `tests/test_tasks.py` if cleaner
- `bench/runner.py` only for imports if required by tests

Forbidden changes:

- no `solution-design`, `plan`, or `implementation` executable task;
- no new scoring model;
- no `baseline.json` change.

Tasks:

1. Write failing tests for:
   - `get_task("current-state")` returns task with `output_file == "CURRENT_STATE.md"`;
   - unknown task raises a clear error listing `current-state`;
   - prompt mentions backend-specific skill location for `codex`;
   - prompt mentions `.claude/skills/codebase-analysis` for `claude`;
   - custom prompt mentions both compatibility paths.
2. Run targeted tests and confirm red.
3. Implement `bench/tasks.py` with only `CurrentStateTask`.
4. Re-run targeted tests and confirm green.

Verifier focus:

- No future task stub exists.
- Prompt still preserves existing behavioral contract: English `CURRENT_STATE.md`, FACT/INFERENCE/UNKNOWN, no source edits except output.

Exit criteria:

- Targeted task tests pass.

### Phase 3: Runner and judge refactor `[x]`

Goal: wire CLI selection into existing fixture loop while preserving result format.

Allowed files:

- `bench/runner.py`
- `bench/judge.py`
- `tests/test_agents.py`
- `tests/test_runner_codex.py`

Forbidden changes:

- no score weight changes;
- no `baseline.json` changes;
- no result cleanup.

Tasks:

1. Add failing tests for CLI/default behavior:
   - default args select `task=current-state`, `agent=codex`;
   - `--agent claude` uses `ClaudeBackend`;
   - `--agent custom` without `--agent-cmd` exits before fixture execution;
   - `--codex-bin` compatibility either maps to `--agent-bin` or is removed with tests adjusted to documented CLI.
2. Refactor `_prepare_workspace()` so backend installs the skill.
3. Replace `_run_codex()` with backend-agnostic generation call.
4. Update `run_fixture()` signature to accept task and backend.
5. Update `judge.py` to accept backend object or backend runner function.
6. Preserve existing `score.json` and `results/latest.json` schema.
7. Run:

   ```bash
   python3 -m pytest tests/ -q
   ```

Verifier focus:

- `results/latest.json` schema unchanged.
- Existing Codex command shape unchanged.
- Judge failure remains best-effort.
- Error output names backend and fixture.

Exit criteria:

- All pytest tests pass.

### Phase 4: Makefile and README `[x]`

Goal: expose universal backend usage without overstating future task support.

Allowed files:

- `Makefile`
- `README.md`

Forbidden changes:

- no CI workflow;
- no docs claiming `solution-design`/`plan`/`implementation` are implemented;
- no Pi command claimed as known.

Tasks:

1. Update `Makefile` variables:

   ```make
   AGENT ?= codex
   TASK ?= current-state
   AGENT_BIN ?=
   AGENT_CMD ?=
   ```

2. Pass variables to `bench/runner.py` without breaking:

   ```bash
   make eval
   make eval-one FIXTURE=mini-api
   ```

3. Update README:
   - describe universal agent backend;
   - document `codex`, `claude`, `custom`;
   - document `--task current-state`;
   - explicitly state `SOLUTION.md`/plan/implementation eval are future task types;
   - document `make eval AGENT=claude`;
   - document `make eval AGENT=custom AGENT_CMD="./scripts/pi-current-state"`;
   - keep requirements honest: Codex default, Claude optional, custom wrapper user-provided.

Verifier focus:

- README does not invent exact Pi CLI.
- Historical results remain clearly historical.

Exit criteria:

- `rg -n "solution-design|planf3|implementation" README.md bench tests` shows only non-goal/future-task mentions, not implemented task claims.

### Phase 5: Final verification `[x]`

Goal: prove default behavior still works and optional Claude path is wired.

Allowed files:

- no edits unless fixing verified failures.

Tasks:

1. Run:

   ```bash
   make test
   ```

   Expected: all pytest tests pass.
2. Run:

   ```bash
   make eval
   ```

   Expected: Codex default full run completes; `results/latest.json` updates; baseline gate passes or real regression is reported.
3. Run if local Claude session is available:

   ```bash
   make eval AGENT=claude
   ```

   Expected: full run completes or exact external blocker is captured.
4. Check:

   ```bash
   git status --short --branch
   git diff --stat
   git diff -- baseline.json
   ```

   Expected: `baseline.json` unchanged; changed files match budget; generated result dirs are reported honestly.

Verifier focus:

- Default `make eval` remains green.
- Claude failure, if any, is external and exact.
- No hidden cleanup or unrelated refactor.

Exit criteria:

- Required checks have fresh outputs.

## 10. Validation commands

Primary commands:

```bash
python3 -m pytest tests/test_agents.py -q
python3 -m pytest tests/ -q
make test
make eval
```

Optional external-backend command:

```bash
make eval AGENT=claude
```

Sanity commands:

```bash
git status --short --branch
git diff --stat
git diff -- baseline.json
rg -n "solution-design|planf3|implementation" README.md bench tests
```

Expected final required status:

- pytest: exit `0`;
- `make test`: exit `0`;
- `make eval`: exit `0`; a score regression is a failed acceptance check and must be reported with artifacts;
- `baseline.json`: no diff;
- no production/cloud/deploy command run.

## 11. Stop conditions

Stop and ask before continuing if:

- actual implementation requires a new task type beyond `current-state`;
- Pi-specific CLI integration becomes necessary;
- `custom` needs a provider registry or config file;
- judge needs a separate provider selection to work;
- baseline changes appear necessary;
- diff exceeds the 2x budget;
- `SOLUTION.md` decisions are insufficient or contradictory;
- a command would perform production/cloud write, deploy, migration, real payment, or destructive cleanup;
- same error repeats twice after a fix attempt.

## 12. Verifier/review policy

Use a read-only verifier pass after Phase 3 and Phase 5.

Verifier must check:

- planned files only;
- no scope expansion into future tasks;
- backend commands match `SOLUTION.md`;
- custom command behavior is documented as wrapper contract, not Pi integration;
- tests prove behavior without invoking real external CLIs;
- `make eval` result is fresh and not copied from old `results/latest.json`.

If no isolated subagent is available, perform verifier inline as a separate read-only pass and report findings only.

## 13. Final report format

Final implementation report must include:

- `git diff --stat`;
- exact `make test` result;
- exact `make eval` aggregate from `results/latest.json`;
- Claude eval result or exact blocker;
- whether `baseline.json` changed;
- generated result directories created by the run;
- "Что проверить на ревью": 3-5 concrete risks.

## 14. Amendments

No amendments currently required.

Plan Challenger inline result:

- PASS: requirements from `SOLUTION.md` are represented.
- PASS: no design decision is deferred to builder except exact Pi command, which remains non-goal and custom-wrapper responsibility.
- PASS: validation commands are reproducible for default Codex path.

Lean Plan Challenger inline result:

- PASS: no dependency, provider registry, plugin system, per-agent baseline, CI auth, or Pi-specific integration added.
- PASS: `bench/agents.py` and `bench/tasks.py` are justified by `SOLUTION.md`.
- PASS: docs limited to usage/contract.

Plan Readiness Gate:

- Traceability gate: PASS.
- Design boundary gate: PASS.
- Minimality gate: PASS.
- Operation semantics gate: PASS.
- State lifecycle gate: PASS.
- Executable validation gate: PASS.
- Command sanity gate: PASS.
- Scope gate: PASS.

Plan readiness result: `PASS`; build status: `BUILD_COMPLETE`.
