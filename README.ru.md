# groundwork-bench

[English](README.md) | **Русский**

Eval-харнесс для процессных скиллов [groundwork](https://github.com/tony-adamson/groundwork):

- `codebase-analysis` — создаёт `CURRENT_STATE.md`, подкреплённый доказательствами
  снимок репозитория (ключевые файлы, стек, точки входа, архитектура).
- `solution-design` — создаёт `SOLUTION.md`, минимальный дизайн одного
  конкретного изменения.
- `planf3` — строит исполнимый план реализации из готового `SOLUTION.md`.
- `implementation` — применяет готовые `SOLUTION.md` + утверждённый план;
  оценивается по итоговому диффу кода и снимку исходников.

Бенч прогоняет выбранную задачу через headless agent CLI на маленьких
синтетических fixture-репозиториях и выдаёт числовую оценку. Бэкенд по
умолчанию — Codex; поддерживаются Claude и произвольные локальные обёртки.
Смысл — **измеримое качество** и **regression gate**: когда меняется скилл,
модель или CLI, видно, просело ли качество анализа, вместо разглядывания
markdown на глаз.

## Как это работает

```
fixtures/mini-api/          синтетический FastAPI-сервис (анализируемый репозиторий)
fixtures/mini-api.ground_truth.json   ожидаемые факты, хранятся ВНЕ fixture
fixtures/mini-api.solution_request.md запрос пользователя для solution-design
fixtures/mini-api.solution_truth.json ожидаемые факты решения, ВНЕ fixture
fixtures/mini-api.planf3_solution.md  входной SOLUTION.md для planf3
fixtures/mini-api.planf3_truth.json   ожидаемые факты плана, ВНЕ fixture
fixtures/mini-api.implementation_solution.md  входной SOLUTION.md для implementation
fixtures/mini-api.implementation_plan.md      утверждённый план для implementation
fixtures/mini-api.implementation_truth.json   ожидаемые факты изменения кода
vendor/skills/codebase-analysis/      вендоренный скилл current-state
vendor/skills/solution-design/        вендоренный скилл solution-design
vendor/skills/planf3/                 вендоренный скилл planf3
vendor/claude/CLAUDE.md               вендоренный файл правил groundwork (задача implementation)
bench/runner.py             копирует fixture во временный workspace, ставит скилл
                            в путь конкретного бэкенда, запускает agent CLI,
                            собирает артефакт задачи в results/
bench/score.py              детерминированный скоринг по ground truth задачи
bench/judge.py              LLM-as-judge через выбранный бэкенд + рубрика задачи
baseline.json               закоммиченная эталонная оценка current-state; regression gate
```

Для каждой fixture раннер создаёт чистый временный workspace (тестируемый агент
никогда не видит ground truth и сам харнесс), кладёт туда только входные
артефакты задачи, инициализирует git-репозиторий и просит выбранный бэкенд
выполнить задачу. Для `current-state` агент пишет `CURRENT_STATE.md`; для
`solution-design` получает `fixtures/<fixture>.solution_request.md` в промпте и
пишет `SOLUTION.md`; для `planf3` получает готовый корневой `SOLUTION.md` и
пишет `specs/benchmark-implementation-plan.md`; для `implementation` получает
готовые `SOLUTION.md` + `specs/benchmark-implementation-plan.md`, работает под
вендоренным файлом правил groundwork — `vendor/claude/CLAUDE.md` ставится как
`CLAUDE.md` для бэкенда `claude`, харнес-агностичное подмножество
`vendor/agents/AGENTS.md` ставится как `AGENTS.md` для `codex`/`custom`; оба
исключаются из собираемого диффа и снимка — а раннер собирает `IMPLEMENTATION_RESULT.md` из диффа
workspace и финальных снимков исходников. Артефакт сохраняется в `results/<fixture>/<timestamp>/` вместе со
`score.json`; кросс-fixture агрегат — в `results/latest.json`. Обе записи
содержат поле `agent` (и `judge_agent`, если работал судья), чтобы результаты
разных бэкендов были различимы. Каталог результата создаётся только после
того, как агент выдал артефакт, — упавший или отвалившийся по таймауту прогон
не оставляет пустых каталогов.

## Требования

- Python 3.11+ (только стандартная библиотека — см. «Проектные решения» ниже).
- Локально установленный **залогиненный** `codex` CLI для бэкенда по умолчанию.
- Опционально: залогиненный `claude` CLI для `AGENT=claude`.
- Опционально: произвольная локальная обёртка для `AGENT=custom`; обёртка
  читает промпт из stdin, работает в workspace fixture, завершает работу с
  кодом `0` и пишет либо меняет артефакт задачи. Для `current-state`,
  `solution-design` и `planf3` это именованный Markdown-файл. Для
  `implementation` — изменение файлов в workspace; харнесс сам снимает git diff.
- `pytest` для офлайн-тестов.

## Быстрый старт

```bash
codex --version         # должен работать (залогиненный CLI)
make test               # офлайн-тесты скоринга, без вызовов модели
make eval               # полный прогон current-state с AGENT=codex по умолчанию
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

Эквивалентные прямые вызовы CLI:

```bash
python3 bench/runner.py --task current-state --agent codex
python3 bench/runner.py --task solution-design --agent codex
python3 bench/runner.py --task planf3 --agent codex
python3 bench/runner.py --task implementation --agent codex
python3 bench/runner.py --task current-state --agent claude
python3 bench/runner.py --task current-state --agent custom --agent-cmd "./scripts/pi-current-state"
# Судья на другом бэкенде, не совпадающем с тестируемым (убирает self-grading bias):
python3 bench/runner.py --task current-state --agent codex --judge-agent claude
```

По умолчанию судья работает на том же бэкенде, что и тестируемый агент. Флаг
`--judge-agent codex|claude|custom|none` выбирает другой бэкенд судьи; `none`
эквивалентен `--no-judge`. Для `--judge-agent custom` команда судьи передаётся
через `--judge-cmd`.

Реализованные задачи:

- `current-state` — запускает `codebase-analysis` и оценивает `CURRENT_STATE.md`.
- `solution-design` — запускает `solution-design` с per-fixture запросом
  пользователя и оценивает `SOLUTION.md`.
- `planf3` — запускает `planf3` от готового per-fixture `SOLUTION.md` и
  оценивает сгенерированный план реализации.
- `implementation` — запускает выбранного агента на готовых per-fixture
  `SOLUTION.md` и плане, затем оценивает итоговый дифф и финальный снимок
  исходников. Отдельный скилл реализации не требуется; custom-обёртка может
  использовать свой внутри.

## Скоринг

Итог по fixture = `0.7 * deterministic + 0.3 * judge`.

**Детерминированная часть** (`bench/score.py`) сверяет отчёт с ground truth
задачи нормализованным поиском подстрок (нижний регистр, схлопнутые пробелы —
устойчиво к backtick'ам, жирному тексту и таблицам). Каждый элемент ground
truth — список допустимых альтернативных формулировок.

Для `current-state`:

- `must_mention_files` — вес 0.4
- `entry_points` — вес 0.3
- `stack_facts` — вес 0.3
- `hallucination_traps` — технологии/файлы, которых в fixture НЕТ; каждое
  заявленное «присутствие» стоит фиксированный штраф 0.1. Negation guard
  (`no`, `does not use`, `absent`, ...) не штрафует отчёты, корректно
  утверждающие отсутствие технологии.

Для `solution-design`:

- `required_structure` — вес 0.25
- `required_design_facts` — вес 0.35
- `required_constraints` — вес 0.20
- `required_validation` — вес 0.20
- `hallucination_traps` — фреймворки/сервисы/требования, которым не место в
  минимальном решении; позитивные заявления стоят штраф 0.1.

Для `planf3`:

- `required_structure` — вес 0.25
- `required_requirements` — вес 0.30
- `required_minimality` — вес 0.20
- `required_validation` — вес 0.25
- `hallucination_traps` — выдуманные стеки и подсистемы, которых не должно быть
  среди принятых решений плана.

Для `implementation`:

- `required_diff` — вес 0.30
- `required_behavior` — вес 0.40
- `required_contracts` — вес 0.20
- `required_validation` — вес 0.10
- `hallucination_traps` — неуместные фреймворки, движки хранения или
  инфраструктура в итоговом коде.

**Судейская часть** (`bench/judge.py`) отправляет отчёт вместе с рубрикой
задачи (`bench/rubric.md`, `bench/solution_rubric.md`, `bench/planf3_rubric.md`
или `bench/implementation_rubric.md`) выбранному бэкенду и требует строгий
JSON: completeness, accuracy и evidence, каждый 1–5 с обоснованием. JSON
устойчиво извлекается из окружающего текста, оценки ограничиваются диапазоном
1–5, усредняются и нормализуются к 0–1. Если судья упал, прогон использует
только детерминированную оценку.

**Regression gate**: `baseline.json` хранит закоммиченный агрегат current-state
с заведомо хорошего прогона. `make eval` завершается ненулевым кодом, если
новый агрегат current-state упал ниже baseline более чем на `--tolerance`
(по умолчанию 0.05). Остальные задачи используют `baseline.<task>.json`, если
он есть; пока отдельный baseline не закоммичен, gate после скоринга
пропускается.

## Стоимость и время прогона

Каждый прогон записывает `wall_seconds` (wall-clock время вокруг подпроцесса
агента), `cost_usd` и `model` в `score.json` каждой fixture и в сквозной
`results/latest.json` (по fixture, плюс `wall_seconds_total` и
`cost_usd_total`).

- **`wall_seconds`** измеряется всегда, для любого бэкенда.
- **`cost_usd`** и **`tokens`** (`input`, `output`, `cache_read`,
  `reasoning`) берутся из собственного отчёта об использовании агента через
  JSON sidecar-файл: раннер экспортирует `BENCH_USAGE_FILE=<path>` перед
  запуском подпроцесса агента, а обёртка, знающая свой точный usage (например
  `scripts/omp-runner.sh`), пишет туда `{"cost_usd": ..., "input_tokens": ...,
  "output_tokens": ..., "cache_read_tokens": ..., "reasoning_tokens": ...,
  "turns": ...}`. Если файла нет (бэкенды `codex`/`claude` или custom-обёртка
  без такой поддержки), `cost_usd` и `tokens` — оба `null`.
- **`model`** берётся из `--model <id>` (или `MODEL=` в `make eval`) и также
  экспортируется в подпроцесс агента как `BENCH_MODEL`. По умолчанию `null`.

**omp (oh-my-pi) как custom-бэкенд** через OpenRouter:

```bash
export OPENROUTER_API_KEY=...   # или положить в .env, файл в .gitignore
make eval TASK=implementation AGENT=custom AGENT_CMD=$PWD/scripts/omp-runner.sh MODEL=z-ai/glm-5.3
```

Путь обязан быть абсолютным: раннер запускает custom-команду агента с `cwd`,
указывающим на временный per-fixture workspace, поэтому относительный путь
вроде `./scripts/omp-runner.sh` падает с "custom agent command not found".

`scripts/omp-runner.sh` требует `BENCH_MODEL` (или `OMP_MODEL`) и
`OPENROUTER_API_KEY`, и подхватывает файл `.env` рядом с репозиторием, если
он есть. Форма model-id для OpenRouter — см. заголовок скрипта
(`openrouter/<vendor>/<model>` подтверждена; голая форма `vendor/model` не
проверялась здесь).

**Пиннинг провайдера внутри OpenRouter** (какой апстрим-хост обслуживает
модель, например Together vs Novita): `omp` даёт доступ только к собственным
routing-вариантам OpenRouter (`:nitro`, `:floor`, `:online`, `:exacto` — через
`providers.openrouterVariant` или суффиксом в model-id) — CLI-флага или env
для пиннинга конкретного именованного провайдера нет. Пиннить провайдера
нужно в настройках аккаунта OpenRouter (Provider Preferences > allowed
providers).

## Результаты (реальный прогон)

Эталонный прогон 2026-07-07 на Claude Code CLI 2.1.201 (подписка, без API-ключа).
Бэкенд по умолчанию для новых прогонов — Codex CLI.

| Fixture  | Файлы | Точки входа | Факты стека | Галлюцинации | Deterministic | Judge (ср. /5) | Итог |
|----------|-------|-------------|-------------|--------------|---------------|----------------|------|
| mini-api | 4/4   | 4/4         | 5/5         | 0            | 1.0           | 5.0            | 1.0  |
| mini-cli | 4/4   | 4/4         | 5/5         | 0            | 1.0           | 5.0            | 1.0  |

Агрегат: **1.0** (закоммичен как `baseline.json`).

Идеальный балл на этих fixtures ожидаем: они крошечные (по 7 файлов) и хорошо
документированы, поэтому измеряют базовую компетентность и устойчивость к
галлюцинациям, а не потолок скилла. Ранний прогон, кстати, вскрыл баг матчера:
корректное «does not use ... ORMs/databases» штрафовалось как галлюцинация,
потому что отрицание оказалось за пределами окна guard'а (исправлено,
регрессионный тест в `tests/test_score.py`).

Более поздний мульти-задачный прогон (2026-07-08, два custom-CLI агента через
локальные обёртки) прогнал все четыре задачи end-to-end. На планирующих задачах
детерминированная оценка наконец ушла с потолка (0.75–0.92): оба агента
систематически пропускали явные границы минимальности и ограничения
(`no database`, `preserve existing HTTP API`), при этом набирая 0.98–1.0 на
`implementation` по готовому плану. При одном прогоне на задачу агенты
статистически неразличимы; для честного сравнения нужны 3–5 повторов и
фиксированный `--judge-agent`.

## Проектные решения

- **JSON вместо YAML для ground truth.** Задача допускала stdlib + PyYAML;
  PyYAML на этой машине не установлен, поэтому ground truth в JSON, а харнесс
  на 100% стандартная библиотека. Без venv, без зависимостей.
- **Ground truth живёт вне каталога fixture**
  (`fixtures/<name>.ground_truth.json`) — тестируемый агент не может прочитать
  собственный ключ с ответами.
- **Детерминированная часть весит больше (0.7)**, потому что воспроизводима;
  судья добавляет сигнал качества, но по природе шумный.

## Ограничения

- Вывод модели меняется от прогона к прогону: формулировки точек входа, оценки
  судьи и, как следствие, итоговый балл плавают. Tolerance baseline (0.05)
  поглощает обычный шум; при более шумных прогонах расширяйте `--tolerance`.
- Поиск подстрок намеренно простой. Отчёт может сформулировать верный факт
  так, что ни одна альтернатива не совпадёт (false miss) — расширяйте список
  альтернатив в ground truth, а не матчер.
- Negation guard — эвристика с ограниченным окном; хитрые предложения могут
  обмануть её в обе стороны.
- Скоринг `solution-design` и `planf3` проверяет контрактные факты, а не точную
  прозу или единственно верную стратегию реализации.
- Скоринг `implementation` статический — по снятому диффу и финальному снимку
  исходников. Он может поощрить добавленные агентом тесты, но сам харнесс тесты
  fixture при скоринге не исполняет.
- Две крошечные fixtures измеряют базовую компетентность, а не поведение на
  больших репозиториях (делегирование субагентам, удержание фокуса, монорепо).
- CI-workflow (`.github/workflows/eval.yml`) — заглушка только под
  `workflow_dispatch`, отключена через `if: false`; запуск в CI потребовал бы
  неинтерактивной аутентификации агента, что намеренно не настроено.

## Лицензия

MIT. Вендоренный скилл `planf3` — производная от
[disler/planf3](https://github.com/disler/planf3) (MIT), см. `LICENSE`.
