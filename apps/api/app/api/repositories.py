"""``POST /api/v1/repos/analyze`` — structural analysis of a public repo.

Thin HTTP layer: validate the URL, hand off to the pipeline service, return
its structured result. All failures travel as :class:`AnalysisError` and are
rendered by the handler registered in ``app.main``.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.models.analysis import (
    AnalysisResponse,
    AnalyzeRepositoryRequest,
    AskRequest,
    AskResponse,
)
from app.services.analysis_pipeline import analyze_repository
from app.services.ask_service import ask_repository
from app.services.github_url import parse_github_repository_url

logger = logging.getLogger(__name__)

router = APIRouter(tags=["repositories"])


@router.post(
    "/api/v1/repos/analyze",
    response_model=AnalysisResponse,
    summary="Analyse a public GitHub repository",
)
def analyze(
    request: AnalyzeRepositoryRequest,
    settings: Settings = Depends(get_settings),
) -> AnalysisResponse:
    """Clone the repository shallowly and return its JS/TS structure."""
    ref = parse_github_repository_url(request.url)
    logger.info("Analysis requested for %s/%s", ref.owner, ref.repo)
    return analyze_repository(ref, settings)


@router.post(
    "/api/v1/repos/ask",
    response_model=AskResponse,
    summary="Ask where to make a change in a public repository",
)
def ask(
    request: AskRequest,
    settings: Settings = Depends(get_settings),
) -> AskResponse:
    """Retrieve cited evidence for a natural-language question.

    Works with no AI key configured (evidence-only answer). With a
    server-side key, an LLM may phrase the answer from the same evidence;
    provider failures fall back to the evidence-only answer.
    """
    ref = parse_github_repository_url(request.url)
    logger.info("Question asked for %s/%s", ref.owner, ref.repo)
    return ask_repository(ref, request.question, settings)
