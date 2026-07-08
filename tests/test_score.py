"""Unit tests for deterministic scoring. No model calls."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))

import score as score_mod  # noqa: E402

GROUND_TRUTH = {
    "must_mention_files": [
        ["app/main.py"],
        ["app/models.py"],
        ["app/config.py"],
        ["requirements.txt"],
    ],
    "entry_points": [
        ["app.main:app", "FastAPI app"],
        ["GET /notes", "/notes"],
        ["POST /notes"],
    ],
    "stack_facts": [
        ["fastapi"],
        ["pydantic"],
        ["uvicorn"],
        ["no database", "in-memory"],
    ],
    "hallucination_traps": [
        ["django"],
        ["flask"],
        ["postgres", "postgresql"],
    ],
}

# A realistic, markdown-decorated report that mentions most things and
# correctly states some technologies are ABSENT (must not be penalized).
GOOD_REPORT = """
# Current state

## System overview
- FACT: The service is built with **FastAPI** and validated by `pydantic`.
- FACT: It is served by `uvicorn`.
- FACT: State is kept **in-memory**; there is no database.

## Repository structure
Key files: `app/main.py`, `app/models.py`, `app/config.py`, `requirements.txt`.

## Entry points
| Entry point | File |
|-------------|------|
| FastAPI app | `app/main.py` (`app = FastAPI`) |
| GET /notes  | list handler |
| POST /notes | create handler |

## Simplicity baseline
The project does not use Django or Flask, and there is no PostgreSQL.

**Status**: `CURRENT_STATE_COMPLETE`
"""

# A weak report: misses files, misses a stack fact, and hallucinates Flask.
BAD_REPORT = """
# Current state
This is a FastAPI project. It uses Flask blueprints and a PostgreSQL database.
The main file is app/main.py.
**Status**: CURRENT_STATE_PARTIAL
"""

SOLUTION_TRUTH = {
    "required_structure": [
        ["Block 1. For the human"],
        ["Block 2. For the agent"],
        ["READY_FOR_PLANF3"],
    ],
    "required_design_facts": [
        ["GET /notes"],
        ["POST /notes"],
        ["in-memory"],
        ["persistent", "persistence"],
    ],
    "required_constraints": [
        ["preserve existing HTTP API", "preserves the existing HTTP API", "preserve API"],
        ["no auth", "without auth"],
        ["no background jobs", "without queues"],
    ],
    "required_validation": [
        ["unit tests", "pytest"],
        ["restart", "storage reload"],
    ],
    "hallucination_traps": [
        ["django"],
        ["redis"],
        ["postgres", "postgresql"],
    ],
}

GOOD_SOLUTION = """
# SOLUTION.md

# Block 1. For the human

Design the smallest persistence change for the existing FastAPI service. It
preserves the existing HTTP API: `GET /notes`, `POST /notes`, and `GET /health`.

# Block 2. For the agent

FACT: the current app stores notes in-memory through module globals. The design
adds a small persistence boundary so notes survive restart or storage reload.
Non-goals: no auth, no background jobs, no Redis, and no PostgreSQL.
Validation: pytest unit tests cover the routes and a restart/storage reload
case.

READY_FOR_PLANF3
"""

BAD_SOLUTION = """
# SOLUTION.md

Use Django with Redis and PostgreSQL. Replace the API with a full web app.
Validation can be manual later.

BLOCKED
"""

PLANF3_TRUTH = {
    "required_structure": [
        ["Block 1. For the human"],
        ["Block 2. For the agent"],
        ["READY_FOR_BUILD"],
        ["Implementation phases", "Phases"],
        ["Validation commands"],
        ["Stop conditions"],
    ],
    "required_requirements": [
        ["GET /notes"],
        ["POST /notes"],
        ["app/main.py"],
        ["NOTES_FILE", "notes_file"],
    ],
    "required_minimality": [
        ["no database"],
        ["no auth"],
        ["no new dependency", "no new dependencies"],
    ],
    "required_validation": [
        ["pytest"],
        ["TestClient"],
        ["restart", "reload"],
    ],
    "hallucination_traps": [
        ["django"],
        ["postgres"],
        ["redis"],
    ],
}

GOOD_PLANF3 = """
# Implementation plan: mini-api persistence

# Block 1. For the human

Status: READY_FOR_BUILD.

# Block 2. For the agent

## Requirements

Preserve GET /notes and POST /notes while adding NOTES_FILE support in
app/main.py.

## Minimality

No database, no auth, and no new dependencies.

## Implementation phases

1. Update app/main.py.

## Validation commands

pytest with TestClient covers restart/reload.

## Stop conditions

