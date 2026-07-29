"""
Pure size-driven Parent-Child chunking for Milvus vector store.

Strategy:
  Parent chunks: 500 chars, 50 overlap → returned to LLM (semantic completeness)
  Child chunks:  150 chars, 30 overlap → vector indexed (retrieval precision)
  Each child links to its parent via parent_chunk_id metadata.

No markdown parsing — works with any text format.
"""

import os
import re
import hashlib
import json
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# ── Chunking parameters ──────────────────────────────────────────────
PARENT_SIZE = 1000         # parent: 1000 Chinese chars
PARENT_OVERLAP = 200       # parent: 20% overlap
CHILD_SIZE = 200           # child: 200 Chinese chars
CHILD_OVERLAP = 30         # child: 15% overlap


def _count_chinese_chars(text: str) -> int:
    """Count Chinese characters + punctuation as effective length."""
    # Count CJK characters + fullwidth punctuation
    count = 0
    for ch in text:
        if '一' <= ch <= '鿿' or '　' <= ch <= '〿' or '＀' <= ch <= '￯':
            count += 1
        elif ch not in (' ', '\n', '\r', '\t'):
            count += 0.5  # ASCII chars count as 0.5
    return int(count)


def _split_by_size(text: str, chunk_size: int, overlap: int) -> list[str]:
    """
    Split text into chunks of `chunk_size` Chinese chars with `overlap`.

    Uses simple sliding window — no markdown structure awareness.
    Compatible with any text format.
    """
    chunks = []
    i = 0
    while i < len(text):
        # Take a window of ~chunk_size*2 raw chars (Chinese chars ≈ 1:1, ASCII ≈ 2:1)
        window_end = min(i + chunk_size * 3, len(text))
        window = text[i:window_end]

        # Trim to approximate chunk_size Chinese chars
        trimmed = _trim_to_chinese_chars(window, chunk_size)
        chunks.append(trimmed)

        # Advance by (chunk_size - overlap) worth of chars
        advance = max(1, chunk_size - overlap)
        j = i
        count = 0
        while j < len(text) and count < advance:
            ch = text[j]
            if '一' <= ch <= '鿿' or '　' <= ch <= '〿' or '＀' <= ch <= '￯':
                count += 1
            else:
                count += 0.5
            j += 1
        i = j
        if i >= len(text) - 5:
            break

    return chunks


def _trim_to_chinese_chars(text: str, target: int) -> str:
    """Trim text to approximately target Chinese characters."""
    count = 0
    for i, ch in enumerate(text):
        if '一' <= ch <= '鿿' or '　' <= ch <= '〿' or '＀' <= ch <= '￯':
            count += 1
        else:
            count += 0.5
        if count >= target:
            return text[:i + 1]
    return text


def _extract_matter_name(filename: str) -> str:
    """Extract matter name from filename: '01_社保参保证明打印.md' → '社保参保证明打印'."""
    base = os.path.splitext(filename)[0]
    cleaned = re.sub(r'^\d{2}_', '', base)
    return cleaned


def _detect_section_type(text: str) -> str:
    """
    Detect which section type a chunk belongs to based on content.
    Returns one of: condition, materials, process, location, time_limit, faq, other
    """
    text_lower = text.lower()
    # Check for H2 headers first (strongest signal)
    header_match = re.match(r'^##\s+(.+)$', text.strip(), re.MULTILINE)
    if header_match:
        header = header_match.group(1)
    else:
        header = text[:100]

    section_map = [
        (r'(条件|资格|要求|适用范围|申请条件)', 'condition'),
        (r'(材料|资料|证件|提交|携带|准备)', 'materials'),
        (r'(流程|步骤|程序|操作|办理流程)', 'process'),
        (r'(地点|地址|位置|大厅|窗口|去哪|所在)', 'location'),
        (r'(时限|期限|工作日|时间|多久|时效)', 'time_limit'),
        (r'(问题|问答|FAQ|咨询|常见)', 'faq'),
    ]
    for pattern, stype in section_map:
        if re.search(pattern, header):
            return stype

    # Fallback: check first 200 chars
    snippet = text_lower[:200]
    for pattern, stype in section_map:
        if re.search(pattern, snippet):
            return stype

    return 'other'


