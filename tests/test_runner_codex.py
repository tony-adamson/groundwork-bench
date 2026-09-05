"""Runner and judge integration tests for agent-backed eval wiring."""
from types import SimpleNamespace
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))

import agents  # noqa: E402
import judge as judge_mod  # noqa: E402
import runner as runner_mod  # noqa: E402
import tasks  # noqa: E402


def test_parse_args_defaults_to_current_state_codex():
    args = runner_mod.parse_args([])

    assert args.task == "current-state"
    assert args.agent == "codex"


def test_deprecated_codex_bin_maps_to_codex_agent_bin():
    args = runner_mod.parse_args(["--codex-bin", "custom-codex"])

    backend = runner_mod.build_backend_from_args(args)

    assert isinstance(backend, agents.CodexBackend)
    assert backend.binary == "custom-codex"


def test_custom_agent_without_command_exits_before_fixture():
    args = runner_mod.parse_args(["--agent", "custom"])

    with pytest.raises(ValueError, match="--agent-cmd"):
        runner_mod.build_backend_from_args(args)


def test_main_unknown_agent_exits_without_traceback(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["runner.py", "--agent", "missing"],
    )

    with pytest.raises(SystemExit) as exc:
        runner_mod.main()

    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert "unknown agent" in captured.err
    assert "Traceback" not in captured.err


def test_main_agent_failure_exits_without_traceback(monkeypatch, capsys):
    class FakeBackend:
        name = "fake"

        def check_available(self):
            return None

    monkeypatch.setattr(sys, "argv", ["runner.py"])
    monkeypatch.setattr(runner_mod, "build_backend_from_args", lambda args: FakeBackend())
    monkeypatch.setattr(runner_mod, "discover_fixtures", lambda: ["mini-api"])

    def fail_fixture(fixture, task, backend, judge_backend, model=None):
        raise agents.AgentRunError("fake agent failed (1): session limit")

    monkeypatch.setattr(runner_mod, "run_fixture", fail_fixture)

    with pytest.raises(SystemExit) as exc:
        runner_mod.main()

    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "fake agent failed" in captured.err
    assert "Traceback" not in captured.err


def test_prepare_workspace_installs_skill_with_selected_backend(tmp_path):
    task = tasks.get_task("current-state")
    backend = agents.ClaudeBackend(binary="claude")

    workspace = runner_mod._prepare_workspace("mini-api", tmp_path, task, backend)

    assert (workspace / ".claude" / "skills" / "codebase-analysis" / "SKILL.md").exists()


def test_prepare_workspace_installs_claude_rules_file_for_claude_backend(tmp_path):
    task = tasks.get_task("implementation")
    backend = agents.ClaudeBackend(binary="claude")

    workspace = runner_mod._prepare_workspace("mini-api", tmp_path, task, backend)

    rules_file = workspace / "CLAUDE.md"
    assert rules_file.exists()
    assert rules_file.read_text() == task.rules_src.read_text()
    assert not (workspace / "AGENTS.md").exists()


def test_prepare_workspace_installs_agents_rules_file_for_codex_backend(tmp_path):
    task = tasks.get_task("implementation")
    backend = agents.CodexBackend(binary="codex")

    workspace = runner_mod._prepare_workspace("mini-api", tmp_path, task, backend)

    rules_file = workspace / "AGENTS.md"
    assert rules_file.exists()
    assert rules_file.read_text() == task.agents_rules_src.read_text()
    assert not (workspace / "CLAUDE.md").exists()


def test_prepare_workspace_installs_agents_rules_file_for_custom_backend(tmp_path):
    task = tasks.get_task("implementation")
    backend = agents.CustomBackend(command="./run-agent")

    workspace = runner_mod._prepare_workspace("mini-api", tmp_path, task, backend)

    rules_file = workspace / "AGENTS.md"
    assert rules_file.exists()
    assert rules_file.read_text() == task.agents_rules_src.read_text()
    assert not (workspace / "CLAUDE.md").exists()


