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
