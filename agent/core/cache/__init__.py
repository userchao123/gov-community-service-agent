"""
Two-level semantic cache.

L1 (Redis exact match): MD5 hash of query → cached answer
L2 (Milvus semantic match): embedding similarity > 0.95 → cached answer

Toggle: ENABLE_SEMANTIC_CACHE=true
"""
from .two_level_cache import TwoLevelCache, get_cache

__all__ = ["TwoLevelCache", "get_cache"]
