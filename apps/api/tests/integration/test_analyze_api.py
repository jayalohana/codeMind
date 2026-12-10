"""API integration tests for POST /api/v1/repos/analyze (network-free).

The clone step is monkeypatched to copy the local fixture repository, so
the full HTTP -> validation -> pipeline path is exercised without network.
Error mapping is tested by raising the pipeline's typed errors.
"""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.api.repositories as repositories_api
from app.main import create_app
from app.services.errors import AnalysisError, clone_timed_out, repository_not_found

FIXTURE_REPO = Path(__file__).resolve().parents[1] / "fixtures" / "sample_repo"

client = TestClient(create_app())


def _fake_clone_factory(monkeypatch):
    def fake_clone(ref, destination, timeout_seconds):
        shutil.copytree(FIXTURE_REPO, destination)

    monkeypatch.setattr(repositories_api, "analyze_repository", _run_pipeline_with_fake_clone)
    return fake_clone


def _run_pipeline_with_fake_clone(ref, settings):
    from app.services.analysis_pipeline import analyze_path, analyze_repository

    # Patch at the ingestion seam the real pipeline uses.
    import app.services.analysis_pipeline as pipeline

    original = pipeline.clone_repository

    def fake(ref_, destination, timeout_seconds):
        shutil.copytree(FIXTURE_REPO, destination)

    pipeline.clone_repository = fake
    try:
        return analyze_repository(ref, settings)
    finally:
        pipeline.clone_repository = original


def test_analyze_returns_structured_results(monkeypatch):
    _fake_clone_factory(monkeypatch)
    response = client.post(
        "/api/v1/repos/analyze",
        json={"url": "https://github.com/codemind-fixture/sample_repo"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["repository"]["owner"] == "codemind-fixture"
    assert body["repository"]["name"] == "sample_repo"
    assert body["repository"]["url"] == "https://github.com/codemind-fixture/sample_repo"
    assert "commit_sha" in body["repository"]  # None for non-git fixtures
    assert body["statistics"]["total_files"] == 4
    assert body["statistics"]["typescript_files"] == 2
    assert any(s["name"] == "main" for s in body["symbols"])
    assert any(i["source"] == "./greet" for i in body["imports"])
    assert any("broken.js" in w for w in body["warnings"])
    assert "do-not-leak" not in response.text


def test_analyze_rejects_invalid_url():
    response = client.post(
        "/api/v1/repos/analyze", json={"url": "https://gitlab.com/a/b"}
    )
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_repository_url"


def test_analyze_missing_url_field_is_422():
    response = client.post("/api/v1/repos/analyze", json={})
    assert response.status_code == 422


def test_analyze_maps_not_found(monkeypatch):
    def boom(ref, settings):
        raise repository_not_found()

    monkeypatch.setattr(repositories_api, "analyze_repository", boom)
    response = client.post(
        "/api/v1/repos/analyze", json={"url": "https://github.com/nope/nope"}
    )
    assert response.status_code == 404
    assert response.json()["code"] == "repository_not_found"


def test_analyze_maps_timeout(monkeypatch):
    def boom(ref, settings):
        raise clone_timed_out(5)

    monkeypatch.setattr(repositories_api, "analyze_repository", boom)
    response = client.post(
        "/api/v1/repos/analyze", json={"url": "https://github.com/big/repo"}
    )
    assert response.status_code == 504
    assert response.json()["code"] == "clone_timed_out"


def test_ask_returns_evidence_without_ai_key(monkeypatch):
    import app.services.analysis_pipeline as pipeline

    def fake_clone(ref, destination, timeout_seconds):
        shutil.copytree(FIXTURE_REPO, destination)
        return None

    monkeypatch.setattr(pipeline, "clone_repository", fake_clone)
    response = client.post(
        "/api/v1/repos/ask",
        json={
            "url": "https://github.com/codemind-fixture/sample_repo",
            "question": "Where is greet defined?",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["provider_status"] == "not_configured"
    assert body["evidence_strength"] == "strong"
    assert body["citations"], "expected at least one citation"
    first = body["citations"][0]
    assert first["file_path"] == "src/greet.js"
    assert first["start_line"] == 3
    assert "greet" in body["answer"]


def test_ask_rejects_invalid_url():
    response = client.post(
        "/api/v1/repos/ask",
        json={"url": "https://gitlab.com/a/b", "question": "Where is x?"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_repository_url"


def test_health_still_works():
    assert client.get("/health").status_code == 200


@pytest.mark.parametrize(
    "exc,status",
    [
        (AnalysisError("clone_failed", "x", 502), 502),
    ],
)
def test_analyze_maps_clone_failure(monkeypatch, exc, status):
    def boom(ref, settings):
        raise exc

    monkeypatch.setattr(repositories_api, "analyze_repository", boom)
    response = client.post(
        "/api/v1/repos/analyze", json={"url": "https://github.com/a/b"}
    )
    assert response.status_code == status
