"""Validation of public GitHub repository URLs.

Only canonical HTTPS URLs of the form ``https://github.com/<owner>/<repo>``
(optional ``.git`` suffix and trailing slash) are accepted. Everything else —
other hosts, SSH forms, embedded credentials, ports, query strings, extra
path segments, malformed owner/repo names — is rejected before any network
or subprocess work happens. The parsed owner/repo (not the raw input) is what
downstream code uses to build the clone command.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.services.errors import invalid_url

_ALLOWED_HOSTS = {"github.com", "www.github.com"}

# GitHub login rules (simplified but strict): 1-39 chars, alphanumerics and
# hyphens, no leading/trailing hyphen, no consecutive hyphens. Repository
# names: up to 100 chars of alphanumerics, hyphens, underscores and dots,
# never "." or "..".
_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_MAX_URL_LENGTH = 500


@dataclass(frozen=True)
class GitHubRepositoryRef:
    """A validated public GitHub repository reference."""

    owner: str
    repo: str

    @property
    def clone_url(self) -> str:
        """Canonical clone URL built from validated parts only."""
        return f"https://github.com/{self.owner}/{self.repo}.git"

    @property
    def web_url(self) -> str:
        """Canonical human-facing repository URL."""
        return f"https://github.com/{self.owner}/{self.repo}"


def parse_github_repository_url(raw_url: str) -> GitHubRepositoryRef:
    """Validate ``raw_url`` and return the parsed repository reference.

    Raises:
        AnalysisError: with code ``invalid_repository_url`` (HTTP 400) for
            any unsupported or malformed input.
    """
    url = raw_url.strip()
    if not url:
        raise invalid_url("Paste a public GitHub repository URL to continue.")
    if len(url) > _MAX_URL_LENGTH:
        raise invalid_url("The repository URL is too long.")
    if any(ord(ch) < 0x20 for ch in url):
        raise invalid_url("The repository URL contains invalid characters.")

    try:
        parsed = urlparse(url)
    except ValueError:
        raise invalid_url("The repository URL is malformed.") from None

    if parsed.scheme.lower() != "https":
        raise invalid_url(
            "Only https://github.com/<owner>/<repository> URLs are supported."
        )
    # urlparse puts credentials in .username/.password and ports in .port;
    # both have no legitimate use here and are classic smuggling vectors.
    if parsed.username or parsed.password:
        raise invalid_url("URLs with embedded credentials are not accepted.")
    if parsed.hostname is None or parsed.hostname.lower() not in _ALLOWED_HOSTS:
        raise invalid_url("Only github.com repository URLs are supported.")
    try:
        port = parsed.port
    except ValueError:
        raise invalid_url("The repository URL is malformed.") from None
    if port is not None:
        raise invalid_url("URLs with an explicit port are not accepted.")
    if parsed.query or parsed.fragment:
        raise invalid_url("URLs with a query string or fragment are not accepted.")

    segments = [seg for seg in parsed.path.split("/") if seg != ""]
    if len(segments) != 2:
        raise invalid_url(
            "Expected a repository URL like https://github.com/<owner>/<repository>."
        )
    owner, repo = segments
    if repo.endswith(".git"):
        repo = repo[: -len(".git")]
    if not _OWNER_RE.match(owner):
        raise invalid_url("The owner name in the URL is not a valid GitHub login.")
    if repo in {".", "..", ".git"} or not _REPO_RE.match(repo):
        raise invalid_url("The repository name in the URL is invalid.")

    return GitHubRepositoryRef(owner=owner, repo=repo)
