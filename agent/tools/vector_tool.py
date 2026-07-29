import os
import json
from dotenv import load_dotenv
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_milvus import Milvus
from pymilvus import connections
from langchain_core.tools import tool

# ==============================================================================
# 修复 pymilvus 2.6.x 与 langchain-milvus 0.3.x 之间的兼容性问题
# ==============================================================================
original_fetch = connections._fetch_handler
def patched_fetch(alias):
    try:
        return original_fetch(alias)
    except Exception:
        from pymilvus.client.connection_manager import ConnectionManager
        mgr = ConnectionManager.get_instance()
        for mc in mgr._registry.values():
            if f"cm-{id(mc.handler)}" == alias:
                return mc.handler
        for mc in mgr._dedicated.values():
            if f"cm-{id(mc.handler)}" == alias:
                return mc.handler
        raise
connections._fetch_handler = patched_fetch
# ==============================================================================

dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
load_dotenv(dotenv_path)

_milvus_instance = None
_bm25_index = None
_bm25_registry = None  # {child_id: metadata} for metadata filtering


def _build_bm25_index(store):
    """Build BM25 index from existing Milvus collection (lazy init, no embedding calls)."""
    global _bm25_index, _bm25_registry
    if _bm25_index is not None:
        return
    try:
        from core.retrieval.hybrid_search import SimpleBM25
        from pymilvus import MilvusClient
        _bm25_index = SimpleBM25()
        _bm25_registry = {}

        # Use MilvusClient.query() — direct scalar query, no embedding needed
        mc = MilvusClient(uri="http://localhost:19530")
        col = store.collection_name
        all_data = mc.query(collection_name=col, filter="char_length > 0", output_fields=["*"], limit=10000)
        for i, row in enumerate(all_data):
            cid = f"c_{i}"
            text = row.get("text", row.get("page_content", ""))
            meta = {
                "doc_name": row.get("doc_name", ""),
                "matter_name": row.get("matter_name", ""),
                "parent_chunk_id": row.get("parent_chunk_id", ""),
                "section_type": row.get("section_type", ""),
                "category": row.get("category", ""),
                "char_length": row.get("char_length", 0),
                "chunk_level": row.get("chunk_level", "child"),
            }
            _bm25_index.index(cid, text, meta)
            _bm25_registry[cid] = meta
        print(f"[VECTOR] BM25 index built: {len(_bm25_registry)} documents")
    except Exception as e:
        print(f"[VECTOR] BM25 index build failed (vector-only mode): {e}")
        _bm25_index = None
        _bm25_registry = None


def _get_milvus_store():
    global _milvus_instance
    if _milvus_instance is not None:
        return _milvus_instance

    api_key = os.getenv("DASHSCOPE_API_KEY")
    milvus_host = os.getenv("MILVUS_HOST", "localhost")
    milvus_port = os.getenv("MILVUS_PORT", "19530")
    milvus_uri = f"http://{milvus_host}:{milvus_port}"

    print(f"[INIT] [Init] 正在连接 Milvus 向量数据库: {milvus_uri}")
    embeddings = DashScopeEmbeddings(
        dashscope_api_key=api_key,
        model="text-embedding-v2"
    )

    _milvus_instance = Milvus(
        embedding_function=embeddings,
        connection_args={"uri": milvus_uri},
        collection_name="gov_policy_suzhou",
        auto_id=True,
        drop_old=False
    )
    return _milvus_instance

@tool
def query_vector_db(query: str) -> str:
    """
    通过语义搜索查询政务服务办事指南文档（RAG）。
    当群众询问政策规定、办理条件、所需材料、办事流程等问题时，使用此工具。
    """
    try:
        store = _get_milvus_store()
        results = store.similarity_search_with_score(query, k=3)

        if not results:
            return "未在文档中检索到相关信息。"

        formatted_results = []
        for i, (doc, score) in enumerate(results):
            source = os.path.basename(doc.metadata.get('source', 'Unknown'))
            content = doc.page_content.strip()
            formatted_results.append(f"【来源: {source}】\n{content}")

        return "\n\n".join(formatted_results)
    except Exception as e:
        return f"查询向量数据库时发生错误: {str(e)}"

