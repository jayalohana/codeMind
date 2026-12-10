"""Safe shallow cloning of public GitHub repositories.

Security properties (untrusted input throughout):

- The clone command is built from validated owner/repo parts, never from the
  raw user string, and is executed as an argv list — no shell, no
  interpolation.
- ``--depth 1 --single-branch --no-tags --recurse-submodules=no`` keeps the
  download small; submodule recursion and hooks are disabled.
- ``GIT_TERMINAL_PROMPT=0`` guarantees git can never block waiting for
  credentials on stdin (private repos fail fast instead).
- A hard timeout bounds execution; stderr is mapped to a small set of
  user-facing errors and never returned to the client.
- Nothing in the cloned tree is ever executed: no installs, no scripts.
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
from pathlib import Path

from app.services.errors import (
    AnalysisError,
    clone_failed,
    clone_timed_out,
    repository_not_found,
)
from app.services.github_url import GitHubRepositoryRef

logger = logging.getLogger(__name__)


def clone_repository(
    ref: GitHubRepositoryRef, destination: Path, timeout_seconds: int
) -> str | None:
    """Shallow-clone ``ref`` into ``destination`` (which must not exist yet).

    Returns the cloned commit SHA (HEAD) when it can be determined — v1
    citations are pinned to it. Best-effort: ``None`` for non-git trees
    (e.g. test fixtures) instead of failing an otherwise good analysis.

    Raises:
        AnalysisError: ``repository_not_found`` (404), ``clone_timed_out``
            (504), or ``clone_failed`` (502).
    """
    hooks_dir = Path(tempfile.mkdtemp(prefix="codemind-hooks-"))
    try:
        command = [
            "git",
            "clone",
            "--quiet",
            "--depth", "1",
            "--single-branch",
            "--no-tags",
            "--recurse-submodules=no",
            "--config", "submodule.recurse=false",
            "--config", f"core.hooksPath={hooks_dir}",
            "--config", "protocol.https.allow=always",
            ref.clone_url,
            str(destination),
        ]
        logger.info("Cloning %s/%s (depth=1, timeout=%ss)", ref.owner, ref.repo, timeout_seconds)
        try:
            completed = subprocess.run(
                command,
                shell=False,
                timeout=timeout_seconds,
                capture_output=True,
                text=True,
                env={
                    **os.environ,
                    "GIT_TERMINAL_PROMPT": "0",
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "HOME": str(destination.parent),
                },
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise clone_timed_out(timeout_seconds) from None
        except OSError:
            logger.exception("Failed to execute git")
            raise clone_failed() from None

        if completed.returncode != 0:
            raise _map_clone_failure(completed.stderr or "")
        return _capture_head_sha(destination)
    finally:
        _remove_tree(hooks_dir)


def _capture_head_sha(destination: Path) -> str | None:
    """Best-effort `git rev-parse HEAD` inside the fresh clone."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(destination), "rev-parse", "HEAD"],
            shell=False,
            timeout=10,
            capture_output=True,
            text=True,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    sha = (getattr(completed, "stdout", "") or "").strip()
    if completed.returncode == 0 and len(sha) == 40 and all(c in "0123456789abcdef" for c in sha.lower()):
        return sha.lower()
    return None


def _map_clone_failure(stderr: str) -> AnalysisError:
    """Translate git stderr into a user-facing error (stderr never leaks out)."""
    lowered = stderr.lower()
    if any(
        marker in lowered
        for marker in ("not found", "does not exist", "401", "403", "authentication failed", "could not read from remote")
    ):
        return repository_not_found()
    return clone_failed()


def _remove_tree(path: Path) -> None:
    """Best-effort removal used for the empty hooks scratch directory."""
    import shutil

    shutil.rmtree(path, ignore_errors=True)
