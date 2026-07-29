"""
Lightweight LLM reranker for retrieval results.

Fixes:
- Filters low-relevance chunks with score threshold
- Reranks top-K results by actual question relevance (not just cosine similarity)
- Falls back to score-only ranking if LLM unavailable

Usage:
    reranker = Reranker()
    ranked = await reranker.rerank(query, docs_with_scores)
"""

import os
import re
import json
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Cosine distance < 0.3 ≈ similarity > 0.7: minimum relevance threshold
MIN_SIMILARITY_SCORE = 0.3

RERANK_PROMPT = """你的任务是从检索结果中挑选最相关的片段来回答用户问题。

用户问题：{question}

检索到的片段：
{passages}

请选出最相关的 3 个片段（输入它们的编号，用逗号分隔，如"1,3,5"）。
如果某个片段跟问题完全无关，不要选它。
如果所有片段都不相关，输出"无"。

输出："""


class Reranker:
    """Lightweight LLM-based reranker for retrieval results."""

    def __init__(
        self,
        min_score: float = MIN_SIMILARITY_SCORE,
        top_k: int = 3,
        max_input_chars: int = 3000,
    ):
        self.min_score = min_score
        self.top_k = top_k
        self.max_input_chars = max_input_chars

    @staticmethod
    def filter_by_score(
        docs_with_scores: list[tuple], min_score: Optional[float] = None
    ) -> list[tuple]:
        """
        Filter out chunks below relevance threshold.
        Cosine distance → lower is better. Only keep distance < min_score.
        """
        threshold = min_score or MIN_SIMILARITY_SCORE
        filtered = [(doc, score) for doc, score in docs_with_scores if score < threshold]
        if not filtered:
            # If everything is below threshold, keep the best one
            if docs_with_scores:
                best = min(docs_with_scores, key=lambda x: x[1])
                filtered = [best]
        return filtered

    @staticmethod
    def format_passages(docs_with_scores: list[tuple], max_chars: int = 3000) -> str:
        """Format passages for LLM reranking prompt."""
        parts = []
        total = 0
        for i, (doc, score) in enumerate(docs_with_scores[:10], 1):
            text = doc.page_content.strip()[:400]
            parts.append(f"[{i}] (score={score:.4f}) {text}")
            total += len(parts[-1])
            if total > max_chars:
                break
        return "\n\n".join(parts)

    async def rerank(
        self, query: str, docs_with_scores: list[tuple]
    ) -> list[tuple]:
        """
        Rerank retrieval results: filter + LLM selection.

        Args:
            query: user question
            docs_with_scores: list of (Document, score) tuples

        Returns: reranked list of (Document, score) tuples, max top_k
        """
        # Step 1: Score filter
        filtered = self.filter_by_score(docs_with_scores)
        if len(filtered) <= 1:
            return filtered[: self.top_k]

        # Step 2: LLM rerank (if 2+ candidates)
        try:
            from langchain_openai import ChatOpenAI

            passages = self.format_passages(filtered)
            prompt = RERANK_PROMPT.format(question=query, passages=passages)

            llm = ChatOpenAI(
                api_key=os.getenv("DASHSCOPE_API_KEY"),
                model=os.getenv("MODEL", "qwen-plus"),
                base_url=os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
                temperature=0,
            )
            response = await llm.ainvoke([{"role": "user", "content": prompt}])
            answer = response.content.strip()

            # Parse selection
            if answer == "无" or not answer:
                return filtered[: self.top_k]

            indices = []
            for token in re.findall(r'\d+', answer):
                idx = int(token) - 1
                if 0 <= idx < len(filtered):
                    indices.append(idx)

            if indices:
                ranked = [filtered[i] for i in indices[: self.top_k]]
                logger.info(
                    f"[RERANK] {len(docs_with_scores)}→{len(filtered)}(filter)→{len(ranked)}(rerank)"
                )
                return ranked
        except Exception as e:
            logger.warning(f"[RERANK] LLM rerank failed, using score-only: {e}")

        return filtered[: self.top_k]


# ── Simple wrapper compatible with existing tool functions ────────────

def apply_rerank(query: str, docs_with_scores: list) -> str:
    """
    Synchronous wrapper for use in existing @tool functions.
    Applies score filter only (LLM rerank is async, skip for sync tools).
    """
    filtered = Reranker.filter_by_score(docs_with_scores)
    return Reranker.format_passages(filtered, max_chars=4000)