def test_implementation_result_excludes_preinstalled_rules_file(tmp_path):
    task = tasks.get_task("implementation")
    backend = agents.ClaudeBackend(binary="claude")

    workspace = runner_mod._prepare_workspace("mini-api", tmp_path, task, backend)
    (workspace / "README.md").write_text("agent touched this file\n")

    report = task.collect_result(workspace, SimpleNamespace(returncode=0, stdout="", stderr=""))

    assert "CLAUDE.md" not in report


def test_run_agent_reads_task_output(monkeypatch, tmp_path):
    class FakeBackend:
        name = "fake"

        def run(self, prompt, workspace, timeout, sandbox="workspace-write"):
            assert "CURRENT_STATE.md" in prompt
            assert timeout == runner_mod.RUN_TIMEOUT
            (workspace / "CURRENT_STATE.md").write_text("CURRENT_STATE_COMPLETE")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

    report = runner_mod._run_agent(tmp_path, tasks.get_task("current-state"), FakeBackend())

    assert report == "CURRENT_STATE_COMPLETE"


def test_run_agent_passes_solution_request_and_reads_solution_output(tmp_path):
    class FakeBackend:
        name = "fake"

        def run(self, prompt, workspace, timeout, sandbox="workspace-write"):
            assert "Design due dates for todos." in prompt
            assert "SOLUTION.md" in prompt
            (workspace / "SOLUTION.md").write_text("READY_FOR_PLANF3")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

    report = runner_mod._run_agent(
        tmp_path,
        tasks.get_task("solution-design"),
        FakeBackend(),
        request_text="Design due dates for todos.",
    )

    assert report == "READY_FOR_PLANF3"


def test_run_agent_collects_planf3_output(tmp_path):
    class FakeBackend:
        name = "fake"

        def run(self, prompt, workspace, timeout, sandbox="workspace-write"):
            assert "planf3" in prompt
            out = workspace / "specs" / "benchmark-implementation-plan.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("READY_FOR_BUILD")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

    report = runner_mod._run_agent(tmp_path, tasks.get_task("planf3"), FakeBackend())

    assert report == "READY_FOR_BUILD"


def test_run_agent_collects_implementation_diff(tmp_path):
    (tmp_path / "app.py").write_text("VALUE = 1\n")
    runner_mod.subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    runner_mod.subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    runner_mod.subprocess.run(
        ["git", "-c", "user.name=bench", "-c", "user.email=bench@local",
         "commit", "-q", "-m", "fixture snapshot"],
        cwd=tmp_path,
        check=True,
    )

    class FakeBackend:
        name = "fake"

        def run(self, prompt, workspace, timeout, sandbox="workspace-write"):
            assert "approved implementation plan" in prompt
            (workspace / "app.py").write_text("VALUE = 2\n")
            (workspace / "tests").mkdir()
            (workspace / "tests" / "test_app.py").write_text("def test_value(): pass\n")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

    report = runner_mod._run_agent(
        tmp_path,
        tasks.get_task("implementation"),
        FakeBackend(),
    )

    assert "## Git diff" in report
    assert "+VALUE = 2" in report
    assert "tests/test_app.py" in report
    assert "## Final source snapshot" in report


