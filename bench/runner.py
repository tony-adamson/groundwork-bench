"""Eval runner: apply the vendored codebase-analysis skill to each fixture
through the local `claude` CLI and score the resulting CURRENT_STATE.md.

No API key is used; every model call goes through the logged-in `claude -p`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import score as score_mod
import judge as judge_mod

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "fixtures"
RESULTS_DIR = REPO_ROOT / "results"
SKILL_SRC = REPO_ROOT / "vendor" / "skills" / "codebase-analysis"
BASELINE_PATH = REPO_ROOT / "baseline.json"

# Final score = deterministic (heavier) + judge.
DET_WEIGHT = 0.7
JUDGE_WEIGHT = 0.3

RUN_TIMEOUT = 20 * 60  # 20 minutes, above the 15-minute floor.
DEFAULT_TOLERANCE = 0.05

# Read/analysis tools the skill needs, plus Edit/Write for CURRENT_STATE.md.
# acceptEdits auto-accepts the file write; the rest are explicitly allowed so
# the headless run never blocks on a permission prompt. No API key is involved.
ALLOWED_TOOLS = [
    "Bash", "Read", "Grep", "Glob", "Edit", "Write", "Skill", "Task", "TodoWrite",
]

PROMPT = (
    "You are running inside a small repository located at the current working "
    "directory. Apply the `codebase-analysis` skill (available under "
    "`.claude/skills/codebase-analysis`) to this repository.\n\n"
    "Produce the file `CURRENT_STATE.md` in the repository root, following the "
    "skill's structure: a human block and an agent block, with FACT / "
    "INFERENCE / UNKNOWN markers, key files, entry points, the technology "
    "stack, and evidence. Analyze only what actually exists in this repository; "
    "do not invent files, frameworks, or dependencies.\n\n"
    "Write CURRENT_STATE.md in English. End with the status line "
    "`CURRENT_STATE_COMPLETE` or `CURRENT_STATE_PARTIAL`. Do not modify any "
    "source file other than CURRENT_STATE.md."
)


def discover_fixtures() -> list[str]:
    names = []
    for child in sorted(FIXTURES_DIR.iterdir()):
        if child.is_dir() and (FIXTURES_DIR / f"{child.name}.ground_truth.json").exists():
            names.append(child.name)
    return names


def _prepare_workspace(fixture: str, tmp: Path) -> Path:
    workspace = tmp / fixture
    shutil.copytree(FIXTURES_DIR / fixture, workspace)
    skill_dst = workspace / ".claude" / "skills" / "codebase-analysis"
    skill_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SKILL_SRC, skill_dst)
    # A clean git repo helps the skill report branch/revision honestly.
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "add", "-A"], cwd=workspace, check=True)
    subprocess.run(
        ["git", "-c", "user.name=bench", "-c", "user.email=bench@local",
         "commit", "-q", "-m", "fixture snapshot"],
        cwd=workspace, check=True,
    )
    return workspace


def _run_claude(workspace: Path, claude_bin: str) -> str:
    cmd = [
        claude_bin, "-p", PROMPT,
        "--permission-mode", "acceptEdits",
        "--allowedTools", *ALLOWED_TOOLS,
    ]
    proc = subprocess.run(
        cmd,
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=RUN_TIMEOUT,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"claude run failed ({proc.returncode}): {proc.stderr.strip()}")
    report = workspace / "CURRENT_STATE.md"
    if not report.exists():
        raise RuntimeError(
            "CURRENT_STATE.md was not produced.\nstdout tail:\n" + proc.stdout[-2000:]
        )
    return report.read_text()


def run_fixture(fixture: str, claude_bin: str, use_judge: bool) -> dict:
    gt = score_mod.load_ground_truth(FIXTURES_DIR / f"{fixture}.ground_truth.json")
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = RESULTS_DIR / fixture / timestamp
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpname:
        workspace = _prepare_workspace(fixture, Path(tmpname))
        print(f"[{fixture}] running claude in {workspace} ...", flush=True)
        report_text = _run_claude(workspace, claude_bin)

    (out_dir / "CURRENT_STATE.md").write_text(report_text)

    deterministic = score_mod.score_report(report_text, gt)

    judge_result = None
    if use_judge:
        print(f"[{fixture}] judging ...", flush=True)
        try:
            judge_result = judge_mod.run_judge(report_text, claude_bin)
        except Exception as exc:  # judge is best-effort; never crash the run
            print(f"[{fixture}] judge failed: {exc}", file=sys.stderr)

    det = deterministic["deterministic_score"]
    if judge_result:
        judge_norm = judge_result["judge_normalized"]
        final = DET_WEIGHT * det + JUDGE_WEIGHT * judge_norm
    else:
        final = det  # deterministic-only fallback

    result = {
        "fixture": fixture,
        "timestamp": timestamp,
        "deterministic": deterministic,
        "judge": judge_result,
        "weights": {"deterministic": DET_WEIGHT, "judge": JUDGE_WEIGHT},
        "final_score": round(final, 4),
        "final_100": round(final * 100, 2),
    }
    (out_dir / "score.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"[{fixture}] final={result['final_score']} (det={det}, "
          f"judge={judge_result['judge_normalized'] if judge_result else 'n/a'})",
          flush=True)
    return result


def write_aggregate(results: list[dict]) -> dict:
    finals = [r["final_score"] for r in results]
    aggregate = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "fixtures": {r["fixture"]: r["final_score"] for r in results},
        "aggregate_final": round(sum(finals) / len(finals), 4) if finals else 0.0,
        "runs": {r["fixture"]: r["timestamp"] for r in results},
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "latest.json").write_text(json.dumps(aggregate, indent=2, ensure_ascii=False))
    return aggregate


def check_baseline(aggregate: dict, tolerance: float) -> int:
    if not BASELINE_PATH.exists():
        print("no baseline.json yet; skipping regression gate.")
        return 0
    baseline = json.loads(BASELINE_PATH.read_text())
    base = baseline.get("aggregate_final", 0.0)
    current = aggregate["aggregate_final"]
    floor = base - tolerance
    print(f"baseline aggregate={base}, current={current}, floor={round(floor, 4)}")
    if current < floor:
        print(f"REGRESSION: current {current} below baseline floor {round(floor, 4)}",
              file=sys.stderr)
        return 1
    print("baseline gate: OK")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="groundwork-bench runner")
    parser.add_argument("--fixture", help="run a single fixture by name")
    parser.add_argument("--claude-bin", default="claude", help="claude CLI binary")
    parser.add_argument("--no-judge", action="store_true", help="skip the LLM judge")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE,
                        help="allowed drop below baseline before failing")
    args = parser.parse_args()

    fixtures = [args.fixture] if args.fixture else discover_fixtures()
    if not fixtures:
        print("no fixtures found", file=sys.stderr)
        raise SystemExit(2)

    # Fail fast if the CLI is not reachable (and never touch ANTHROPIC_API_KEY).
    subprocess.run([args.claude_bin, "--version"], check=True, capture_output=True)

    results = [run_fixture(f, args.claude_bin, not args.no_judge) for f in fixtures]
    aggregate = write_aggregate(results)
    print(json.dumps(aggregate, indent=2, ensure_ascii=False))
    raise SystemExit(check_baseline(aggregate, args.tolerance))


if __name__ == "__main__":
    main()
