"""Eval runner: apply benchmark tasks to fixtures through local agent CLIs.

No API key is used directly; model calls go through the selected logged-in CLI.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import agents as agent_mod
import score as score_mod
import judge as judge_mod
import tasks as task_mod

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "fixtures"
RESULTS_DIR = REPO_ROOT / "results"
BASELINE_PATH = REPO_ROOT / "baseline.json"

# Final score = deterministic (heavier) + judge.
DET_WEIGHT = 0.7
JUDGE_WEIGHT = 0.3

RUN_TIMEOUT = 20 * 60  # 20 minutes, above the 15-minute floor.
DEFAULT_TOLERANCE = 0.05


def _openrouter_usage() -> float | None:
    """Read cumulative USD usage on the OpenRouter key. Best-effort: any
    failure (missing key, network, unexpected response shape) returns None
    rather than crashing the run."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        return None
    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/key",
            headers={"Authorization": f"Bearer {api_key}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read())
        return float(payload["data"]["usage"])
    except Exception:
        return None


def discover_fixtures() -> list[str]:
    names = []
    for child in sorted(FIXTURES_DIR.iterdir()):
        if child.is_dir() and (FIXTURES_DIR / f"{child.name}.ground_truth.json").exists():
            names.append(child.name)
    return names


def _prepare_workspace(
    fixture: str,
    tmp: Path,
    task: task_mod.Task,
    backend: agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend,
) -> Path:
    workspace = tmp / fixture
    shutil.copytree(FIXTURES_DIR / fixture, workspace)
    if task.skill_src is not None:
        backend.install_skill(workspace, task.skill_src)
    if task.rules_src is not None:
        if isinstance(backend, agent_mod.ClaudeBackend):
            backend.install_rules(workspace, task.rules_src)
        else:
            backend.install_rules(workspace, task.agents_rules_src)
    task.prepare_workspace(fixture, workspace)
    # A clean git repo helps the skill report branch/revision honestly.
    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "add", "-A"], cwd=workspace, check=True)
    subprocess.run(
        ["git", "-c", "user.name=bench", "-c", "user.email=bench@local",
         "commit", "-q", "-m", "fixture snapshot"],
        cwd=workspace, check=True,
    )
    return workspace


def _run_agent(
    workspace: Path,
    task: task_mod.Task,
    backend: agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend,
    request_text: str | None = None,
) -> str:
    proc = backend.run(
        task.prompt_for(backend, request_text=request_text),
        workspace,
        timeout=RUN_TIMEOUT,
        sandbox="workspace-write",
    )
    return task.collect_result(workspace, proc)