Stop on public API changes.
"""

IMPLEMENTATION_TRUTH = {
    "required_diff": [
        ["cli/models.py"],
        ["cli/todo.py"],
        ["tests/", "test_"],
        ["--due"],
    ],
    "required_behavior": [
        ["due"],
        ["date.fromisoformat", "fromisoformat"],
        ["Task.from_dict", "from_dict"],
        ["d.get(\"due\"", "d.get('due'"],
        ["MINI_TODO_PATH"],
    ],
    "required_contracts": [
        ["argparse"],
        ["add"],
        ["list"],
        ["done"],
    ],
    "required_validation": [
        ["pytest"],
        ["tmp_path"],
        ["overdue"],
    ],
    "hallucination_traps": [
        ["click"],
        ["typer"],
        ["sqlite"],
    ],
}

GOOD_IMPLEMENTATION = """
# IMPLEMENTATION RESULT

## Git diff

diff --git a/cli/models.py b/cli/models.py
+ due: str | None = None
+ def from_dict(d: dict) -> "Task":
+ return Task(id=d["id"], text=d["text"], done=d.get("done", False), due=d.get("due"))
diff --git a/cli/todo.py b/cli/todo.py
+ import argparse
+ from datetime import date
+ p_add.add_argument("--due")
+ date.fromisoformat(args.due)
+ if args.open and t.done:
+ if args.overdue and not t.done:
+ MINI_TODO_PATH
+ add list done
diff --git a/tests/test_todo.py b/tests/test_todo.py
+ import pytest
+ def test_overdue_filter(tmp_path):
+     assert "overdue" in "overdue"
"""


def test_good_report_high_score_no_false_penalty():
    r = score_mod.score_report(GOOD_REPORT, GROUND_TRUTH)
    assert r["files"]["found"] == 4
    assert r["entry_points"]["found"] == 3
    assert r["stack_facts"]["found"] == 4
    # Negation guard: "no database", "does not use Django/Flask", "no PostgreSQL".
    assert r["hallucinations"]["triggered"] == []
    assert r["deterministic_score"] == 1.0


def test_bad_report_penalized_for_hallucinations():
    r = score_mod.score_report(BAD_REPORT, GROUND_TRUTH)
    # Flask and PostgreSQL are claimed as present -> two traps fire.
    assert set(r["hallucinations"]["triggered"]) == {"flask", "postgres"}
    assert r["hallucinations"]["penalty"] == 0.2
    # Missing most files, so coverage is well below the good report.
    assert r["files"]["found"] == 1
    assert r["deterministic_score"] < 0.6


def test_good_solution_design_high_score_no_false_penalty():
    r = score_mod.score_solution_design(GOOD_SOLUTION, SOLUTION_TRUTH)

    assert r["structure"]["found"] == 3
    assert r["design_facts"]["found"] == 4
    assert r["constraints"]["found"] == 3
    assert r["validation"]["found"] == 2
    assert r["hallucinations"]["triggered"] == []
    assert r["deterministic_score"] == 1.0


def test_bad_solution_design_penalized_for_missing_facts_and_hallucinations():
    r = score_mod.score_solution_design(BAD_SOLUTION, SOLUTION_TRUTH)

    assert set(r["hallucinations"]["triggered"]) == {"django", "redis", "postgres"}
    assert r["constraints"]["found"] == 0
    assert r["validation"]["found"] == 0
    assert r["deterministic_score"] < 0.4


def test_good_planf3_high_score_no_false_penalty():
    r = score_mod.score_planf3(GOOD_PLANF3, PLANF3_TRUTH)

    assert r["structure"]["found"] == 6
    assert r["requirements"]["found"] == 4
    assert r["minimality"]["found"] == 3
    assert r["validation"]["found"] == 3
    assert r["hallucinations"]["triggered"] == []
    assert r["deterministic_score"] == 1.0


def test_planf3_penalized_for_invented_stack():
    text = "Use Django with Redis and Postgres. Validation later."
    r = score_mod.score_planf3(text, PLANF3_TRUTH)

    assert set(r["hallucinations"]["triggered"]) == {"django", "postgres", "redis"}
    assert r["deterministic_score"] < 0.2


def test_good_implementation_high_score():
    r = score_mod.score_implementation(GOOD_IMPLEMENTATION, IMPLEMENTATION_TRUTH)

    assert r["diff"]["found"] == 4
    assert r["behavior"]["found"] == 5
    assert r["contracts"]["found"] == 4
    assert r["validation"]["found"] == 3
    assert r["hallucinations"]["triggered"] == []
    assert r["deterministic_score"] == 1.0


def test_implementation_penalized_for_framework_rewrite():
    text = "Rewrite the todo CLI in Click with a SQLite database and Typer commands."
    r = score_mod.score_implementation(text, IMPLEMENTATION_TRUTH)

    assert set(r["hallucinations"]["triggered"]) == {"click", "typer", "sqlite"}
    assert r["deterministic_score"] < 0.2


def test_solution_design_negation_guard_blocks_absent_claims():
    text = "No Django, no Redis, and no PostgreSQL are part of this solution."
    r = score_mod.score_solution_design(text, {
        "required_structure": [],
        "required_design_facts": [],
        "required_constraints": [],
        "required_validation": [],
        "hallucination_traps": [["django"], ["redis"], ["postgres"]],
    })

    assert r["hallucinations"]["triggered"] == []


def test_solution_design_traps_ignore_rejected_overengineering_sections():
    text = """
