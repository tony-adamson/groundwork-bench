"""Deterministic scoring of a CURRENT_STATE.md report against ground truth.

Matching is normalized substring search that is robust to markdown decoration
(backticks, bold, tables). Hallucination traps use a small negation guard so
that a report which correctly states a technology is *absent* is not penalized.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# Weights for the deterministic coverage components (must sum to 1.0).
W_FILES = 0.4
W_ENTRY = 0.3
W_STACK = 0.3
# Penalty subtracted from coverage per triggered hallucination trap.
HALLUCINATION_PENALTY = 0.1

# Negation cues; if one appears just before a trap term, that occurrence is
# treated as an "absent" statement rather than a false claim of presence.
_NEGATION = (
    "no ", "not ", "without", "absent", "none", "n't", "lacks", "lack of",
    "does not", "doesn", "isn", "aren", "avoid", "instead of", "rather than",
    "free of", "no need", "unusual", "would be", "would add",
)
_NEG_WINDOW = 80


def normalize(text: str) -> str:
    """Lowercase and collapse all whitespace to single spaces."""
    return re.sub(r"\s+", " ", text.lower())


def _found(norm_text: str, alternatives: list[str]) -> bool:
    return any(normalize(alt) in norm_text for alt in alternatives)


def _trap_hit(norm_text: str, alternatives: list[str]) -> bool:
    """True only if a trap term appears as a positive-presence claim."""
    for alt in alternatives:
        needle = normalize(alt)
        start = 0
        while True:
            idx = norm_text.find(needle, start)
            if idx == -1:
                break
            window = norm_text[max(0, idx - _NEG_WINDOW):idx]
            if not any(cue in window for cue in _NEGATION):
                return True
            start = idx + len(needle)
    return False


def _coverage(norm_text: str, items: list[list[str]]) -> tuple[int, int, list[str]]:
    found = 0
    missing: list[str] = []
    for alternatives in items:
        if _found(norm_text, alternatives):
            found += 1
        else:
            missing.append(alternatives[0])
    return found, len(items), missing


def score_report(report_text: str, ground_truth: dict) -> dict:
    norm = normalize(report_text)

    f_found, f_total, f_missing = _coverage(norm, ground_truth["must_mention_files"])
    e_found, e_total, e_missing = _coverage(norm, ground_truth["entry_points"])
    s_found, s_total, s_missing = _coverage(norm, ground_truth["stack_facts"])

    triggered = [
        traps[0] for traps in ground_truth["hallucination_traps"]
        if _trap_hit(norm, traps)
    ]

    def ratio(found: int, total: int) -> float:
        return found / total if total else 1.0

    files_r = ratio(f_found, f_total)
    entry_r = ratio(e_found, e_total)
    stack_r = ratio(s_found, s_total)

    coverage = W_FILES * files_r + W_ENTRY * entry_r + W_STACK * stack_r
    penalty = HALLUCINATION_PENALTY * len(triggered)
    deterministic = max(0.0, min(1.0, coverage - penalty))

    return {
        "files": {"found": f_found, "total": f_total, "ratio": round(files_r, 4),
                  "missing": f_missing},
        "entry_points": {"found": e_found, "total": e_total, "ratio": round(entry_r, 4),
                         "missing": e_missing},
        "stack_facts": {"found": s_found, "total": s_total, "ratio": round(stack_r, 4),
                        "missing": s_missing},
        "hallucinations": {"triggered": triggered, "penalty": round(penalty, 4)},
        "coverage": round(coverage, 4),
        "deterministic_score": round(deterministic, 4),
    }


def load_ground_truth(path: str | Path) -> dict:
    return json.loads(Path(path).read_text())


def main() -> None:
    if len(sys.argv) != 3:
        print("usage: score.py <report.md> <ground_truth.json>", file=sys.stderr)
        raise SystemExit(2)
    report = Path(sys.argv[1]).read_text()
    gt = load_ground_truth(sys.argv[2])
    print(json.dumps(score_report(report, gt), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
