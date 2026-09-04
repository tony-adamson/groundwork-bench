"""Benchmark task definitions."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import subprocess

import agents
import score


REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_OUTPUT_FILE = "specs/benchmark-implementation-plan.md"


def _fixture_file(fixture: str, suffix: str) -> Path:
    return REPO_ROOT / "fixtures" / f"{fixture}.{suffix}"


def _read_output_file(output_file: str, workspace: Path, proc: subprocess.CompletedProcess) -> str:
    report = workspace / output_file
    if not report.exists():
        raise RuntimeError(
            f"agent did not produce {output_file}.\n"
            f"stdout tail:\n{proc.stdout[-2000:]}\n"
            f"stderr tail:\n{proc.stderr[-2000:]}"
        )
    return report.read_text()


def _iter_snapshot_files(workspace: Path) -> list[Path]:
    ignored_parts = {
        ".git", ".codex", ".claude", ".pytest_cache", ".mypy_cache", ".ruff_cache",
        "specs", "__pycache__",
    }
    ignored_names = {"SOLUTION.md", "CURRENT_STATE.md", "CLAUDE.md", "AGENTS.md"}
    files: list[Path] = []
    for path in workspace.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(workspace)
        if (
            rel.name in ignored_names
            or any(part in ignored_parts for part in rel.parts)
            or any(part.startswith(".") for part in rel.parts)
        ):
            continue
        files.append(rel)
    return sorted(files)


def _collect_implementation_result(
    workspace: Path,
    proc: subprocess.CompletedProcess,
) -> str:
    subprocess.run(["git", "add", "-N", "."], cwd=workspace, check=True)
    diff_proc = subprocess.run(
        ["git", "diff", "--binary", "--", "."],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=True,
    )
    diff_text = diff_proc.stdout
    if not diff_text.strip():
        raise RuntimeError(
            "agent did not produce implementation changes.\n"
            f"stdout tail:\n{proc.stdout[-2000:]}\n"
            f"stderr tail:\n{proc.stderr[-2000:]}"
        )

    parts = [
        "# IMPLEMENTATION RESULT",
        "",
        "## Git diff",
        "",
        "```diff",
        diff_text.rstrip(),
        "```",
        "",
        "## Final source snapshot",
    ]
    for rel in _iter_snapshot_files(workspace):
        parts.extend([
            "",
            f"### {rel.as_posix()}",
            "",
            "```text",
            (workspace / rel).read_text(errors="replace").rstrip(),
            "```",
        ])
    return "\n".join(parts) + "\n"


def _skill_location(
    skill_name: str,
    backend: agents.CodexBackend | agents.ClaudeBackend | agents.CustomBackend,
) -> str:
    if isinstance(backend, agents.CodexBackend):
        return f"`.codex/skills/{skill_name}/SKILL.md`"
    if isinstance(backend, agents.ClaudeBackend):
        return f"`.claude/skills/{skill_name}`"
    return (
        f"`.codex/skills/{skill_name}/SKILL.md` and "
        f"`.claude/skills/{skill_name}`"
    )


@dataclass(frozen=True)
class CurrentStateTask:
    name: str = "current-state"
    output_file: str = "CURRENT_STATE.md"
    result_file: str = "CURRENT_STATE.md"
    skill_src: Path = REPO_ROOT / "vendor" / "skills" / "codebase-analysis"
    rules_src: Path | None = None
    rubric_path: Path = REPO_ROOT / "bench" / "rubric.md"
    # staticmethod so the function reference is not bound as a method on access.
    scorer: Callable[[str, dict], dict] = staticmethod(score.score_report)

    def ground_truth_path(self, fixture: str) -> Path:
        return REPO_ROOT / "fixtures" / f"{fixture}.ground_truth.json"

    def request_text(self, fixture: str) -> str | None:
        del fixture
        return None

    def prepare_workspace(self, fixture: str, workspace: Path) -> None:
        del fixture, workspace

    def collect_result(self, workspace: Path, proc: subprocess.CompletedProcess) -> str:
        return _read_output_file(self.output_file, workspace, proc)

    def prompt_for(
        self,
        backend: agents.CodexBackend | agents.ClaudeBackend | agents.CustomBackend,
        request_text: str | None = None,
    ) -> str:
        del request_text
        skill_location = _skill_location(self.skill_src.name, backend)
        return (
            "You are running inside a small repository located at the current working "
            f"directory. Read and apply the `codebase-analysis` skill available at "
            f"{skill_location} to this repository.\n\n"
            "Produce the file `CURRENT_STATE.md` in the repository root, following the "
            "skill's structure: a human block and an agent block, with FACT / "
            "INFERENCE / UNKNOWN markers, key files, entry points, the technology "
            "stack, and evidence. Analyze only what actually exists in this repository; "
            "do not invent files, frameworks, or dependencies.\n\n"
            "Write CURRENT_STATE.md in English. End with the status line "
            "`CURRENT_STATE_COMPLETE` or `CURRENT_STATE_PARTIAL`. Do not modify any "
            "source file other than CURRENT_STATE.md."
        )


@dataclass(frozen=True)
class SolutionDesignTask:
    name: str = "solution-design"
    output_file: str = "SOLUTION.md"
    result_file: str = "SOLUTION.md"
    skill_src: Path = REPO_ROOT / "vendor" / "skills" / "solution-design"
    rules_src: Path | None = None
    rubric_path: Path = REPO_ROOT / "bench" / "solution_rubric.md"
    scorer: Callable[[str, dict], dict] = staticmethod(score.score_solution_design)

    def ground_truth_path(self, fixture: str) -> Path:
        return REPO_ROOT / "fixtures" / f"{fixture}.solution_truth.json"

    def request_text(self, fixture: str) -> str | None:
        return _fixture_file(fixture, "solution_request.md").read_text()

    def prepare_workspace(self, fixture: str, workspace: Path) -> None:
        del fixture, workspace

    def collect_result(self, workspace: Path, proc: subprocess.CompletedProcess) -> str:
        return _read_output_file(self.output_file, workspace, proc)

    def prompt_for(
        self,
        backend: agents.CodexBackend | agents.ClaudeBackend | agents.CustomBackend,
        request_text: str | None = None,
    ) -> str:
        if not request_text:
            raise ValueError("solution-design task requires fixture request text")
        skill_location = _skill_location(self.skill_src.name, backend)
        return (
            "You are running inside a small repository located at the current working "
            f"directory. Read and apply the `solution-design` skill available at "
            f"{skill_location} to this repository.\n\n"
            "The user request for this benchmark fixture is:\n\n"
            f"{request_text.strip()}\n\n"
            "Produce the file `SOLUTION.md` in the repository root, following the "
            "skill's required two-block structure and minimal-sufficient-solution "
            "rules. Analyze only what actually exists in this repository; do not "
            "invent files, frameworks, dependencies, deployment systems, or product "
            "requirements.\n\n"
            "Write SOLUTION.md in English. End with exactly one final status from "
            "the skill contract: `READY_FOR_PLANF3`, `BLOCKED`, or "
            "`BLOCKED_BY_SCOPE_OVERDESIGN`. Do not modify source files, tests, "
            "configs, or generated analysis artifacts. Do not modify CURRENT_STATE.md. "
            "Modify only SOLUTION.md."
        )


@dataclass(frozen=True)
class PlanF3Task:
    name: str = "planf3"
    output_file: str = PLAN_OUTPUT_FILE
    result_file: str = "IMPLEMENTATION_PLAN.md"
    skill_src: Path = REPO_ROOT / "vendor" / "skills" / "planf3"
    rules_src: Path | None = None
    rubric_path: Path = REPO_ROOT / "bench" / "planf3_rubric.md"
    scorer: Callable[[str, dict], dict] = staticmethod(score.score_planf3)

    def ground_truth_path(self, fixture: str) -> Path:
        return _fixture_file(fixture, "planf3_truth.json")

    def request_text(self, fixture: str) -> str | None:
        del fixture
        return None

    def prepare_workspace(self, fixture: str, workspace: Path) -> None:
        (workspace / "SOLUTION.md").write_text(
            _fixture_file(fixture, "planf3_solution.md").read_text()
        )

    def collect_result(self, workspace: Path, proc: subprocess.CompletedProcess) -> str:
        return _read_output_file(self.output_file, workspace, proc)

    def prompt_for(
        self,
        backend: agents.CodexBackend | agents.ClaudeBackend | agents.CustomBackend,
        request_text: str | None = None,
    ) -> str:
        del request_text
        skill_location = _skill_location(self.skill_src.name, backend)
        return (
            "You are running inside a small repository located at the current working "
            f"directory. Read and apply the `planf3` skill available at "
            f"{skill_location} to the existing `SOLUTION.md` in this repository.\n\n"
            f"Produce exactly one implementation plan at `{self.output_file}`. The "
            "plan must use the PlanF3 two-block structure, include a clear "
            "`READY_FOR_BUILD` status unless the supplied solution is blocked, map "
            "requirements to implementation phases, define minimality boundaries, "
            "list validation commands, and include stop conditions.\n\n"
            "Do not modify source files, tests, configs, README files, "
            "`CURRENT_STATE.md`, or `SOLUTION.md`. Modify only the requested plan "
            "file under `specs/`."
        )


@dataclass(frozen=True)
class ImplementationTask:
    name: str = "implementation"
    output_file: str = "IMPLEMENTATION_RESULT.md"
    result_file: str = "IMPLEMENTATION_RESULT.md"
    skill_src: Path | None = None
    rules_src: Path | None = REPO_ROOT / "vendor" / "claude" / "CLAUDE.md"
    agents_rules_src: Path | None = REPO_ROOT / "vendor" / "agents" / "AGENTS.md"
    rubric_path: Path = REPO_ROOT / "bench" / "implementation_rubric.md"
    scorer: Callable[[str, dict], dict] = staticmethod(score.score_implementation)
    plan_path: str = PLAN_OUTPUT_FILE

    def ground_truth_path(self, fixture: str) -> Path:
        return _fixture_file(fixture, "implementation_truth.json")

    def request_text(self, fixture: str) -> str | None:
        del fixture
        return None

    def prepare_workspace(self, fixture: str, workspace: Path) -> None:
        (workspace / "SOLUTION.md").write_text(
            _fixture_file(fixture, "implementation_solution.md").read_text()
        )
        plan = workspace / self.plan_path
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text(_fixture_file(fixture, "implementation_plan.md").read_text())

    def collect_result(self, workspace: Path, proc: subprocess.CompletedProcess) -> str:
        return _collect_implementation_result(workspace, proc)

    def prompt_for(
        self,
        backend: agents.CodexBackend | agents.ClaudeBackend | agents.CustomBackend,
        request_text: str | None = None,
    ) -> str:
        del backend, request_text
        return (
            "You are running inside a small repository located at the current working "
            "directory. The repository root contains `SOLUTION.md`; the approved "
            f"implementation plan is `{self.plan_path}`.\n\n"
            "Implement the approved plan with the smallest source diff that satisfies "
            "its observable requirements. Preserve existing public behavior unless "
            "the plan explicitly changes it. You may add or update tests only when "
            "the plan asks for validation coverage.\n\n"
            "Do not modify `SOLUTION.md`, files under `specs/`, skill files, the "
            "rules file (`CLAUDE.md` or `AGENTS.md`), or benchmark harness files. "
            "Do not commit, push, deploy, install global packages, call production "
            "services, or perform destructive operations. Keep all changes inside "
            "this fixture workspace."
        )


Task = CurrentStateTask | SolutionDesignTask | PlanF3Task | ImplementationTask


def get_task(name: str) -> Task:
    if name == "current-state":
        return CurrentStateTask()
    if name == "solution-design":
        return SolutionDesignTask()
    if name == "planf3":
        return PlanF3Task()
    if name == "implementation":
        return ImplementationTask()
    raise ValueError(
        "unknown task. supported tasks: current-state, solution-design, planf3, implementation"
    )
