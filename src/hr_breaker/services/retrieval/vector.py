"""Vector (embedding) document scoring with in-memory cache."""

import logging
import threading

from litellm import aembedding as litellm_aembedding

from hr_breaker.config import (
    get_embedding_api_base,
    get_settings,
    has_api_key_for_model,
)
from hr_breaker.models.profile import ProfileDocument
from hr_breaker.utils.errors import redacted_exception
from hr_breaker.utils.retry import run_with_retry

logger = logging.getLogger(__name__)

# Module-level cache shared across asyncio event loops and background threads.
# The lock serialises reads/writes to prevent cache corruption under concurrent
# extraction (ExtractionWorker uses ThreadPoolExecutor).
_embedding_cache: dict[tuple, list[float]] = {}
_cache_lock = threading.Lock()


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _has_embedding_api_key() -> bool:
    """Check if the configured embedding model has usable credentials."""
    return has_api_key_for_model(get_settings().embedding_model)


async def vector_scores(
    job_text: str, documents: list[ProfileDocument]
) -> list[float | None]:
    """Return embedding cosine similarity of each document against job_text.

    Returns [None, ...] if no embedding API key is configured or on error.
    Results for unchanged documents are served from the module-level cache.
    """
    if not documents:
        return []
    if not _has_embedding_api_key():
        return [None for _ in documents]

    settings = get_settings()
    api_base = get_embedding_api_base()
    model = settings.embedding_model
    dimensions = settings.embedding_output_dimensionality
    keys = [(model, dimensions, api_base, doc.id, doc.checksum) for doc in documents]
    with _cache_lock:
        cached = [_embedding_cache.get(key) for key in keys]
    missing = [i for i, value in enumerate(cached) if value is None]
    texts = [_normalize_text(documents[i].content_text)[:4000] for i in missing]
    try:
        # Even when every document is cached, the job still needs one embedding.
        result = await run_with_retry(
            litellm_aembedding,
            model=model,
            dimensions=dimensions,
            input=[job_text, *texts],
            **({"api_base": api_base} if api_base else {}),
        )
        job, *fresh = [item["embedding"] for item in result.data]
        if len(fresh) != len(missing):
            raise ValueError("Incomplete embedding response")
    except Exception as exc:
        logger.exception(
            "Profile retrieval embedding failed", exc_info=redacted_exception(exc)
        )
        return [None for _ in documents]

    with _cache_lock:
        for i, value in zip(missing, fresh, strict=True):
            if len(value) == len(job):
                cached[i] = _embedding_cache[keys[i]] = value
    return [_similarity(job, value) for value in cached]


def _similarity(job: list[float], value: list[float] | None) -> float | None:
    if not value or len(job) != len(value):
        return None
    job_norm = sum(v * v for v in job) ** 0.5
    doc_norm = sum(v * v for v in value) ** 0.5
    if not job_norm or not doc_norm:
        return None
    dot = sum(left * right for left, right in zip(job, value, strict=True))
    return (dot / (job_norm * doc_norm) + 1) / 2
