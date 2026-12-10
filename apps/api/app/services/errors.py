"""Typed errors for the ingestion/analysis pipeline.

The HTTP layer maps :class:`AnalysisError` to a JSON body of the form
``{"code": ..., "message": ...}`` with the carried HTTP status. Messages are
written for end users and must never contain credentials or local paths.
"""

from __future__ import annotations


class AnalysisError(Exception):
    """An expected, user-facing failure in the analysis pipeline."""

    def __init__(self, code: str, message: str, status_code: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def invalid_url(message: str) -> AnalysisError:
    """400: the submitted URL is not a supported public GitHub repository URL."""
    return AnalysisError("invalid_repository_url", message, 400)


def repository_not_found() -> AnalysisError:
    """404: GitHub reports the repository does not exist or is not public."""
    return AnalysisError(
        "repository_not_found",
        "Repository not found. Check the URL and make sure the repository is public.",
        404,
    )


def clone_failed() -> AnalysisError:
    """502: the repository could not be cloned (network or upstream failure)."""
    return AnalysisError(
        "clone_failed",
        "Could not download the repository. GitHub may be unreachable or the "
        "repository may be unavailable; try again later.",
        502,
    )


def clone_timed_out(timeout_seconds: int) -> AnalysisError:
    """504: the shallow clone exceeded its time budget."""
    return AnalysisError(
        "clone_timed_out",
        f"Cloning timed out after {timeout_seconds} seconds. "
        "The repository may be too large; try a smaller repository.",
        504,
    )
