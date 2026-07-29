"""
Hybrid fusion: combine vector search + knowledge graph results.

Fixes the "vector and graph are independent tools" problem by providing
a unified fusion function that both tools can feed into.

Strategy: Reciprocal Rank Fusion (RRF) — simple, no training needed.
"""

import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── RRF (Reciprocal Rank Fusion) ─────────────────────────────────────

def reciprocal_rank_fusion(
    vector_results: list[str],
    graph_results: list[str],
    k: int = 60,
    top_n: int = 3,
) -> list[tuple[str, float]]:
    """
    Combine vector and graph results using RRF.

    Each result gets score = sum(1 / (k + rank_i)) across both sources.
    Results appearing in both sources get boosted.

    Args:
        vector_results: ranked text chunks from Milvus
        graph_results: ranked text from Neo4j/Cypher
        k: RRF constant (default 60)
        top_n: number of results to return

    Returns: list of (text, score) sorted by score descending
    """
    scores: dict[str, float] = {}

    for i, text in enumerate(vector_results):
        key = text[:200]  # Use first 200 chars as dedup key
        scores[key] = scores.get(key, 0) + 1.0 / (k + i + 1)

    for i, text in enumerate(graph_results):
        key = text[:200]
        scores[key] = scores.get(key, 0) + 1.0 / (k + i + 1)

    ranked = sorted(scores.items(), key=lambda x: -x[1])
    return [(key, score) for key, score in ranked[:top_n]]


def fuse_results(
    vector_answer: str,
    graph_answer: str,
    query: str,
    top_n: int = 3,
) -> str:
    """
    Fuse vector and graph tool results into a single coherent context.

    Handles:
    - Both available → RRF fusion
    - Only vector available → use vector
    - Only graph available → use graph
    - Neither available → empty

    Returns a single string suitable for LLM context injection.
    """
    # Parse vector results
    vector_items = []
    if vector_answer and "未找到" not in vector_answer and "未在文档中" not in vector_answer:
        for block in vector_answer.split("\n\n"):
            block = block.strip()
            if block and not block.startswith("查询"):
                # Strip source markers
                block = re.sub(r'^【来源: .+?】\n?', '', block)
                if len(block) > 50:
                    vector_items.append(block)

    # Parse graph results
    graph_items = []
    if graph_answer and "未找到" not in graph_answer and "未查询到" not in graph_answer:
        for block in graph_answer.split("\n"):
            block = block.strip()
            if block.startswith("- ") and len(block) > 10:
                graph_items.append(block[2:])
            elif block and not block.startswith("图谱") and not block.startswith("命中"):
                if len(block) > 20:
                    graph_items.append(block)

    # Fusion
    if vector_items and graph_items:
        fused = reciprocal_rank_fusion(vector_items, graph_items, top_n=top_n)
        parts = ["【综合检索结果（向量+图谱融合）】"]
        for text, score in fused:
            parts.append(f"- {text[:500]}")
        logger.info(f"[FUSION] Combined {len(vector_items)} vector + {len(graph_items)} graph → {len(fused)} fused")
        return "\n".join(parts)

    if vector_items:
        return "【向量检索结果】\n" + "\n".join(f"- {t[:500]}" for t in vector_items[:top_n])

    if graph_items:
        return "【知识图谱检索结果】\n" + "\n".join(f"- {t[:500]}" for t in graph_items[:top_n])

    return ""


def categorize_query(query: str) -> dict:
    """
    Quick pre-classification of query to guide retrieval strategy.

    Returns dict with flags for:
    - need_vector: fuzzy semantic matching needed
    - need_graph: structured parameter lookup needed
    - categories: detected matter categories
    """
    q = query.lower()
    result = {
        "need_vector": True,   # Always try vector for gov queries
        "need_graph": False,   # Only for structured queries
        "categories": [],
    }

    # Structured query patterns → need graph
    structured_patterns = [
        r'能.{0,3}(挂|装|放|接|绑)',
        r'(几|多少).{0,3}(个|块|张|份|种)',
        r'(属于|归属|归).{0,3}(哪个|什么|哪个部门)',
        r'(有哪些|列出|列举|所有)',
        r'(在哪儿|去哪里|哪个大厅|哪个窗口)',
    ]
    for pat in structured_patterns:
        if re.search(pat, q):
            result["need_graph"] = True
            break

    # Detect categories for filtered search
    cat_map = {
        "社保": ["社保", "养老", "参保", "缴费"],
        "公积金": ["公积金"],
        "公安户政": ["身份证", "户口", "居住证", "护照"],
        "不动产": ["房产", "不动产", "过户"],
        "市场监管": ["营业执照", "食品经营"],
        "税务": ["个税", "发票", "税务"],
    }
    for cat, keywords in cat_map.items():
        if any(kw in q for kw in keywords):
            result["categories"].append(cat)

    return result
