"""Task contract tests for benchmark tasks."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))

import agents  # noqa: E402
import score  # noqa: E402
import tasks  # noqa: E402


def test_get_current_state_task_contract():
    task = tasks.get_task("current-state")

    assert task.name == "current-state"
    assert task.output_file == "CURRENT_STATE.md"
    assert task.result_file == "CURRENT_STATE.md"
    assert task.skill_src.name == "codebase-analysis"


def test_get_solution_design_task_contract():
    task = tasks.get_task("solution-design")

    assert task.name == "solution-design"
    assert task.output_file == "SOLUTION.md"
    assert task.result_file == "SOLUTION.md"
    assert task.skill_src.name == "solution-design"


def test_get_planf3_task_contract():
    task = tasks.get_task("planf3")

    assert task.name == "planf3"
    assert task.output_file == "specs/benchmark-implementation-plan.md"
    assert task.result_file == "IMPLEMENTATION_PLAN.md"
    assert task.skill_src.name == "planf3"


def test_get_implementation_task_contract():
    task = tasks.get_task("implementation")

    assert task.name == "implementation"
    assert task.output_file == "IMPLEMENTATION_RESULT.md"
    assert task.result_file == "IMPLEMENTATION_RESULT.md"
    assert task.skill_src is None


def test_tasks_map_to_expected_scorers():
    assert tasks.get_task("current-state").scorer is score.score_report
    assert tasks.get_task("solution-design").scorer is score.score_solution_design
    assert tasks.get_task("planf3").scorer is score.score_planf3
    assert tasks.get_task("implementation").scorer is score.score_implementation


def test_unknown_task_lists_current_state():
    with pytest.raises(ValueError, match="current-state.*solution-design.*planf3.*implementation"):
        tasks.get_task("missing-task")


def test_current_state_prompt_mentions_codex_skill_path():
    prompt = tasks.get_task("current-state").prompt_for(agents.CodexBackend())

    assert ".codex/skills/codebase-analysis/SKILL.md" in prompt
    assert "CURRENT_STATE.md" in prompt
    assert "Do not modify any source file other than CURRENT_STATE.md" in prompt


def test_current_state_prompt_mentions_claude_skill_path():
    prompt = tasks.get_task("current-state").prompt_for(agents.ClaudeBackend())

    assert ".claude/skills/codebase-analysis" in prompt
    assert ".codex/skills/codebase-analysis/SKILL.md" not in prompt


def test_current_state_prompt_mentions_both_paths_for_custom_backend():
    prompt = tasks.get_task("current-state").prompt_for(
        agents.CustomBackend(command="./run-agent")
    )

    assert ".codex/skills/codebase-analysis/SKILL.md" in prompt
    assert ".claude/skills/codebase-analysis" in prompt


def test_solution_design_prompt_mentions_codex_skill_path_and_request():
    prompt = tasks.get_task("solution-design").prompt_for(
        agents.CodexBackend(),
        "Design the smallest change to persist notes.",
    )

    assert ".codex/skills/solution-design/SKILL.md" in prompt
    assert "Design the smallest change to persist notes." in prompt
    assert "SOLUTION.md" in prompt
    assert "Do not modify source files" in prompt
    assert "Do not modify CURRENT_STATE.md" in prompt


def test_solution_design_prompt_mentions_claude_skill_path():
    prompt = tasks.get_task("solution-design").prompt_for(
        agents.ClaudeBackend(),
        "Design the smallest change to persist notes.",
    )

    assert ".claude/skills/solution-design" in prompt
    assert ".codex/skills/solution-design/SKILL.md" not in prompt


def test_solution_design_prompt_mentions_both_paths_for_custom_backend():
    prompt = tasks.get_task("solution-design").prompt_for(
        agents.CustomBackend(command="./run-agent"),
        "Design the smallest change to persist notes.",
    )

    assert ".codex/skills/solution-design/SKILL.md" in prompt
    assert ".claude/skills/solution-design" in prompt


def test_planf3_prompt_mentions_codex_skill_path_and_plan_output():
    prompt = tasks.get_task("planf3").prompt_for(agents.CodexBackend())

    assert ".codex/skills/planf3/SKILL.md" in prompt
    assert "specs/benchmark-implementation-plan.md" in prompt
    assert "READY_FOR_BUILD" in prompt
    assert "Do not modify source files" in prompt
    assert "Modify only the requested plan file" in prompt


def test_planf3_prepare_workspace_writes_solution(tmp_path):
    task = tasks.get_task("planf3")

    task.prepare_workspace("mini-api", tmp_path)

    assert (tmp_path / "SOLUTION.md").read_text().startswith("# SOLUTION.md")


def test_implementation_prompt_points_at_solution_and_plan():
    prompt = tasks.get_task("implementation").prompt_for(agents.CodexBackend())

    assert "SOLUTION.md" in prompt
    assert "specs/benchmark-implementation-plan.md" in prompt
    assert "Do not modify `SOLUTION.md`" in prompt
    assert "Do not commit" in prompt


def test_implementation_prepare_workspace_writes_inputs(tmp_path):
    task = tasks.get_task("implementation")

    task.prepare_workspace("mini-cli", tmp_path)

    assert (tmp_path / "SOLUTION.md").exists()
    assert (tmp_path / "specs" / "benchmark-implementation-plan.md").exists()