def _detect_category(filename: str) -> str:
    """Detect category from filename."""
    cat_map = {
        '社保': '社保', '公积金': '公积金',
        '身份证': '公安户政', '户口': '公安户政', '居住证': '公安户政',
        '护照': '公安户政', '出入境': '公安户政', '无犯罪': '公安户政',
        '不动产': '不动产', '房产': '不动产',
        '营业执照': '市场监管', '食品经营': '市场监管',
        '个税': '税务', '完税': '税务', '发票': '税务',
        '苏服办': '综合', '预约': '综合', '老年人': '综合', '残疾证': '综合', '档案': '综合',
    }
    for kw, cat in cat_map.items():
        if kw in filename:
            return cat
    return '综合'


class ParentChildIngestor:
    """
    Parent-Child chunking ingestor for Milvus.

    Usage:
        ingestor = ParentChildIngestor(milvus_uri="http://localhost:19530")
        stats = ingestor.ingest("mock_data/")
    """

    def __init__(
        self,
        milvus_uri: str = "http://localhost:19530",
        collection_name: str = "gov_policy_docs_pc",
        embedding_api_key: Optional[str] = None,
    ):
        self.milvus_uri = milvus_uri
        self.collection_name = collection_name
        self.embedding_api_key = embedding_api_key or os.getenv("DASHSCOPE_API_KEY", "")
        self._embeddings = None

    def _init_embeddings(self):
        if self._embeddings is None:
            from langchain_community.embeddings import DashScopeEmbeddings
            self._embeddings = DashScopeEmbeddings(
                dashscope_api_key=self.embedding_api_key,
                model="text-embedding-v2",
            )

    def ingest(self, data_dir: str) -> dict:
        """
        Ingest all .md files in data_dir using parent-child chunking.

        Returns: {"files": N, "parents": M, "children": K}
        """
        self._init_embeddings()

        print(f"[PC-INGEST] Loading documents from: {data_dir}")
        files = sorted(f for f in os.listdir(data_dir) if f.endswith('.md'))

        all_child_docs = []
        total_parents = 0
        total_children = 0

        for doc_id, filename in enumerate(files):
            filepath = os.path.join(data_dir, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                text = f.read()

            matter_name = _extract_matter_name(filename)

            # ── Step 1: Split into parent chunks (500/50) ──────────────
            parents = _split_by_size(text, chunk_size=PARENT_SIZE, overlap=PARENT_OVERLAP)
            print(f"[PC-INGEST]   {filename}: {len(text)} chars → {len(parents)} parents")

            # ── Step 2: Split each parent into child chunks (150/30) ───
            for p_idx, parent_text in enumerate(parents):
                parent_id = f"parent_{doc_id:03d}_{p_idx}"
                children = _split_by_size(parent_text, chunk_size=CHILD_SIZE, overlap=CHILD_OVERLAP)

                for c_idx, child_text in enumerate(children):
                    child_id = f"child_{doc_id:03d}_{p_idx}_{c_idx}"
                    section_type = _detect_section_type(child_text)
                    category = _detect_category(filename)
                    metadata = {
                        "doc_name": filename,
                        "matter_name": matter_name,
                        "chunk_level": "child",
                        "parent_chunk_id": parent_id,
                        "char_length": _count_chinese_chars(child_text),
                        "section_type": section_type,
                        "category": category,
                    }
                    all_child_docs.append({
                        "chunk_id": child_id,
                        "text": child_text,
                        "parent_text": parent_text,
                        "parent_id": parent_id,
                        "metadata": metadata,
                    })
                    total_children += 1
                total_parents += 1

        # ── Step 3: Write to Milvus + save parent lookup ────────────
        if all_child_docs:
            self._write_to_milvus(all_child_docs)
            self._save_parent_lookup(all_child_docs)
        print(f"[PC-INGEST] Done: {len(files)} files → {total_parents} parents, {total_children} children")

        return {"files": len(files), "parents": total_parents, "children": total_children}

    def _write_to_milvus(self, child_docs: list[dict]):
        """Write child chunks (only children go to Milvus) with metadata."""
        from langchain_core.documents import Document
        from langchain_milvus import Milvus

        docs = []
        for cd in child_docs:
            doc = Document(
                page_content=cd["text"],
                metadata=cd["metadata"],
            )
            docs.append(doc)

        print(f"[PC-INGEST] Writing {len(docs)} child chunks to Milvus collection '{self.collection_name}'...")
        try:
            Milvus.from_documents(
                docs,
                self._embeddings,
                connection_args={"uri": self.milvus_uri},
                collection_name=self.collection_name,
                drop_old=True,
            )
        except Exception:
            # On Windows, drop may fail due to file locks — try without drop
            print(f"[PC-INGEST] Drop failed (file lock?), trying incremental...")
            Milvus.from_documents(
                docs,
                self._embeddings,
                connection_args={"uri": self.milvus_uri},
                collection_name=self.collection_name,
                drop_old=False,
            )
        print(f"[PC-INGEST] {len(docs)} child chunks written to Milvus")


    def _save_parent_lookup(self, child_docs: list[dict]):
        """Save parent ID → parent text mapping to disk for retrieval expansion."""
        parent_map = {}
        for cd in child_docs:
            pid = cd["parent_id"]
            if pid not in parent_map:
                parent_map[pid] = {
                    "text": cd["parent_text"],
                    "doc_name": cd["metadata"]["doc_name"],
                    "matter_name": cd["metadata"]["matter_name"],
                }
        lookup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))), "data")
        os.makedirs(lookup_dir, exist_ok=True)
        path = os.path.join(lookup_dir, "parent_lookup.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(parent_map, f, ensure_ascii=False, indent=2)
        print(f"[PC-INGEST] Saved {len(parent_map)} parent entries to {path}")


# ── Module-level parent lookup loader ────────────────────────────────

_parent_cache: Optional[dict] = None


def load_parent_lookup() -> dict:
    """Load parent ID → {text, doc_name, matter_name} mapping from disk."""
    global _parent_cache
    if _parent_cache is not None:
        return _parent_cache
    lookup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))), "data")
    path = os.path.join(lookup_dir, "parent_lookup.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            _parent_cache = json.load(f)
        return _parent_cache
    return {}


def _child_to_parent_results(child_results: list) -> list:
    """
    Convert child chunk retrieval results to parent chunks.
    Steps: ① extract parent_chunk_id from metadata
           ② deduplicate (multiple children → same parent)
           ③ look up parent text from parent_lookup.json
           ④ return deduped parent texts with source info
    """
    parent_map = load_parent_lookup()
    if not parent_map:
        # No parent lookup available — return child texts as-is
        return [{
            "content": doc.page_content,
            "source": os.path.basename(doc.metadata.get("source", "Unknown")),
            "section": doc.metadata.get("section_type", ""),
            "parent_id": doc.metadata.get("parent_chunk_id", ""),
        } for doc, _ in child_results]

    seen_parents = set()
    parent_results = []
    for doc, score in child_results:
        pid = doc.metadata.get("parent_chunk_id", "")
        if not pid or pid in seen_parents:
            continue
        seen_parents.add(pid)
        pinfo = parent_map.get(pid, {})
        parent_text = pinfo.get("text", doc.page_content)
        doc_name = pinfo.get("doc_name", os.path.basename(doc.metadata.get("source", "Unknown")))
        parent_results.append({
            "content": parent_text,
            "source": doc_name,
            "section": doc.metadata.get("section_type", ""),
            "parent_id": pid,
            "child_count": sum(1 for d, _ in child_results
                              if d.metadata.get("parent_chunk_id") == pid),
        })

    return parent_results[:3]  # Top-3 parents after dedup


def run_ingestion(data_dir: str = "mock_data"):
    """Convenience entry point."""
    # Use timestamped collection to avoid file-lock conflicts on Windows
    import time
    coll_name = f"gov_policy_docs_pc_v2"
    ingestor = ParentChildIngestor(
        milvus_uri=f"http://{os.getenv('MILVUS_HOST', 'localhost')}:{os.getenv('MILVUS_PORT', '19530')}",
        collection_name=coll_name,
    )
    return ingestor.ingest(data_dir)


if __name__ == "__main__":
    import sys
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "mock_data"
    stats = run_ingestion(data_dir)
    print(f"\nIngestion complete: {stats}")
