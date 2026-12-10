"""Optional LLM phrasing over retrieved evidence (failure-proof).

Only called when ``LLM_API_KEY`` is configured server-side. The model is
instructed to answer strictly from the supplied evidence and to keep file
references; any provider/network/shape failure returns ``None`` and the
caller falls back to the extractive answer with an "unavailable" notice.
The key is never logged or returned.
"""

from __future__ import annotations

import logging

import httpx

from app.core.config import Settings
from app.services.answer_retrieval import Evidence

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "You answer questions about a codebase using ONLY the evidence provided. "
    "Never invent files, functions, or behaviour not in the evidence. "
    "Keep the answer to at most 5 short sentences. Refer to code as "
    "`name` (path:line). If the evidence is weak, say so."
)


def try_llm_answer(
    settings: Settings,
    *,
    question: str,
    evidence: list[Evidence],
    fallback_answer: str,
) -> str | None:
    """Return an LLM-phrased answer, or None (caller falls back)."""
    if not settings.llm_api_key:
        return None
    evidence_text = "\n".join(
        f"- {e.label} at {e.file_path}:{e.start_line}\n  {e.snippet}"
        for e in evidence
    )
    payload = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n\nEvidence:\n{evidence_text}\n\n"
                    f"Draft extractive answer (you may rephrase, not extend):\n{fallback_answer}"
                ),
            },
        ],
        "temperature": 0.2,
        "max_tokens": 400,
    }
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            timeout=settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except Exception:  # provider/network/shape errors must never break answers
        logger.warning("LLM phrasing unavailable; using evidence-only answer")
        return None
    text = str(content).strip()
    return text[:4000] or None
