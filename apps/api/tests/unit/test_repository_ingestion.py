"""Clone command construction and failure mapping (subprocess faked)."""

from pathlib import Path

import app.services.repository_ingestion as ingestion
from app.services.errors import AnalysisError
from app.services.github_url import parse_github_repository_url


class _Completed:
    def __init__(self, returncode: int, stderr: str = "") -> None:
        self.returncode = returncode
        self.stderr = stderr


def _ref():
    return parse_github_repository_url("https://github.com/sindresorhus/ky")


def test_clone_command_is_safe_argv(monkeypatch, tmp_path):
    captured = {}

    def fake_run(command, **kwargs):
        if "clone" in command:
            captured["command"] = command
            captured["kwargs"] = kwargs
        return _Completed(0)

    monkeypatch.setattr(ingestion.subprocess, "run", fake_run)
    ingestion.clone_repository(_ref(), tmp_path / "repo", timeout_seconds=30)

    command = captured["command"]
    assert command[0] == "git"
    assert "clone" in command
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["timeout"] == 30
    assert "--depth" in command and "1" in command
    assert "--recurse-submodules=no" in command
    assert "--no-tags" in command
    # Clone URL is rebuilt from validated parts, never the raw input.
    assert "https://github.com/sindresorhus/ky.git" in command
    assert captured["kwargs"]["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_clone_not_found_maps_to_404(monkeypatch, tmp_path):
    def fake_run(command, **kwargs):
        return _Completed(128, "fatal: repository not found")

    monkeypatch.setattr(ingestion.subprocess, "run", fake_run)
    try:
        ingestion.clone_repository(_ref(), tmp_path / "repo", timeout_seconds=30)
        raise AssertionError("expected AnalysisError")
    except AnalysisError as exc:
        assert exc.code == "repository_not_found"
        assert exc.status_code == 404


def test_clone_network_failure_maps_to_502_without_leaking_stderr(monkeypatch, tmp_path):
    def fake_run(command, **kwargs):
        return _Completed(128, "fatal: unable to connect to github.com:443")

    monkeypatch.setattr(ingestion.subprocess, "run", fake_run)
    try:
        ingestion.clone_repository(_ref(), tmp_path / "repo", timeout_seconds=30)
        raise AssertionError("expected AnalysisError")
    except AnalysisError as exc:
        assert exc.code == "clone_failed"
        assert exc.status_code == 502
        assert "github.com:443" not in exc.message
        assert "unable to connect" not in exc.message