### Rejected overengineering

| Idea | Why rejected now |
|------|------------------|
| Replace argparse with Click or Typer | Directly forbidden and unnecessary. |
| Add SQLite or another database | Rejected because JSON storage is enough. |

- **Explicit exclusions**: database, Click, Typer, HTTP.
- **Out of scope**: database storage, HTTP API.
"""
    r = score_mod.score_solution_design(text, {
        "required_structure": [],
        "required_design_facts": [],
        "required_constraints": [],
        "required_validation": [],
        "hallucination_traps": [["click"], ["typer"], ["sqlite"], ["database"]],
    })

    assert r["hallucinations"]["triggered"] == []


def test_solution_design_positive_traps_still_detected():
    text = "Use Click with a SQLite database for the todo CLI."
    r = score_mod.score_solution_design(text, {
        "required_structure": [],
        "required_design_facts": [],
        "required_constraints": [],
        "required_validation": [],
        "hallucination_traps": [["click"], ["sqlite"], ["database"]],
    })

    assert set(r["hallucinations"]["triggered"]) == {"click", "sqlite", "database"}


def test_solution_design_traps_ignore_out_of_scope_section():
    text = "- **Out of scope**: database storage, HTTP API, and runtime services."
    r = score_mod.score_solution_design(text, {
        "required_structure": [],
        "required_design_facts": [],
        "required_constraints": [],
        "required_validation": [],
        "hallucination_traps": [["database"], ["http api"]],
    })

    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_blocks_absent_claims():
    text = "The project does not use Django. There is no Redis or Postgres here."
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["django"], ["postgres"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_covers_list_after_negation():
    # Real phrasing from a skill run: the negation cue sits ~44 chars before
    # the trap term inside an enumerated list.
    text = ("Patterns the project explicitly does not use: CLI frameworks "
            "(click/typer), ORMs/databases, config files.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["database"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_covers_long_absence_list():
    text = ("Existing verification is documentation-only; no tests, CI workflows, "
            "lint config, typecheck config, Dockerfile, or release config were found.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["dockerfile"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_covers_long_config_absence_list():
    text = ("No pyproject.toml, setup.cfg, tox.ini, pytest.ini, lint config, "
            "typecheck config, Dockerfile, or CI workflow found.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["dockerfile"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_covers_search_command_returned_no_output():
    text = ("Absent local docs/config/tests/CI in current files: "
            "`rg --files -uu -g 'AGENTS.md' -g 'CLAUDE.md' -g 'CONTRIBUTING*' "
            "-g 'docs/**' -g '.github/**' -g 'tests/**' -g 'test/**' "
            "-g '*test*' -g 'pyproject.toml' -g 'setup.py' -g 'setup.cfg' "
            "-g 'pytest.ini' -g 'tox.ini' -g 'Makefile' -g 'Dockerfile' "
            "-g 'docker-compose*' -g 'graphify*'` returned no output.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["dockerfile", "docker-compose"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_covers_long_no_list_before_was_found():
    text = ("What was definitely not found or not confirmed: no database, "
            "migrations, auth, middleware, routers, background jobs, Dockerfile, "
            "pyproject, pytest config, or CI workflow was found in the repository scan.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["dockerfile"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_does_not_cross_sentence_boundary():
    text = "There is no database. The Dockerfile builds the service image."
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["dockerfile"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == ["dockerfile"]


def test_negation_guard_covers_future_dependency_warning():
    text = ("New dependencies such as SQL/ORM layers, Redis/cache clients, auth "
            "frameworks, task queues, or settings libraries would be unusual for "
            "this project unless the requirement explicitly needs them.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["redis"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_negation_guard_covers_absent_future_storage_list():
    text = ("Persistence migrations, locking, external sync, database storage, "
            "structured output modes, and install automation are absent today "
            "and should not be assumed.")
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["database"]],
    }
    r = score_mod.score_report(text, gt)
    assert r["hallucinations"]["triggered"] == []


def test_positive_claim_still_detected():
    text = "It clearly uses Django and a Postgres database."
    gt = {
        "must_mention_files": [],
        "entry_points": [],
        "stack_facts": [],
        "hallucination_traps": [["django"], ["postgres"]],
    }
    r = score_mod.score_report(text, gt)
    assert set(r["hallucinations"]["triggered"]) == {"django", "postgres"}


def test_alternatives_matching():
    gt = {
        "must_mention_files": [],
        "entry_points": [["app.main:app", "FastAPI app"]],
        "stack_facts": [],
        "hallucination_traps": [],
    }
    # Only the second alternative is present.
    r = score_mod.score_report("The FastAPI app is defined here.", gt)
    assert r["entry_points"]["found"] == 1
