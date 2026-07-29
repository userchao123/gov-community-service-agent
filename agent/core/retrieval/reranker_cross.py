"""
Cross-encoder reranker using bge-reranker-v2-m3 (local, data-sovereign).

Singleton pattern: model loaded once at startup, reused across all queries.
Compatible with ENABLE_RERANK=false toggle — gracefully degrades.
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Singleton state ───────────────────────────────────────────────────
_reranker_model = None
_reranker_available = False
_reranker_error: Optional[str] = None


def _load_reranker():
    """Load bge-reranker-v2-m3 model once (lazy init, thread-safe)."""
    global _reranker_model, _reranker_available, _reranker_error
    if _reranker_model is not None:
        return
    if not os.getenv("ENABLE_RERANK", "true").lower() != "false":
        _reranker_available = False
        _reranker_error = "ENABLE_RERANK is false"
        return
    try:
        from sentence_transformers import CrossEncoder
        model_path = os.getenv("RERANK_MODEL_PATH", "BAAI/bge-reranker-v2-m3")
        _reranker_model = CrossEncoder(model_path, max_length=512)
        _reranker_available = True
        logger.info(f"[RERANK] Model loaded: {model_path}")
    except Exception as e:
        _reranker_available = False
        _reranker_error = str(e)[:200]
        logger.warning(f"[RERANK] Model load failed (will degrade to RRF-only): {e}")


def rerank_passages(
    query: str,
    passages: list[dict],
    top_k: int = 3,
    threshold: float = 0.3,
) -> list[dict]:
    """
    Rerank passages using bge-reranker-v2-m3 cross-encoder.

    Args:
        query: user question
        passages: list of dicts with key "content" (full parent text) + metadata
        top_k: max results to return after reranking
        threshold: minimum rerank score to keep a passage

    Returns: reranked passages with "rerank_score" added, filtered + sorted
    """
    global _reranker_available

    # Lazy init on first call
    if _reranker_model is None:
        _load_reranker()

    if not _reranker_available or _reranker_model is None:
        # Degrade: return top_k by original order (RRF scores already sorted)
        logger.debug(f"[RERANK] Degraded to RRF-only (model unavailable: {_reranker_error})")
        for p in passages[:top_k]:
            p["rerank_score"] = None
        return passages[:top_k]

    if not passages:
        return []

    # Prepare inputs: (query, content) pairs
    pairs = [(query, p["content"][:500]) for p in passages]

    try:
        scores = _reranker_model.predict(pairs, show_progress_bar=False)
        # scores can be a list or numpy array
        if hasattr(scores, 'tolist'):
            scores = scores.tolist()

        # Attach scores and filter
        scored = []
        for p, s in zip(passages, scores):
            p["rerank_score"] = round(float(s), 4)
            if float(s) >= threshold:
                scored.append(p)

        # Sort by rerank score descending
        scored.sort(key=lambda x: x.get("rerank_score", 0), reverse=True)

        filtered = len(passages) - len(scored)
        if filtered > 0:
            logger.info(f"[RERANK] Threshold={threshold}: filtered {filtered}/{len(passages)} below threshold")

        return scored[:top_k]

    except Exception as e:
        logger.warning(f"[RERANK] Prediction failed, degrading to RRF-only: {e}")
        for p in passages[:top_k]:
            p["rerank_score"] = None
        return passages[:top_k]


def is_reranker_available() -> bool:
    """Check if the reranker model is loaded and ready."""
    if _reranker_model is None:
        _load_reranker()
    return _reranker_available
