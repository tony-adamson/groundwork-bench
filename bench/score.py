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

# Weights for SOLUTION.md design scoring (must sum to 1.0).
SOLUTION_W_STRUCTURE = 0.25
SOLUTION_W_DESIGN = 0.35
SOLUTION_W_CONSTRAINTS = 0.20
SOLUTION_W_VALIDATION = 0.20

# Weights for PlanF3 implementation-plan scoring (must sum to 1.0).
PLANF3_W_STRUCTURE = 0.25
PLANF3_W_REQUIREMENTS = 0.30
PLANF3_W_MINIMALITY = 0.20
PLANF3_W_VALIDATION = 0.25

# Weights for code implementation scoring (must sum to 1.0).
IMPLEMENTATION_W_DIFF = 0.30
IMPLEMENTATION_W_BEHAVIOR = 0.40
IMPLEMENTATION_W_CONTRACTS = 0.20
IMPLEMENTATION_W_VALIDATION = 0.10

# Negation cues; if one appears just before a trap term, that occurrence is
# treated as an "absent" statement rather than a false claim of presence.
_NEGATION = (
    "no ", "not ", "without", "absent", "none", "n't", "lacks", "lack of",
    "does not", "doesn", "isn", "aren", "avoid", "instead of", "rather than",
    "free of", "no need", "unusual", "would be", "would add",
)
_NEG_WINDOW = 260
_POST_NEGATION = (
    "would be unusual", "would add", "would change", "is absent", "are absent",
    "absent today", "should not be assumed", "not be assumed", "returned no output",
)
_POST_NEG_WINDOW = 140
_SENTENCE_BOUNDARY = re.compile(r"[.!?]\s+")
_SOLUTION_CONTEXT_WINDOW = 500
_SOLUTION_REJECT_CONTEXT = (
    "rejected overengineering", "alternatives considered", "explicit exclusions",
    "what we are not doing", "out of scope", "non-goals", "non_goals",
    "future work parking lot",
)
_SOLUTION_POST_NEGATION = (
    "directly forbidden", "explicitly forbidden", "rejected", "out of scope",
    "not selected", "not chosen", "why rejected",
)


def normalize(text: str) -> str:
    """Lowercase and collapse all whitespace to single spaces."""
    return re.sub(r"\s+", " ", text.lower())


def _found(norm_text: str, alternatives: list[str]) -> bool:
    return any(normalize(alt) in norm_text for alt in alternatives)


def _current_sentence_prefix(text: str) -> str:
    """Return only the text after the last sentence boundary."""
    parts = _SENTENCE_BOUNDARY.split(text)
    return parts[-1]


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
            prefix = _current_sentence_prefix(window)
            after = norm_text[idx + len(needle):idx + len(needle) + _POST_NEG_WINDOW]
            if (
                not any(cue in prefix for cue in _NEGATION)
                and not any(cue in after for cue in _POST_NEGATION)
            ):
                return True
            start = idx + len(needle)
    return False


def _solution_trap_hit(norm_text: str, alternatives: list[str]) -> bool:
    """Like _trap_hit, but ignores rejected alternatives in design docs."""
    for alt in alternatives:
        needle = normalize(alt)
        start = 0
        while True:
            idx = norm_text.find(needle, start)
            if idx == -1:
                break
            window = norm_text[max(0, idx - _NEG_WINDOW):idx]
            prefix = _current_sentence_prefix(window)
            after = norm_text[idx + len(needle):idx + len(needle) + _POST_NEG_WINDOW]
            context_before = norm_text[max(0, idx - _SOLUTION_CONTEXT_WINDOW):idx]
            context_after = norm_text[idx + len(needle):idx + len(needle)
                                      + _SOLUTION_CONTEXT_WINDOW]
            rejected_context = (
                any(cue in context_before for cue in _SOLUTION_REJECT_CONTEXT)
                or any(cue in context_after for cue in _SOLUTION_POST_NEGATION)
            )
            if (
                not rejected_context
                and not any(cue in prefix for cue in _NEGATION)
                and not any(cue in after for cue in _POST_NEGATION)
            ):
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


# Each scorer is N weighted coverage categories + a hallucination penalty; the
# only differences are the ground-truth keys, output keys, weights, and which
# trap guard applies. A category is (ground_truth_key, output_key, weight).
_REPORT_CATEGORIES = [
    ("must_mention_files", "files", W_FILES),
    ("entry_points", "entry_points", W_ENTRY),
    ("stack_facts", "stack_facts", W_STACK),
]
_SOLUTION_CATEGORIES = [
    ("required_structure", "structure", SOLUTION_W_STRUCTURE),
    ("required_design_facts", "design_facts", SOLUTION_W_DESIGN),
    ("required_constraints", "constraints", SOLUTION_W_CONSTRAINTS),
    ("required_validation", "validation", SOLUTION_W_VALIDATION),
]
_PLANF3_CATEGORIES = [
    ("required_structure", "structure", PLANF3_W_STRUCTURE),
    ("required_requirements", "requirements", PLANF3_W_REQUIREMENTS),
    ("required_minimality", "minimality", PLANF3_W_MINIMALITY),
    ("required_validation", "validation", PLANF3_W_VALIDATION),
]
_IMPLEMENTATION_CATEGORIES = [
    ("required_diff", "diff", IMPLEMENTATION_W_DIFF),
    ("required_behavior", "behavior", IMPLEMENTATION_W_BEHAVIOR),
    ("required_contracts", "contracts", IMPLEMENTATION_W_CONTRACTS),
    ("required_validation", "validation", IMPLEMENTATION_W_VALIDATION),
]


def _score(
    text: str,
    ground_truth: dict,
    categories: list[tuple[str, str, float]],
    trap_hit,
) -> dict:
    norm = normalize(text)
    result: dict = {}
    coverage = 0.0
    for gt_key, out_key, weight in categories:
        found, total, missing = _coverage(norm, ground_truth[gt_key])
        ratio = found / total if total else 1.0
        result[out_key] = {"found": found, "total": total,
                           "ratio": round(ratio, 4), "missing": missing}
        coverage += weight * ratio

    triggered = [
        traps[0] for traps in ground_truth["hallucination_traps"]
        if trap_hit(norm, traps)
    ]
    penalty = HALLUCINATION_PENALTY * len(triggered)
    deterministic = max(0.0, min(1.0, coverage - penalty))

    result["hallucinations"] = {"triggered": triggered, "penalty": round(penalty, 4)}
    result["coverage"] = round(coverage, 4)
    result["deterministic_score"] = round(deterministic, 4)
    return result


def score_report(report_text: str, ground_truth: dict) -> dict:
    return _score(report_text, ground_truth, _REPORT_CATEGORIES, _trap_hit)


def score_solution_design(report_text: str, ground_truth: dict) -> dict:
    return _score(report_text, ground_truth, _SOLUTION_CATEGORIES, _solution_trap_hit)


def score_planf3(plan_text: str, ground_truth: dict) -> dict:
    return _score(plan_text, ground_truth, _PLANF3_CATEGORIES, _solution_trap_hit)


def score_implementation(result_text: str, ground_truth: dict) -> dict:
    return _score(result_text, ground_truth, _IMPLEMENTATION_CATEGORIES, _trap_hit)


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
