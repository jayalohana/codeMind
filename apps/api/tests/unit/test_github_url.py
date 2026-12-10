"""URL validation: accepted forms and hostile/malformed rejections."""

import pytest

from app.services.errors import AnalysisError
from app.services.github_url import parse_github_repository_url


@pytest.mark.parametrize(
    "url,owner,repo",
    [
        ("https://github.com/octocat/Hello-World", "octocat", "Hello-World"),
        ("https://github.com/octocat/Hello-World.git", "octocat", "Hello-World"),
        ("https://github.com/octocat/Hello-World/", "octocat", "Hello-World"),
        ("https://www.github.com/facebook/react", "facebook", "react"),
        ("  https://github.com/a-b/c_d.e  ", "a-b", "c_d.e"),
    ],
)
def test_accepts_standard_public_urls(url, owner, repo):
    ref = parse_github_repository_url(url)
    assert (ref.owner, ref.repo) == (owner, repo)
    assert ref.clone_url == f"https://github.com/{owner}/{repo}.git"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "not-a-url",
        "github.com/octocat/Hello-World",
        "http://github.com/octocat/Hello-World",
        "ssh://git@github.com/octocat/Hello-World.git",
        "git@github.com:octocat/Hello-World.git",
        "https://gitlab.com/octocat/Hello-World",
        "https://github.com.evil.com/octocat/Hello-World",
        "https://github.com/octocat",
        "https://github.com/octocat/Hello-World/issues",
        "https://github.com/octocat/Hello-World?tab=readme",
        "https://github.com/octocat/Hello-World#readme",
        "https://github.com:8443/octocat/Hello-World",
        "https://user:pass@github.com/octocat/Hello-World",
        "https://user@github.com/octocat/Hello-World",
        "https://github.com/-bad-owner/repo",
        "https://github.com/bad--owner/repo",
        "https://github.com/octocat/..",
        "https://github.com/octocat/.",
        "https://github.com/octocat/repo name",
        "https://github.com/octo cat/repo",
        "https://github.com/%2e%2e/repo",
        "javascript:alert(1)",
        "https://github.com/octocat/Hello-World\nhttps://evil.com/x",
    ],
)
def test_rejects_invalid_or_malicious_urls(url):
    with pytest.raises(AnalysisError) as excinfo:
        parse_github_repository_url(url)
    assert excinfo.value.code == "invalid_repository_url"
    assert excinfo.value.status_code == 400
