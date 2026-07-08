"""Agent backend tests. These never invoke real model CLIs."""
from types import SimpleNamespace
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench"))

import agents  # noqa: E402


SKILL_SRC = Path(__file__).resolve().parent.parent / "vendor" / "skills" / "codebase-analysis"


def make_skill(tmp_path, name="solution-design"):
    skill_src = tmp_path / name
    skill_src.mkdir()
    (skill_src / "SKILL.md").write_text(f"# {name}")
    return skill_src


def test_codex_backend_installs_skill_under_codex_dir(tmp_path):
    backend = agents.CodexBackend(binary="codex")

    backend.install_skill(tmp_path, SKILL_SRC)

    assert (tmp_path / ".codex" / "skills" / "codebase-analysis" / "SKILL.md").exists()


def test_codex_backend_installs_skill_using_source_dir_name(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    agents.CodexBackend(binary="codex").install_skill(workspace, make_skill(tmp_path))

    assert (workspace / ".codex" / "skills" / "solution-design" / "SKILL.md").exists()


def test_codex_backend_runs_noninteractive_exec(monkeypatch, tmp_path):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(agents.subprocess, "run", fake_run)

    result = agents.CodexBackend(binary="codex").run(
        "prompt", tmp_path, timeout=123, sandbox="workspace-write"
    )

    assert result.stdout == "ok"
    cmd, kwargs = calls[0]
    assert cmd == [
        "codex",
        "--ask-for-approval",
        "never",
        "exec",
        "--cd",
        str(tmp_path),
        "--sandbox",
        "workspace-write",
        "--ephemeral",
        "--color",
        "never",
        "-",
    ]
    assert kwargs["cwd"] == tmp_path
    assert kwargs["input"] == "prompt"
    assert kwargs["timeout"] == 123


def test_claude_backend_installs_skill_under_claude_dir(tmp_path):
    backend = agents.ClaudeBackend(binary="claude")

    backend.install_skill(tmp_path, SKILL_SRC)

    assert (tmp_path / ".claude" / "skills" / "codebase-analysis" / "SKILL.md").exists()


def test_claude_backend_installs_skill_using_source_dir_name(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    agents.ClaudeBackend(binary="claude").install_skill(workspace, make_skill(tmp_path))

    assert (workspace / ".claude" / "skills" / "solution-design" / "SKILL.md").exists()


def test_claude_backend_runs_previous_prompt_command(monkeypatch, tmp_path):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(agents.subprocess, "run", fake_run)

    agents.ClaudeBackend(binary="claude").run("prompt", tmp_path, timeout=123)

    cmd, kwargs = calls[0]
    assert cmd[:6] == [
        "claude",
        "-p",
        "prompt",
        "--permission-mode",
        "acceptEdits",
        "--allowedTools",
    ]
    assert "Write" in cmd
    assert "Task" in cmd
    assert kwargs["cwd"] == tmp_path
    assert kwargs["input"] is None


def test_custom_backend_installs_both_skill_locations(tmp_path):
    backend = agents.CustomBackend(command="./run-agent")

    backend.install_skill(tmp_path, SKILL_SRC)

    assert (tmp_path / ".codex" / "skills" / "codebase-analysis" / "SKILL.md").exists()
    assert (tmp_path / ".claude" / "skills" / "codebase-analysis" / "SKILL.md").exists()


def test_custom_backend_installs_named_skill_in_both_locations(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    agents.CustomBackend(command="./run-agent").install_skill(workspace, make_skill(tmp_path))

    assert (workspace / ".codex" / "skills" / "solution-design" / "SKILL.md").exists()
    assert (workspace / ".claude" / "skills" / "solution-design" / "SKILL.md").exists()


def test_custom_backend_requires_command():
    with pytest.raises(ValueError, match="--agent-cmd"):
        agents.CustomBackend(command="")


def test_custom_backend_runs_command_with_prompt_on_stdin(monkeypatch, tmp_path):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(agents.subprocess, "run", fake_run)

    agents.CustomBackend(command="pi run --model deepseek/test").run(
        "prompt", tmp_path, timeout=123
    )

    cmd, kwargs = calls[0]
    assert cmd == ["pi", "run", "--model", "deepseek/test"]
    assert kwargs["cwd"] == tmp_path
    assert kwargs["input"] == "prompt"


def test_backend_error_names_backend_and_stderr(monkeypatch, tmp_path):
    def fake_run(cmd, **kwargs):
        return SimpleNamespace(returncode=2, stdout="partial stdout", stderr="bad stderr")

    monkeypatch.setattr(agents.subprocess, "run", fake_run)

    with pytest.raises(agents.AgentRunError, match="codex.*bad stderr"):
        agents.CodexBackend(binary="codex").run("prompt", tmp_path, timeout=123)


def test_check_available_names_missing_builtin_binary(monkeypatch):
    def fake_run(cmd, **kwargs):
        raise FileNotFoundError(cmd[0])

    monkeypatch.setattr(agents.subprocess, "run", fake_run)

    with pytest.raises(agents.AgentRunError, match="claude.*binary not found"):
        agents.ClaudeBackend(binary="missing-claude").check_available()


def test_build_backend_rejects_unknown_agent():
    with pytest.raises(ValueError, match="codex, claude, custom"):
        agents.build_backend("missing")