def test_run_fixture_solution_design_writes_solution_result(monkeypatch, tmp_path):
    task = tasks.get_task("solution-design")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod,
        "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: workspace,
    )

    def fake_run_agent(workspace_arg, task_arg, backend, request_text=None):
        assert request_text.startswith("Design the smallest change")
        return (
            "# Block 1. For the human\n"
            "Preserves the existing HTTP API: GET /notes, POST /notes, GET /health.\n"
            "# Block 2. For the agent\n"
            "Current state is in-memory through _notes and _next_id. Add persistence.\n"
            "Non-goals: no auth, no background jobs, no Docker, no PostgreSQL.\n"
            "Validation: pytest unit tests, persistence behavior, and manual smoke.\n"
            "READY_FOR_PLANF3\n"
        )

    monkeypatch.setattr(runner_mod, "_run_agent", fake_run_agent)

    result = runner_mod.run_fixture("mini-api", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert result["task"] == "solution-design"
    assert result["agent"] == "fake"
    out_file = tmp_path / "results" / "mini-api" / result["timestamp"] / "SOLUTION.md"
    assert out_file.exists()
    assert result["deterministic"]["structure"]["found"] == 3


def test_run_fixture_planf3_writes_plan_result(monkeypatch, tmp_path):
    task = tasks.get_task("planf3")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod,
        "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: workspace,
    )

    def fake_run_agent(workspace_arg, task_arg, backend, request_text=None):
        return (
            "# Block 1. For the human\n"
            "Status: READY_FOR_BUILD.\n"
            "# Block 2. For the agent\n"
            "Implementation phases touch app/main.py and app/config.py for NOTES_FILE.\n"
            "Validation commands: pytest with TestClient covers restart and max_notes.\n"
            "Stop conditions: no database, no auth, no background jobs, no new dependency.\n"
        )

    monkeypatch.setattr(runner_mod, "_run_agent", fake_run_agent)

    result = runner_mod.run_fixture("mini-api", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert result["task"] == "planf3"
    out_file = tmp_path / "results" / "mini-api" / result["timestamp"] / "IMPLEMENTATION_PLAN.md"
    assert out_file.exists()
    assert result["deterministic"]["structure"]["found"] == 6


def test_run_fixture_implementation_writes_result(monkeypatch, tmp_path):
    task = tasks.get_task("implementation")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod,
        "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: workspace,
    )

    def fake_run_agent(workspace_arg, task_arg, backend, request_text=None):
        return (
            "# IMPLEMENTATION RESULT\n"
            "## Git diff\n"
            "diff --git a/cli/models.py b/cli/models.py\n"
            "+ due: str | None = None\n"
            "+ def from_dict(d: dict) -> \"Task\":\n"
            "+ d.get(\"due\")\n"
            "diff --git a/cli/todo.py b/cli/todo.py\n"
            "+ argparse\n+ --due\n+ --overdue\n+ --open\n"
            "+ date.fromisoformat\n+ MINI_TODO_PATH\n+ not t.done\n"
            "diff --git a/tests/test_todo.py b/tests/test_todo.py\n"
            "+ pytest\n+ tmp_path\n+ old JSON\n+ overdue\n+ open\n"
            "+ add\n+ list\n+ done\n+ save_tasks\n+ load_tasks\n"
        )

    monkeypatch.setattr(runner_mod, "_run_agent", fake_run_agent)

    result = runner_mod.run_fixture("mini-cli", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert result["task"] == "implementation"
    out_file = tmp_path / "results" / "mini-cli" / result["timestamp"] / "IMPLEMENTATION_RESULT.md"
    assert out_file.exists()
    assert result["deterministic"]["behavior"]["found"] == 6


def test_write_aggregate_includes_task(tmp_path, monkeypatch):
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path)
    task = tasks.get_task("solution-design")

    aggregate = runner_mod.write_aggregate([
        {"fixture": "mini-api", "final_score": 1.0, "timestamp": "ts", "task": task.name,
         "agent": "codex", "judge_agent": "claude"}
    ], task)

    assert aggregate["task"] == "solution-design"
    assert aggregate["fixtures"] == {"mini-api": 1.0}
    assert aggregate["agent"] == "codex"
    assert aggregate["judge_agent"] == "claude"


def test_judge_agent_defaults_to_same_backend():
    args = runner_mod.parse_args([])
    backend = agents.CodexBackend()

    assert runner_mod.build_judge_backend_from_args(args, backend) is backend


def test_no_judge_disables_judge_backend():
    args = runner_mod.parse_args(["--no-judge"])

    assert runner_mod.build_judge_backend_from_args(args, agents.CodexBackend()) is None


def test_judge_agent_none_disables_judge_backend():
    args = runner_mod.parse_args(["--judge-agent", "none"])

    assert runner_mod.build_judge_backend_from_args(args, agents.CodexBackend()) is None