def run_fixture(
    fixture: str,
    task: task_mod.Task,
    backend: agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend,
    judge_backend: agent_mod.CodexBackend | agent_mod.ClaudeBackend
    | agent_mod.CustomBackend | None,
    model: str | None = None,
) -> dict:
    gt = score_mod.load_ground_truth(task.ground_truth_path(fixture))
    request_text = task.request_text(fixture)
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")

    # Exported so a custom agent subprocess (e.g. scripts/omp-runner.sh) can
    # read the requested model; subprocess.run(..., env=None) inherits this.
    if model:
        os.environ["BENCH_MODEL"] = model

    # Cost is sampled strictly around the agent-under-test run below, before
    # the judge (which may use the same OpenRouter key) is ever invoked, so
    # the delta excludes judge cost.
    has_openrouter_key = bool(os.environ.get("OPENROUTER_API_KEY"))
    usage_before = _openrouter_usage() if has_openrouter_key else None

    with tempfile.TemporaryDirectory() as tmpname:
        workspace = _prepare_workspace(fixture, Path(tmpname), task, backend)
        print(f"[{fixture}] running {backend.name} in {workspace} ...", flush=True)
        start = time.monotonic()
        report_text = _run_agent(workspace, task, backend, request_text=request_text)
        wall_seconds = time.monotonic() - start

    usage_after = _openrouter_usage() if has_openrouter_key else None
    if (
        has_openrouter_key
        and usage_before is not None
        and usage_after is not None
        and usage_after - usage_before == 0
    ):
        # OpenRouter usage accounting can lag briefly; absorb it once.
        time.sleep(2)
        usage_after = _openrouter_usage()
    cost_usd = None
    if usage_before is not None and usage_after is not None:
        cost_usd = round(usage_after - usage_before, 6)

    # Create the result dir only after the agent produced output, so failed or
    # timed-out runs do not leave empty results/<fixture>/<timestamp>/ dirs.
    out_dir = RESULTS_DIR / fixture / timestamp
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / task.result_file).write_text(report_text)

    deterministic = task.scorer(report_text, gt)

    judge_result = None
    if judge_backend is not None:
        print(f"[{fixture}] judging with {judge_backend.name} ...", flush=True)
        try:
            judge_result = judge_mod.run_judge(
                report_text, judge_backend, rubric_path=task.rubric_path)
        except Exception as exc:  # judge is best-effort; never crash the run
            print(f"[{fixture}] judge failed: {exc}", file=sys.stderr)

    det = deterministic["deterministic_score"]
    if judge_result:
        judge_norm = judge_result["judge_normalized"]
        final = DET_WEIGHT * det + JUDGE_WEIGHT * judge_norm
    else:
        final = det  # deterministic-only fallback

    result = {
        "task": task.name,
        "fixture": fixture,
        "agent": backend.name,
        "judge_agent": judge_backend.name if judge_result else None,
        "model": model,
        "wall_seconds": round(wall_seconds, 3),
        "cost_usd": cost_usd,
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


def write_aggregate(results: list[dict], task: task_mod.Task) -> dict:
    finals = [r["final_score"] for r in results]
    wall_values = [r.get("wall_seconds") for r in results]
    cost_values = [r.get("cost_usd") for r in results]
    # Record which agent produced this aggregate so comparisons across agents
    # are unambiguous. All fixtures in a run share one backend, so use the first.
    aggregate = {
        "task": task.name,
        "agent": results[0].get("agent") if results else None,
        "judge_agent": results[0].get("judge_agent") if results else None,
        "model": results[0].get("model") if results else None,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "fixtures": {r["fixture"]: r["final_score"] for r in results},
        "aggregate_final": round(sum(finals) / len(finals), 4) if finals else 0.0,
        "runs": {r["fixture"]: r["timestamp"] for r in results},
        "wall_seconds": {r["fixture"]: r.get("wall_seconds") for r in results},
        "cost_usd": {r["fixture"]: r.get("cost_usd") for r in results},
        "wall_seconds_total": (
            round(sum(w for w in wall_values if w is not None), 3)
            if any(w is not None for w in wall_values) else None
        ),
        "cost_usd_total": (
            round(sum(c for c in cost_values if c is not None), 6)
            if any(c is not None for c in cost_values) else None
        ),
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "latest.json").write_text(json.dumps(aggregate, indent=2, ensure_ascii=False))
    return aggregate


def baseline_path_for_task(task: task_mod.Task) -> Path:
    if task.name == "current-state":
        return BASELINE_PATH
    return REPO_ROOT / f"baseline.{task.name}.json"


def check_baseline(aggregate: dict, tolerance: float, baseline_path: Path = BASELINE_PATH) -> int:
    if not baseline_path.exists():
        print(f"no {baseline_path.name} yet for {aggregate.get('task', 'task')}; "
              "skipping regression gate.")
        return 0
    baseline = json.loads(baseline_path.read_text())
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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="groundwork-bench runner")
    parser.add_argument("--fixture", help="run a single fixture by name")
    parser.add_argument("--task", default="current-state", help="benchmark task")
    parser.add_argument("--agent", default="codex", help="agent backend: codex, claude, custom")
    parser.add_argument("--agent-bin", help="agent CLI binary for built-in backends")
    parser.add_argument("--agent-cmd", help="command for --agent custom")
    parser.add_argument(
        "--model", help="model id recorded in results and exported to the agent "
        "subprocess as BENCH_MODEL")
    parser.add_argument("--codex-bin", help=argparse.SUPPRESS)
    parser.add_argument("--no-judge", action="store_true", help="skip the LLM judge")
    parser.add_argument(
        "--judge-agent", choices=["codex", "claude", "custom", "none"],
        help="backend for the LLM judge (default: same as --agent; 'none' skips it)")
    parser.add_argument("--judge-cmd", help="command for --judge-agent custom")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE,
                        help="allowed drop below baseline before failing")
    return parser.parse_args(argv)


def build_backend_from_args(
    args: argparse.Namespace,
) -> agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend:
    agent_bin = args.agent_bin
    if args.codex_bin and args.agent == "codex" and not agent_bin:
        agent_bin = args.codex_bin
    return agent_mod.build_backend(args.agent, agent_bin=agent_bin, agent_cmd=args.agent_cmd)


def build_judge_backend_from_args(
    args: argparse.Namespace,
    backend: agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend,
) -> agent_mod.CodexBackend | agent_mod.ClaudeBackend | agent_mod.CustomBackend | None:
    """Pick the judge backend. Default is the same backend as under test (which
    preserves prior behavior); a different --judge-agent avoids self-grading bias."""
    if args.no_judge or args.judge_agent == "none":
        return None
    if args.judge_agent is None:
        return backend
    if args.judge_agent == "custom":
        if not args.judge_cmd:
            raise ValueError("--judge-cmd is required when --judge-agent custom is used")
        return agent_mod.build_backend("custom", agent_cmd=args.judge_cmd)
    return agent_mod.build_backend(args.judge_agent)


def main() -> None:
    args = parse_args()
    try:
        task = task_mod.get_task(args.task)
        backend = build_backend_from_args(args)
        judge_backend = build_judge_backend_from_args(args, backend)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    fixtures = [args.fixture] if args.fixture else discover_fixtures()
    if not fixtures:
        print("no fixtures found", file=sys.stderr)
        raise SystemExit(2)

    # Fail fast for built-in CLIs. Custom wrappers may not support --version.
    try:
        backend.check_available()
    except agent_mod.AgentRunError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc

    try:
        results = [
            run_fixture(f, task, backend, judge_backend, model=args.model)
            for f in fixtures
        ]
    except (agent_mod.AgentRunError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc
    aggregate = write_aggregate(results, task)
    print(json.dumps(aggregate, indent=2, ensure_ascii=False))
    raise SystemExit(check_baseline(aggregate, args.tolerance, baseline_path_for_task(task)))


if __name__ == "__main__":
    main()
