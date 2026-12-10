"""Ask orchestration: clone+analyse, retrieve evidence, phrase answer.

Evidence-only is the normal path. When an LLM key is configured the model
phrases from the same evidence; on any provider failure the extractive
answer is returned with ``provider_status="unavailable"``.
"""

from __future__ import annotations

import logging
from urllib.parse import quote

from app.core.config import Settings
from app.models.analysis import AskResponse, CitationRef
from app.services.analysis_pipeline import analyze_repository_with_sources
from app.services.answer_retrieval import Evidence, compose_extractive_answer, retrieve
from app.services.github_url import GitHubRepositoryRef
from app.services.llm_answer import try_llm_answer

logger = logging.getLogger(__name__)


def ask_repository(
    ref: GitHubRepositoryRef, question: str, settings: Settings
) -> AskResponse:
    """Answer ``question`` about ``ref`` from freshly analysed evidence."""
    response, parsed_files, sources = analyze_repository_with_sources(ref, settings)
    result = retrieve(question=question, parsed_files=parsed_files, sources=sources)
    extractive = compose_extractive_answer(question, result)

    provider_status = "not_configured"
    answer = extractive
    if settings.llm_api_key:
        phrased = try_llm_answer(
            settings,
            question=question,
            evidence=result.primary + result.matches,
            fallback_answer=extractive,
        )
        if phrased:
            answer = phrased
            provider_status = "ok"
        else:
            provider_status = "unavailable"

    commit_sha = response.repository.commit_sha

    def to_citation(evidence: Evidence) -> CitationRef:
        url = None
        if commit_sha:
            quoted = "/".join(quote(part) for part in evidence.file_path.split("/"))
            url = (
                f"https://github.com/{ref.owner}/{ref.repo}/blob/{commit_sha}/{quoted}"
                f"#L{evidence.start_line}-L{evidence.end_line}"
            )
        return CitationRef(
            file_path=evidence.file_path,
            start_line=evidence.start_line,
            end_line=evidence.end_line,
            label=evidence.label,
            snippet=evidence.snippet,
            url=url,
        )

    logger.info(
        "Answered question for %s/%s (strength=%s, provider=%s)",
        ref.owner, ref.repo, result.evidence_strength, provider_status,
    )
    return AskResponse(
        question=question,
        answer=answer,
        citations=[to_citation(e) for e in result.primary],
        matches=[to_citation(e) for e in result.matches],
        unverified_parts=result.unverified_parts,
        evidence_strength=result.evidence_strength,
        provider_status=provider_status,
        repository=response.repository,
    )
