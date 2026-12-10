"""Retrieval: save-flow question finds the writer first; weak evidence honest."""

from pathlib import Path

from app.analyzers.tree_sitter_parser import parse_source
from app.services.answer_retrieval import retrieve, tokenize

SAVER = """\
export async function updateDocument(req, res) {
  const doc = await Document.findByIdAndUpdate(req.params.id, req.body);
  await doc.save();
  res.json(doc);
}
export function getDocument(req, res) { return res.json({}); }
"""


def _parsed():
    return [
        parse_source(
            relative_path="server/controller/document-controller.js",
            language="JavaScript", grammar="javascript",
            source=SAVER.encode(),
        )
    ]


def _sources():
    return {"server/controller/document-controller.js": SAVER}


def test_tokenize_stems_and_splits_camelcase():
    assert tokenize("Where are documents saving?") == {"document", "sav"}
    assert "document" in tokenize("updateDocument")


def test_save_question_ranks_writer_first():
    result = retrieve(
        question="Where do I change how documents are saved?",
        parsed_files=_parsed(),
        sources=_sources(),
    )
    assert result.primary, "expected primary evidence"
    assert result.primary[0].symbol_name == "updateDocument"
    assert result.primary[0].file_path.endswith("document-controller.js")
    assert result.evidence_strength == "strong"
    # Persistence is verified (.save()/findByIdAndUpdate in evidence);
    # caller is unverified because nothing else references the symbol.
    joined = " ".join(result.unverified_parts)
    assert "persistence" not in joined
    assert "calls `updateDocument`" in joined or "what calls" in joined


def test_unmatched_question_is_weak():
    result = retrieve(
        question="quantum flux capacitor alignment",
        parsed_files=_parsed(),
        sources=_sources(),
    )
    assert result.evidence_strength == "weak"
    assert result.primary == []


def test_fixture_repo_pipeline_retrieval():
    from app.core.config import Settings
    from app.models.analysis import RepositoryMetadata
    from app.services.analysis_pipeline import analyze_path_with_sources

    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "sample_repo"
    metadata = RepositoryMetadata(owner="o", name="r", url="https://github.com/o/r")
    _response, parsed, sources = analyze_path_with_sources(fixture, metadata, Settings())
    result = retrieve(
        question="Where is greet defined?",
        parsed_files=parsed,
        sources=sources,
    )
    assert result.primary[0].symbol_name == "greet"
    assert result.primary[0].start_line == 3