def test_judge_agent_can_differ_from_agent_under_test():
    args = runner_mod.parse_args(["--agent", "codex", "--judge-agent", "claude"])

    judge = runner_mod.build_judge_backend_from_args(args, agents.CodexBackend())

    assert isinstance(judge, agents.ClaudeBackend)


def test_judge_agent_custom_requires_judge_cmd():
    args = runner_mod.parse_args(["--judge-agent", "custom"])

    with pytest.raises(ValueError, match="--judge-cmd"):
        runner_mod.build_judge_backend_from_args(args, agents.CodexBackend())


def test_judge_agent_custom_builds_custom_backend():
    args = runner_mod.parse_args(["--judge-agent", "custom", "--judge-cmd", "./judge"])

    judge = runner_mod.build_judge_backend_from_args(args, agents.CodexBackend())

    assert isinstance(judge, agents.CustomBackend)
    assert judge.command == "./judge"


def test_run_fixture_leaves_no_result_dir_when_agent_fails(monkeypatch, tmp_path):
    task = tasks.get_task("current-state")
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod, "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: tmp,
    )

    def failing_run_agent(workspace_arg, task_arg, backend, request_text=None):
        raise agents.AgentRunError("boom")

    monkeypatch.setattr(runner_mod, "_run_agent", failing_run_agent)

    with pytest.raises(agents.AgentRunError):
        runner_mod.run_fixture(
            "mini-api", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert not (tmp_path / "results").exists()


def test_run_fixture_records_positive_wall_seconds(monkeypatch, tmp_path):
    task = tasks.get_task("current-state")
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod, "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: tmp,
    )

    def slow_run_agent(workspace_arg, task_arg, backend, request_text=None):
        runner_mod.time.sleep(0.01)
        return "CURRENT_STATE_COMPLETE"

    monkeypatch.setattr(runner_mod, "_run_agent", slow_run_agent)

    result = runner_mod.run_fixture(
        "mini-api", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert isinstance(result["wall_seconds"], float)
    assert result["wall_seconds"] > 0


def test_run_fixture_reads_cost_and_tokens_from_usage_file(monkeypatch, tmp_path):
    task = tasks.get_task("current-state")
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod, "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: tmp,
    )

    def fake_run_agent(workspace_arg, task_arg, backend, request_text=None):
        # Simulates scripts/omp-runner.sh writing the sidecar the runner
        # points BENCH_USAGE_FILE at before launching the agent subprocess.
        usage_file = Path(os.environ["BENCH_USAGE_FILE"])
        usage_file.write_text(json.dumps({
            "cost_usd": 0.0123,
            "input_tokens": 100,
            "output_tokens": 20,
            "cache_read_tokens": 5,
            "reasoning_tokens": 3,
            "turns": 1,
        }))
        return "CURRENT_STATE_COMPLETE"

    monkeypatch.setattr(runner_mod, "_run_agent", fake_run_agent)

    result = runner_mod.run_fixture(
        "mini-api", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert result["cost_usd"] == 0.0123
    assert result["tokens"] == {"input": 100, "output": 20, "cache_read": 5, "reasoning": 3}


def test_run_fixture_cost_and_tokens_are_none_without_usage_file(monkeypatch, tmp_path):
    task = tasks.get_task("current-state")
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod, "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: tmp,
    )
    monkeypatch.setattr(
        runner_mod, "_run_agent",
        lambda workspace_arg, task_arg, backend, request_text=None: "CURRENT_STATE_COMPLETE",
    )

    result = runner_mod.run_fixture(
        "mini-api", task, SimpleNamespace(name="fake"), judge_backend=None)

    assert result["cost_usd"] is None
    assert result["tokens"] is None


