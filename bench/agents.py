"""Agent backend adapters for running benchmark tasks."""
from __future__ import annotations

from dataclasses import dataclass
import shlex
import shutil
import subprocess
from pathlib import Path


ALLOWED_CLAUDE_TOOLS = [
    "Bash", "Read", "Grep", "Glob", "Edit", "Write", "Skill", "Task", "TodoWrite",
]


class AgentRunError(RuntimeError):
    """Raised when an agent command cannot complete successfully."""


def _copy_skill(skill_src: Path, skill_dst: Path) -> None:
    if skill_dst.exists():
        shutil.rmtree(skill_dst)
    skill_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(skill_src, skill_dst)


def _copy_rules(rules_src: Path, rules_dst: Path) -> None:
    shutil.copyfile(rules_src, rules_dst)


def _check_result(name: str, proc: subprocess.CompletedProcess) -> subprocess.CompletedProcess:
    if proc.returncode == 0:
        return proc
    stderr = (proc.stderr or "").strip()
    stdout = (proc.stdout or "").strip()
    detail = stderr or stdout or "no output"
    raise AgentRunError(f"{name} agent failed ({proc.returncode}): {detail}")


@dataclass
class CodexBackend:
    binary: str = "codex"
    name: str = "codex"

    def install_skill(self, workspace: Path, skill_src: Path) -> None:
        _copy_skill(skill_src, workspace / ".codex" / "skills" / skill_src.name)

    def install_rules(self, workspace: Path, rules_src: Path) -> None:
        _copy_rules(rules_src, workspace / "AGENTS.md")

    def check_available(self) -> None:
        try:
            proc = subprocess.run([self.binary, "--version"], capture_output=True, text=True)
        except FileNotFoundError as exc:
            raise AgentRunError(f"{self.name} agent binary not found: {self.binary}") from exc
        _check_result(self.name, proc)

    def run(
        self,
        prompt: str,
        workspace: Path,
        timeout: int,
        sandbox: str = "workspace-write",
    ) -> subprocess.CompletedProcess:
        cmd = [
            self.binary,
            "--ask-for-approval",
            "never",
            "exec",
            "--cd",
            str(workspace),
            "--sandbox",
            sandbox,
            "--ephemeral",
            "--color",
            "never",
            "-",
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=workspace,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise AgentRunError(f"{self.name} agent timed out after {timeout}s") from exc
        except FileNotFoundError as exc:
            raise AgentRunError(f"{self.name} agent binary not found: {self.binary}") from exc
        return _check_result(self.name, proc)


@dataclass
class ClaudeBackend:
    binary: str = "claude"
    name: str = "claude"

    def install_skill(self, workspace: Path, skill_src: Path) -> None:
        _copy_skill(skill_src, workspace / ".claude" / "skills" / skill_src.name)

    def install_rules(self, workspace: Path, rules_src: Path) -> None:
        _copy_rules(rules_src, workspace / "CLAUDE.md")

    def check_available(self) -> None:
        try:
            proc = subprocess.run([self.binary, "--version"], capture_output=True, text=True)
        except FileNotFoundError as exc:
            raise AgentRunError(f"{self.name} agent binary not found: {self.binary}") from exc
        _check_result(self.name, proc)

    def run(
        self,
        prompt: str,
        workspace: Path,
        timeout: int,
        sandbox: str = "workspace-write",
    ) -> subprocess.CompletedProcess:
        del sandbox
        cmd = [
            self.binary,
            "-p",
            prompt,
            "--permission-mode",
            "acceptEdits",
            "--allowedTools",
            *ALLOWED_CLAUDE_TOOLS,
        ]
        try:
            proc = subprocess.run(
                cmd,
                cwd=workspace,
                input=None,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise AgentRunError(f"{self.name} agent timed out after {timeout}s") from exc
        except FileNotFoundError as exc:
            raise AgentRunError(f"{self.name} agent binary not found: {self.binary}") from exc
        return _check_result(self.name, proc)


@dataclass
class CustomBackend:
    command: str
    name: str = "custom"

    def __post_init__(self) -> None:
        if not self.command.strip():
            raise ValueError("--agent-cmd is required when --agent custom is used")

    def install_skill(self, workspace: Path, skill_src: Path) -> None:
        _copy_skill(skill_src, workspace / ".codex" / "skills" / skill_src.name)
        _copy_skill(skill_src, workspace / ".claude" / "skills" / skill_src.name)

    def install_rules(self, workspace: Path, rules_src: Path) -> None:
        _copy_rules(rules_src, workspace / "AGENTS.md")

    def check_available(self) -> None:
        return None

    def run(
        self,
        prompt: str,
        workspace: Path,
        timeout: int,
        sandbox: str = "workspace-write",
    ) -> subprocess.CompletedProcess:
        del sandbox
        cmd = shlex.split(self.command)
        try:
            proc = subprocess.run(
                cmd,
                cwd=workspace,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise AgentRunError(f"{self.name} agent timed out after {timeout}s") from exc
        except FileNotFoundError as exc:
            raise AgentRunError(f"{self.name} agent command not found: {cmd[0]}") from exc
        return _check_result(self.name, proc)


def build_backend(
    agent: str,
    agent_bin: str | None = None,
    agent_cmd: str | None = None,
) -> CodexBackend | ClaudeBackend | CustomBackend:
    if agent == "codex":
        return CodexBackend(binary=agent_bin or "codex")
    if agent == "claude":
        return ClaudeBackend(binary=agent_bin or "claude")
    if agent == "custom":
        return CustomBackend(command=agent_cmd or "")
    raise ValueError("unknown agent. supported agents: codex, claude, custom")
