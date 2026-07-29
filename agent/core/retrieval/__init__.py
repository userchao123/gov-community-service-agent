"""
Enhanced retrieval module — non-invasive wrappers over existing tools.

Provides:
- Metadata-aware document ingestion with smart chunking
- Score threshold filtering
- Lightweight LLM reranking
- Hybrid vector+graph result fusion
- Incremental ingestion support

All enhancements are wrappers — existing Agent tool calls are unmodified.
"""
from .ingestion import EnhancedIngestor
from .reranker import Reranker
from .hybrid_fusion import fuse_results, categorize_query, reciprocal_rank_fusion

__all__ = ["EnhancedIngestor", "Reranker", "fuse_results", "categorize_query", "reciprocal_rank_fusion"]