def test_run_fixture_model_flag_sets_env_and_record(monkeypatch, tmp_path):
    task = tasks.get_task("current-state")
    monkeypatch.delenv("BENCH_MODEL", raising=False)
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.setattr(
        runner_mod, "_prepare_workspace",
        lambda fixture, tmp, task_arg, backend: tmp,
    )
    seen = {}

    def fake_run_agent(workspace_arg, task_arg, backend, request_text=None):
        seen["BENCH_MODEL"] = os.environ.get("BENCH_MODEL")
        return "CURRENT_STATE_COMPLETE"

    monkeypatch.setattr(runner_mod, "_run_agent", fake_run_agent)

    result = runner_mod.run_fixture(
        "mini-api", task, SimpleNamespace(name="fake"), judge_backend=None, model="foo")

    assert seen["BENCH_MODEL"] == "foo"
    assert result["model"] == "foo"


def test_write_aggregate_includes_cost_and_wall_totals(tmp_path, monkeypatch):
    monkeypatch.setattr(runner_mod, "RESULTS_DIR", tmp_path)
    task = tasks.get_task("current-state")

    aggregate = runner_mod.write_aggregate([
        {"fixture": "mini-api", "final_score": 1.0, "timestamp": "ts", "task": task.name,
         "agent": "custom", "judge_agent": None, "model": "foo",
         "wall_seconds": 1.5, "cost_usd": 0.1},
        {"fixture": "mini-cli", "final_score": 1.0, "timestamp": "ts", "task": task.name,
         "agent": "custom", "judge_agent": None, "model": "foo",
         "wall_seconds": 2.5, "cost_usd": 0.2},
    ], task)

    assert aggregate["model"] == "foo"
    assert aggregate["wall_seconds"] == {"mini-api": 1.5, "mini-cli": 2.5}
    assert aggregate["cost_usd"] == {"mini-api": 0.1, "mini-cli": 0.2}
    assert aggregate["wall_seconds_total"] == 4.0
    assert aggregate["cost_usd_total"] == 0.3


def test_solution_design_baseline_is_skipped_when_missing(tmp_path, capsys):
    aggregate = {"task": "solution-design", "aggregate_final": 0.0}

    result = runner_mod.check_baseline(aggregate, 0.05, tmp_path / "missing-baseline.json")

    assert result == 0
    assert "skipping regression gate" in capsys.readouterr().out


def test_task_specific_baselines():
    assert runner_mod.baseline_path_for_task(tasks.get_task("current-state")).name == "baseline.json"
    assert runner_mod.baseline_path_for_task(tasks.get_task("planf3")).name == "baseline.planf3.json"
    assert (
        runner_mod.baseline_path_for_task(tasks.get_task("implementation")).name
        == "baseline.implementation.json"
    )


def test_judge_uses_selected_backend():
    class FakeBackend:
        name = "fake"

        def run(self, prompt, workspace, timeout, sandbox="workspace-write"):
            assert sandbox == "read-only"
            assert prompt.endswith("Return only the JSON object described in the rubric.")
            return SimpleNamespace(
                returncode=0,
                stdout=(
                    '{"completeness":{"score":5,"reason":"ok"},'
                    '"accuracy":{"score":4,"reason":"ok"},'
                    '"evidence":{"score":3,"reason":"ok"}}'
                ),
                stderr="",
            )

    result = judge_mod.run_judge("report text", FakeBackend())

    assert result["judge_normalized"] == 0.8


def test_judge_uses_selected_rubric(tmp_path):
    rubric = tmp_path / "solution_rubric.md"
    rubric.write_text("# SOLUTION rubric\n")

    class FakeBackend:
        name = "fake"

        def run(self, prompt, workspace, timeout, sandbox="workspace-write"):
            assert prompt.startswith("# SOLUTION rubric")
            return SimpleNamespace(
                returncode=0,
                stdout=(
                    '{"completeness":{"score":5,"reason":"ok"},'
                    '"accuracy":{"score":5,"reason":"ok"},'
                    '"evidence":{"score":5,"reason":"ok"}}'
                ),
                stderr="",
            )

    result = judge_mod.run_judge("report text", FakeBackend(), rubric_path=rubric)

    assert result["judge_normalized"] == 1.0
