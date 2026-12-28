from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from hr_breaker.models import JobPosting, ProfileDocument
from hr_breaker.services.profile_retrieval import rank_profile_documents
from hr_breaker.services.retrieval import vector


@pytest.mark.asyncio
async def test_rank_profile_documents_orders_by_relevance_without_embeddings():
    job = JobPosting(
        title="Machine Learning Engineer",
        company="Acme",
        requirements=["Python", "LLM", "Vector search"],
        keywords=["python", "llm", "vector search"],
        description="Build retrieval systems and production ML services.",
    )
    relevant = ProfileDocument(
        profile_id="candidate",
        kind="resume",
        title="ML Resume",
        source_name="ml_resume.md",
        content_text="Built Python LLM retrieval services with vector search and ranking pipelines.",
        timestamp=datetime(2026, 1, 2),
    )
    unrelated = ProfileDocument(
        profile_id="candidate",
        kind="note",
        title="Music Club",
        source_name="music.txt",
        content_text="Organized campus music events and weekly rehearsals for the club.",
        timestamp=datetime(2026, 1, 1),
    )

    with patch(
        "hr_breaker.services.profile_retrieval._vector_scores",
        return_value=[None, None],
    ):
        ranked = await rank_profile_documents([unrelated, relevant], job)

    assert [match.document.title for match in ranked] == ["ML Resume", "Music Club"]
    assert ranked[0].score > ranked[1].score
    assert "vector search" in ranked[0].snippet.lower()


@pytest.mark.asyncio
async def test_rank_profile_documents_returns_all_selected_docs():
    """rank_profile_documents scores every selected doc — callers decide how many to show."""
    job = JobPosting(
        title="Backend Engineer",
        company="Acme",
        requirements=["Python"],
        keywords=["python"],
        description="Build APIs.",
    )
    documents = [
        ProfileDocument(
            profile_id="candidate",
            kind="resume",
            title=f"Resume {index}",
            source_name=f"resume_{index}.md",
            content_text=f"Python API work #{index}",
        )
        for index in range(3)
    ]

    with patch(
        "hr_breaker.services.profile_retrieval._vector_scores",
        return_value=[None, None, None],
    ):
        ranked = await rank_profile_documents(documents, job)

    assert len(ranked) == 3


@pytest.mark.asyncio
async def test_embeddings_are_reused_only_for_the_same_model(monkeypatch):
    doc = ProfileDocument(
        profile_id="p", title="Title", source_name="doc", content_text="Text"
    )
    settings = SimpleNamespace(embedding_model="one", embedding_output_dimensionality=2)
    monkeypatch.setattr(vector, "_embedding_cache", {})
    monkeypatch.setattr(vector, "get_settings", lambda: settings)
    monkeypatch.setattr(vector, "get_embedding_api_base", lambda: None)
    monkeypatch.setattr(vector, "_has_embedding_api_key", lambda: True)
    backend = AsyncMock(
        side_effect=[
            SimpleNamespace(data=[{"embedding": [1, 0]}, {"embedding": [1, 0]}]),
            SimpleNamespace(data=[{"embedding": [1, 0]}]),
            SimpleNamespace(data=[{"embedding": [1, 0]}, {"embedding": [0, 1]}]),
        ]
    )
    monkeypatch.setattr(vector, "run_with_retry", backend)
    assert await vector.vector_scores("Job", [doc]) == [1.0]
    assert await vector.vector_scores("Job", [doc]) == [1.0]
    settings.embedding_model = "two"
    assert await vector.vector_scores("Job", [doc]) == [0.5]
    assert [call.kwargs["input"] for call in backend.await_args_list] == [
        ["Job", "Text"],
        ["Job"],
        ["Job", "Text"],
    ]