@tool
def search_policy_docs(
    query: str,
    filter_section: str = "",
    filter_category: str = "",
    filter_matter: str = "",
    auto_filter: bool = True,
    session_id: str = "",
) -> str:
    """
    通过语义搜索查询苏州某政务服务办事指南文档（RAG）。当群众询问政策规定、办理条件、所需材料、办事流程等问题时，使用此工具。

    支持元数据前置过滤（可选参数，不传则行为与原有完全一致）：
    - filter_section: 按章节类型过滤 (condition/materials/process/location/time_limit/faq)
    - filter_category: 按事项分类过滤 (社保/公积金/公安户政/不动产/市场监管/税务/综合)
    - filter_matter: 按具体事项名称精准过滤
    - auto_filter: 是否开启自动关键词识别过滤，默认True
    - session_id: 多轮对话会话ID，用于Query改写补全指代
    - 总开关: ENABLE_METADATA_FILTER 环境变量 (默认true)
    """
    import os as _os
    try:
        # ── Query rewrite (zero-LLM, rule-based) ──────────────────
        _rewritten_query = query
        if _os.getenv("ENABLE_QUERY_REWRITE", "true").lower() != "false":
            try:
                from core.query_rewrite import (
                    rewrite_query, get_session_slot, update_session_matter,
                    get_current_session,
                )
                # Get session_id from context (set by chat_service), NOT from LLM param
                _sid = get_current_session() or session_id
                s_slot = get_session_slot(_sid) if _sid else {}
                current_matter = s_slot.get("current_matter", None)
                _, _rewritten_query = rewrite_query(query, current_matter)
                if _sid:
                    update_session_matter(_sid, query)
                if _rewritten_query != query:
                    print(f"[VECTOR] Query rewritten: '{query[:30]}' → '{_rewritten_query[:40]}'")
            except ImportError:
                pass

        store = _get_milvus_store()

        # ── Build metadata filter ──────────────────────────────────
        milvus_expr = None
        if _os.getenv("ENABLE_METADATA_FILTER", "true").lower() != "false":
            try:
                from core.retrieval.meta_filter import MetadataFilter

                fs = filter_section.strip() if filter_section else None
                fc = filter_category.strip() if filter_category else None
                fm = filter_matter.strip() if filter_matter else None

                filters = MetadataFilter.build_filters(
                    query=_rewritten_query,
                    filter_section=fs,
                    filter_category=fc,
                    filter_matter=fm,
                    auto_filter=auto_filter,
                )
                milvus_expr = MetadataFilter.build_milvus_expr(filters)
                if milvus_expr:
                    print(f"[VECTOR] Metadata filter applied: {milvus_expr}")
            except ImportError:
                pass

        # ── Full 6-step retrieval pipeline ─────────────────────────
        # Step 0: Load config
        topk_bm25 = int(_os.getenv("RETRIEVER_TOPK_BM25", "20"))
        topk_vector = int(_os.getenv("RETRIEVER_TOPK_VECTOR", "20"))
        topk_rerank = int(_os.getenv("RETRIEVER_TOPK_RERANK", "10"))
        topk_final = int(_os.getenv("RETRIEVER_TOPK_FINAL", "3"))
        rrf_k = int(_os.getenv("RETRIEVER_RRF_K", "60"))
        enable_rerank = _os.getenv("ENABLE_RERANK", "true").lower() != "false"
        rerank_threshold = float(_os.getenv("RERANK_THRESHOLD", "0.3"))

        # Build BM25 index on first use
        _build_bm25_index(store)

        if _bm25_index is not None and _bm25_registry is not None:
            # Step 1: Metadata filter (already built above as milvus_expr)
            eligible_ids = None
            if milvus_expr:
                try:
                    from core.retrieval.meta_filter import MetadataFilter
                    filters_simple = MetadataFilter.build_filters(
                        query=_rewritten_query, filter_section=filter_section.strip() if filter_section else None,
                        filter_category=filter_category.strip() if filter_category else None,
                        filter_matter=filter_matter.strip() if filter_matter else None,
                        auto_filter=auto_filter,
                    )
                    eligible_ids = MetadataFilter.filter_doc_ids(_bm25_registry, filters_simple) if filters_simple else None
                except Exception:
                    pass

            # Step 2: Coarse retrieval — BM25 + Vector in parallel (use rewritten query)
            bm25_results = _bm25_index.search(_rewritten_query, doc_ids=eligible_ids or None, top_k=topk_bm25)
            try:
                if milvus_expr:
                    vec_raw = store.similarity_search_with_score(_rewritten_query, k=topk_vector, expr=milvus_expr)
                else:
                    vec_raw = store.similarity_search_with_score(_rewritten_query, k=topk_vector)
            except Exception:
                vec_raw = []

            vec_results = []
            for doc, score in vec_raw:
                for cid, meta in _bm25_registry.items():
                    if meta.get("doc_name") == doc.metadata.get("doc_name") and \
                       meta.get("parent_chunk_id") == doc.metadata.get("parent_chunk_id"):
                        vec_results.append((cid, 1.0 - float(score)))
                        break

            # Step 3: RRF fusion
            from core.retrieval.hybrid_search import rrf_fuse
            fused_ids = rrf_fuse(bm25_results, vec_results, k=rrf_k)

            # Step 4: Parent dedup (by parent_chunk_id, keep highest RRF score)
            try:
                from core.retrieval.pc_ingestion import load_parent_lookup
                parent_map = load_parent_lookup()
            except Exception:
                parent_map = {}

            # Map child_ids → parent chunks with best RRF score per parent
            parent_scores = {}  # pid → (best_rrf_score, metadata, parent_text)
            for rank, fid in enumerate(fused_ids):
                meta = _bm25_registry.get(fid, {})
                pid = meta.get("parent_chunk_id", "")
                if not pid:
                    continue
                rrf_score = 1.0 / (rrf_k + rank + 1)
                if pid not in parent_scores or rrf_score > parent_scores[pid][0]:
                    pinfo = parent_map.get(pid, {})
                    parent_scores[pid] = (rrf_score, {
                        "content": pinfo.get("text", ""),
                        "source": pinfo.get("doc_name", meta.get("doc_name", "Unknown")),
                        "section": meta.get("section_type", ""),
                        "parent_id": pid,
                        "rrf_score": round(rrf_score, 4),
                        "child_count": 1,
                    })
                else:
                    parent_scores[pid][1]["child_count"] += 1

            # Sort by RRF score, take top-K for rerank
            sorted_parents = sorted(parent_scores.values(), key=lambda x: -x[0])
            rerank_candidates = [p[1] for p in sorted_parents[:topk_rerank]]

            # Step 5: Rerank with cross-encoder (if enabled)
            if enable_rerank and rerank_candidates:
                try:
                    from core.retrieval.reranker_cross import rerank_passages
                    rerank_candidates = rerank_passages(
                        query=_rewritten_query,
                        passages=rerank_candidates,
                        top_k=topk_rerank,
                        threshold=rerank_threshold,
                    )
                    print(f"[VECTOR] Rerank: {len(sorted_parents)} parents → {len(rerank_candidates)} after threshold={rerank_threshold}")
                except Exception as e:
                    print(f"[VECTOR] Rerank failed, using RRF scores: {e}")

            # Step 6: Format final Top-K results
            final_docs = rerank_candidates[:topk_final] if rerank_candidates else []
            if final_docs:
                formatted = []
                for i, fd in enumerate(final_docs):
                    fmt = f"【来源: {fd['source']}"
                    if fd.get('section'):
                        fmt += f" | 章节: {fd['section']}"
                    fmt += f" | RRF={fd.get('rrf_score','-')}"
                    if fd.get('rerank_score') is not None:
                        fmt += f" | Rerank={fd['rerank_score']}"
                    fmt += f" | 匹配: {fd.get('child_count',1)}个子块"
                    fmt += f"】\n{fd['content']}"
                    formatted.append(fmt)
                print(f"[VECTOR] Pipeline: BM25({len(bm25_results)})+Vec({len(vec_raw)}) "
                      f"→ RRF→{len(parent_scores)}parents→Rerank→{len(final_docs)}final")
                return "\n\n---\n\n".join(formatted)

        # ── Fallback: Vector-only search ──────────────────────────
        if milvus_expr:
            results = store.similarity_search_with_score(query, k=5, expr=milvus_expr)
        else:
            results = store.similarity_search_with_score(query, k=5)

        if not results:
            return "未在文档中检索到相关信息。"

        # ── Child→Parent expansion + dedup ───────────────────────
        try:
            from core.retrieval.pc_ingestion import _child_to_parent_results
            parent_results = _child_to_parent_results(results)
            if parent_results:
                formatted_results = []
                for pr in parent_results:
                    fmt = f"【来源: {pr['source']}"
                    if pr['section']:
                        fmt += f" | 章节: {pr['section']}"
                    if pr['child_count'] > 1:
                        fmt += f" | 匹配: {pr['child_count']}个子块"
                    fmt += f"】\n{pr['content']}"
                    formatted_results.append(fmt)
                result_text = "\n\n---\n\n".join(formatted_results)
                # Log dedup stats
                unique = len(parent_results)
                raw = len(results)
                if raw > unique:
                    print(f"[VECTOR] Child→Parent: {raw} children → {unique} unique parents (dedup)")
                return result_text
        except ImportError:
            pass

        # ── Fallback: return child chunks directly ─────────────────
        formatted_results = []
        for i, (doc, score) in enumerate(results):
            source = _os.path.basename(doc.metadata.get('source', 'Unknown'))
            content = doc.page_content.strip()
            section = doc.metadata.get('section_type', '')
            if section:
                formatted_results.append(f"【来源: {source} | 章节: {section}】\n{content}")
            else:
                formatted_results.append(f"【来源: {source}】\n{content}")

        return "\n\n".join(formatted_results)
    except Exception as e:
        return f"查询向量数据库时发生错误: {str(e)}"
