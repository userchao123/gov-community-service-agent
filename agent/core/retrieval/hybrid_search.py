"""
BM25 + Vector RRF hybrid retrieval with metadata pre-filtering.

Flow:
  1. Build filters (auto/manual) → filter Doc IDs
  2. BM25 search on filtered subset → Top-10
  3. Vector search with Milvus expr filter → Top-10
  4. RRF fusion → Top-10 → parent dedup → Top-3

Compatible: no filter params = identical behavior to unfiltered search.
"""

import os
import re
import math
import json
import logging
from collections import defaultdict
from typing import Optional

logger = logging.getLogger(__name__)

# RRF constant
RRF_K = 60


# ═════════════════════════════════════════════════════════════════════
# Simple BM25 implementation for Chinese text
# ═════════════════════════════════════════════════════════════════════

class SimpleBM25:
    """Minimal BM25 implementation for Chinese text. No external deps."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.documents: dict[str, str] = {}      # doc_id → text
        self.doc_metadata: dict[str, dict] = {}   # doc_id → metadata
        self._avgdl: float = 0.0
        self._df: dict[str, int] = defaultdict(int)  # term → doc freq
        self._tf_cache: dict[str, dict[str, int]] = {}  # doc_id → {term: count}

    def index(self, doc_id: str, text: str, metadata: Optional[dict] = None):
        """Add a document to the index."""
        self.documents[doc_id] = text
        if metadata:
            self.doc_metadata[doc_id] = metadata
        tokens = self._tokenize(text)
        self._tf_cache[doc_id] = defaultdict(int)
        seen = set()
        for tok in tokens:
            self._tf_cache[doc_id][tok] += 1
            if tok not in seen:
                self._df[tok] += 1
                seen.add(tok)
        n = len(self.documents)
        self._avgdl = sum(len(self._tokenize(d)) for d in self.documents.values()) / max(1, n)

    def _tokenize(self, text: str) -> list[str]:
        """Simple bigram tokenizer for Chinese text."""
        tokens = []
        cleaned = re.sub(r'[^一-鿿\w]', ' ', text)
        # Bigrams for Chinese
        chinese = re.findall(r'[一-鿿]{2,}', cleaned)
        for word in chinese:
            for i in range(len(word) - 1):
                tokens.append(word[i:i + 2])
            tokens.append(word)  # Also include full word
        # Unigrams for alphanumeric
        alpha = re.findall(r'\w{2,}', cleaned)
        tokens.extend(t.lower() for t in alpha)
        return tokens

    def search(self, query: str, doc_ids: Optional[set] = None, top_k: int = 10) -> list[tuple[str, float]]:
        """
        Search BM25 index.

        Args:
            query: search query
            doc_ids: if provided, only search within these doc_ids (pre-filtering)
            top_k: max results

        Returns: list of (doc_id, score) tuples
        """
        n = len(self.documents)
        if n == 0:
            return []

        tokens = self._tokenize(query)
        search_docs = doc_ids if doc_ids is not None else set(self.documents.keys())

        scores = {}
        for did in search_docs:
            if did not in self._tf_cache:
                continue
            score = 0.0
            doc_len = sum(self._tf_cache[did].values())
            for tok in tokens:
                tf = self._tf_cache[did].get(tok, 0)
                df = self._df.get(tok, 0)
                if tf == 0:
                    continue
                idf = math.log((n - df + 0.5) / (df + 0.5) + 1.0)
                numerator = tf * (self.k1 + 1)
                denominator = tf + self.k1 * (1 - self.b + self.b * doc_len / max(1, self._avgdl))
                score += idf * numerator / max(1, denominator)
            if score > 0:
                scores[did] = score

        ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
        return ranked

    def bulk_index(self, documents: list[tuple[str, str, dict]]):
        """
        Bulk index documents.
        Args: list of (doc_id, text, metadata)
        """
        for doc_id, text, meta in documents:
            self.index(doc_id, text, meta)


# ═════════════════════════════════════════════════════════════════════
# RRF Fusion
# ═════════════════════════════════════════════════════════════════════

def rrf_fuse(
    bm25_results: list[tuple[str, float]],
    vector_results: list[tuple[str, float]],
    k: int = RRF_K,
    top_n: int = 10,
) -> list[str]:
    """
    Reciprocal Rank Fusion: combine BM25 + vector result lists.

    Returns: list of doc_ids sorted by RRF score (descending)
    """
    scores: dict[str, float] = defaultdict(float)

    for rank, (did, _) in enumerate(bm25_results):
        scores[did] += 1.0 / (k + rank + 1)

    for rank, (did, _) in enumerate(vector_results):
        scores[did] += 1.0 / (k + rank + 1)

    ranked = sorted(scores.items(), key=lambda x: -x[1])
    return [did for did, _ in ranked[:top_n]]


def dedup_to_parents(child_ids: list[str], doc_metadata: dict[str, dict]) -> list[str]:
    """
    Deduplicate child chunk IDs to parent chunks.
    Returns list of unique parent_chunk_ids in original order.
    """
    seen = set()
    result = []
    for cid in child_ids:
        meta = doc_metadata.get(cid, {})
        pid = meta.get("parent_chunk_id", cid)
        if pid not in seen:
            seen.add(pid)
            result.append(pid)
    return result[:3]  # Top-3 parents


# ═════════════════════════════════════════════════════════════════════
# Main hybrid search API
# ═════════════════════════════════════════════════════════════════════

class HybridSearchEngine:
    """
    BM25 + Vector hybrid search with metadata pre-filtering.

    Usage:
        engine = HybridSearchEngine(milvus_store)
        engine.index_documents([(id, text, metadata), ...])
        results = engine.search("公积金怎么提取")
        results = engine.search("公积金怎么提取", filter_category="社保")
    """

    def __init__(self, milvus_store):
        self.store = milvus_store          # LangChain Milvus instance
        self.bm25 = SimpleBM25()
        self.doc_registry: dict[str, dict] = {}  # child_id → metadata
        self._indexed = False

    def index_documents(self, documents: list[tuple[str, str, dict]]):
        """
        Build BM25 index from documents.
        Each item: (child_id, text, metadata_dict)
        """
        self.bm25.bulk_index(documents)
        for doc_id, _, meta in documents:
            self.doc_registry[doc_id] = meta
        self._indexed = True
        logger.info(f"[HYBRID] Indexed {len(documents)} documents for BM25+Vector hybrid search")

    def search(
        self,
        query: str,
        filter_section: Optional[str] = None,
        filter_category: Optional[str] = None,
        filter_matter: Optional[str] = None,
        auto_filter: bool = True,
        top_k: int = 3,
    ) -> list[dict]:
        """
        Hybrid search with optional metadata pre-filtering.

        Args:
            query: search query
            filter_section: manual section filter (condition/materials/process/location/time_limit/faq)
            filter_category: manual category filter
            filter_matter: manual matter name filter
            auto_filter: enable auto keyword-based section detection
            top_k: final number of parent chunks to return

        Returns: list of dicts with keys: parent_id, text, metadata, bm25_rank, vector_rank
        """
        # 1. Build filters
        from .meta_filter import MetadataFilter, is_meta_filter_enabled

        if not is_meta_filter_enabled():
            auto_filter = False
            filter_section = None
            filter_category = None
            filter_matter = None

        filters = MetadataFilter.build_filters(
            query=query,
            filter_section=filter_section,
            filter_category=filter_category,
            filter_matter=filter_matter,
            auto_filter=auto_filter,
        )

        # 2. Pre-filter: get eligible doc IDs
        if filters:
            eligible_ids = MetadataFilter.filter_doc_ids(self.doc_registry, filters)
        else:
            eligible_ids = None  # No filter = search all

        # 3. BM25 search on filtered subset
        bm25_results = self.bm25.search(query, doc_ids=eligible_ids, top_k=10)

        # 4. Vector search with Milvus expr filter
        milvus_expr = MetadataFilter.build_milvus_expr(filters)
        vector_results = []
        try:
            if milvus_expr:
                raw = self.store.similarity_search_with_score(query, k=10, expr=milvus_expr)
            else:
                raw = self.store.similarity_search_with_score(query, k=10)
            # Convert to (child_id, score) format
            # We need child_id from metadata — use doc_name + chunk_index
            for doc, score in raw:
                meta = doc.metadata
                # Reconstruct child_id from metadata
                cid = f"child_{meta.get('doc_name', '')}_{meta.get('parent_chunk_id', '')}_{meta.get('chunk_index', 0)}"
                # Simpler: use first 100 chars of text as key
                cid = doc.page_content[:100]
                # Actually, let's match by text content with BM25
                for bm25_id in (eligible_ids or self.doc_registry.keys()):
                    if bm25_id in self.doc_registry and self.doc_registry[bm25_id].get("text_preview") == doc.page_content[:50]:
                        vector_results.append((bm25_id, 1.0 - score))  # Convert distance to similarity
                        break
                else:
                    # Fallback: use content hash as ID
                    import hashlib
                    cid = hashlib.md5(doc.page_content.encode()).hexdigest()[:16]
                    vector_results.append((cid, 1.0 - score))
        except Exception as e:
            logger.warning(f"[HYBRID] Vector search failed: {e}")

        # 5. RRF fusion
        fused_ids = rrf_fuse(bm25_results, vector_results, top_n=10)

        # 6. Parent dedup → Top-3
        parent_ids = dedup_to_parents(fused_ids, self.doc_registry)

        # 7. Build result objects
        results = []
        for pid in parent_ids:
            # Find the child doc text for this parent
            child_texts = []
            child_meta = {}
            for cid in fused_ids:
                meta = self.doc_registry.get(cid, {})
                if meta.get("parent_chunk_id") == pid:
                    child_texts.append(meta.get("text", ""))
                    child_meta = meta
            combined_text = "\n".join(child_texts[:3])  # Combine up to 3 children
            results.append({
                "parent_id": pid,
                "text": combined_text[:800],
                "metadata": child_meta,
                "filters_applied": filters,
            })

        # Log filter usage
        if filters:
            filter_desc = ", ".join(f"{k}={v}" for k, v in filters.items())
            logger.info(f"[HYBRID] Search with filters [{filter_desc}] → {len(results)} results (from {len(eligible_ids or self.doc_registry)} eligible docs)")
        else:
            logger.info(f"[HYBRID] Search (no filter) → {len(results)} results")

        return results[:top_k]


# ── Singleton ────────────────────────────────────────────────────────

_hybrid_engine: Optional[HybridSearchEngine] = None


def get_hybrid_engine() -> Optional[HybridSearchEngine]:
    return _hybrid_engine


def init_hybrid_engine(milvus_store, documents: list[tuple[str, str, dict]]):
    global _hybrid_engine
    _hybrid_engine = HybridSearchEngine(milvus_store)
    _hybrid_engine.index_documents(documents)
    return _hybrid_engine
