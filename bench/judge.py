"""LLM-as-judge for a CURRENT_STATE.md report via the selected local agent CLI.

No API key is used directly: this shells out to the user's selected CLI.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import agents as agent_mod

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
RUBRIC_PATH = BENCH_DIR / "rubric.md"
JUDGE_TIMEOUT = 300  # seconds

_DIMENSIONS = ("completeness", "accuracy", "evidence")


def _build_prompt(report_text: str, rubric_text: str) -> str:
    return (
        f"{rubric_text}\n\n"
        "----- ARTIFACT UNDER REVIEW -----\n"
        f"{report_text}\n"
        "----- END ARTIFACT -----\n\n"
        "Return only the JSON object described in the rubric."
    )


def _extract_json(text: str) -> dict:
    """Pull the first balanced JSON object out of arbitrary model text."""
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    raise ValueError("no JSON object found in judge output")


def _normalize_scores(raw: dict) -> dict:
    dims = {}
    for dim in _DIMENSIONS:
        entry = raw.get(dim, {})
        if isinstance(entry, dict):
            score = entry.get("score")
            reason = entry.get("reason", "")
        else:  # tolerate a bare number
            score, reason = entry, ""
        score = int(score)
        score = max(1, min(5, score))
        dims[dim] = {"score": score, "reason": reason}
    avg = sum(d["score"] for d in dims.values()) / len(_DIMENSIONS)
    return {
        "dimensions": dims,
        "judge_avg": round(avg, 4),
        "judge_normalized": round(avg / 5.0, 4),
    }


def run_judge(
    report_text: str,
    backend: agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend | None = None,
    rubric_path: str | Path = RUBRIC_PATH,
) -> dict:
    if backend is None:
        backend = agent_mod.CodexBackend()
    prompt = _build_prompt(report_text, Path(rubric_path).read_text())
    proc = backend.run(
        prompt,
        REPO_ROOT,
        timeout=JUDGE_TIMEOUT,
        sandbox="read-only",
    )
    raw = _extract_json(proc.stdout)
    return _normalize_scores(raw)


def main() -> None:
    if len(sys.argv) != 2:
        print("usage: judge.py <report.md>", file=sys.stderr)
        raise SystemExit(2)
    report = Path(sys.argv[1]).read_text()
    print(json.dumps(run_judge(report), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
