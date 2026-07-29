"""
Enhanced document ingestion with metadata-aware chunking.

Fixes:
- chunk_size 500→1000 with better separators for structured gov docs
- Automatic metadata extraction (matter_type, category, department)
- Incremental mode (default) with change detection
- Score metadata added at chunk level

Usage:
    from core.retrieval.ingestion import EnhancedIngestor
    ingestor = EnhancedIngestor(milvus_uri="http://localhost:19530")
    ingestor.ingest("mock_data/", incremental=True)
"""

import os
import re
import hashlib
import json
from typing import Optional
from datetime import datetime

# ── Document metadata extraction ─────────────────────────────────────

CATEGORY_PATTERNS = {
    "社保": r"社保|养老金|参保|缴费",
    "公积金": r"公积金|住房公积金",
    "公安户政": r"身份证|户口|居住证|护照|无犯罪",
    "不动产": r"不动产|房产证|房产过户|登记证明",
    "市场监管": r"营业执照|食品经营|市场监管",
    "税务": r"个税|完税|发票|税务",
    "综合": r"苏服办|预约|老年人|残疾证|档案",
}

DEPARTMENT_PATTERNS = {
    "社保局": r"社保局|社会保险",
    "公积金中心": r"公积金中心|住房公积金",
    "公安局": r"公安局|出入境",
    "不动产登记中心": r"不动产登记中心|不动产",
    "市场监管局": r"市场监督管理局|市场监管",
    "税务局": r"税务局|税务",
}


class EnhancedIngestor:
    """
    Metadata-aware document ingestor with optimized chunking for gov docs.

    Key improvements over test/milvus_rag.py:
    1. chunk_size=1000 (was 500) — preserves policy clause integrity
    2. chunk_overlap=100 (was 50) — better context continuity
    3. Automatic metadata extraction from filename + content
    4. Incremental mode with content hash change detection
    5. Chunk-level metadata: source, section, matter_type, department
    """

    def __init__(
        self,
        milvus_uri: str = "http://localhost:19530",
        collection_name: str = "gov_policy_docs",
        embedding_api_key: Optional[str] = None,
    ):
        self.milvus_uri = milvus_uri
        self.collection_name = collection_name
        self.embedding_api_key = embedding_api_key or os.getenv("DASHSCOPE_API_KEY", "")
        self._store = None
        self._embeddings = None
        self._chunk_registry: dict[str, str] = {}  # filename → hash

    def _init_store(self):
        if self._store is not None:
            return
        from langchain_community.embeddings import DashScopeEmbeddings
        from langchain_milvus import Milvus

        self._embeddings = DashScopeEmbeddings(
            dashscope_api_key=self.embedding_api_key,
            model="text-embedding-v2",
        )
        self._store = Milvus(
            embedding_function=self._embeddings,
            connection_args={"uri": self.milvus_uri},
            collection_name=self.collection_name,
            auto_id=True,
            drop_old=False,
        )

    @staticmethod
    def _extract_metadata(filename: str, content: str) -> dict:
        """Extract matter_type, category, department from filename + content."""
        base = os.path.splitext(filename)[0]
        # Remove leading number prefix like "01_"
        base_clean = re.sub(r'^\d{2}_', '', base)

        # Determine category
        category = "综合"
        for cat, pattern in CATEGORY_PATTERNS.items():
            if re.search(pattern, base_clean) or re.search(pattern, content[:200]):
                category = cat
                break

        # Determine department
        department = "综合政务服务"
        for dept, pattern in DEPARTMENT_PATTERNS.items():
            if re.search(pattern, content[:500]):
                department = dept
                break

        # Determine section from content headers
        sections = []
        for match in re.finditer(r'^##\s+(.+)$', content, re.MULTILINE):
            sections.append(match.group(1).strip())

        return {
            "source": filename,
            "matter_name": base_clean,
            "category": category,
            "department": department,
            "sections": sections,
        }

    def ingest(self, data_dir: str, incremental: bool = True) -> dict:
        """
        Ingest markdown documents with enhanced chunking.

        Args:
            data_dir: directory containing .md files
            incremental: if True, skip unchanged files

        Returns: {"files": N, "chunks": M, "new": K, "skipped": S}
        """
        from langchain_community.document_loaders import DirectoryLoader, TextLoader
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        self._init_store()

        print(f"[RETRIEVAL] Loading documents from: {data_dir}")
        loader = DirectoryLoader(
            data_dir, glob="*.md",
            loader_cls=TextLoader,
            loader_kwargs={"encoding": "utf-8"},
        )
        documents = loader.load()
        print(f"[RETRIEVAL] Loaded {len(documents)} documents")

        # Load chunk registry for incremental mode
        registry_path = os.path.join(data_dir, ".chunk_registry.json")
        if incremental and os.path.exists(registry_path):
            with open(registry_path, "r", encoding="utf-8") as f:
                self._chunk_registry = json.load(f)

        # Enhanced chunking: larger chunks, better separators
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,        # 500→1000: preserve policy clause integrity
            chunk_overlap=100,      # 50→100: better continuity
            separators=[
                "\n## ",            # ## Section headers — strongest boundary
                "\n### ",           # ### Sub-section
                "\n#### ",          # #### Sub-sub-section
                "\n- ",             # List items
                "\n\n",             # Paragraph break
                "\n",               # Line break
                "。",               # Chinese period
                "；",               # Chinese semicolon
                " ",                # Space
                "",                 # Character
            ],
        )

        all_chunks = []
        stats = {"files": len(documents), "chunks": 0, "new": 0, "skipped": 0}
        new_registry = {}

        for doc in documents:
            source = os.path.basename(doc.metadata.get("source", "unknown"))
            content = doc.page_content
            content_hash = hashlib.md5(content.encode()).hexdigest()

            # Incremental check
            if incremental and source in self._chunk_registry:
                if self._chunk_registry[source] == content_hash:
                    stats["skipped"] += 1
                    new_registry[source] = content_hash
                    print(f"[RETRIEVAL]   SKIP (unchanged): {source}")
                    continue

            # Extract metadata for this document
            meta = self._extract_metadata(source, content)

            # Split into chunks
            chunks = text_splitter.split_text(content)
            stats["chunks"] += len(chunks)
            stats["new"] += 1
            new_registry[source] = content_hash

            print(f"[RETRIEVAL]   INGEST: {source} → {len(chunks)} chunks [{meta['category']}]")

            # Enrich each chunk with metadata
            from langchain_core.documents import Document
            for i, chunk_text in enumerate(chunks):
                chunk_meta = {
                    "source": source,
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "matter_name": meta["matter_name"],
                    "category": meta["category"],
                    "department": meta["department"],
                    "ingested_at": datetime.now().isoformat(),
                }
                # Detect which section this chunk belongs to
                for section in meta["sections"]:
                    if section in chunk_text:
                        chunk_meta["section"] = section
                        break
                all_chunks.append(Document(page_content=chunk_text, metadata=chunk_meta))

        if all_chunks:
            # Build Milvus collection from enriched chunks
            from langchain_milvus import Milvus
            print(f"[RETRIEVAL] Writing {len(all_chunks)} chunks to Milvus...")
            Milvus.from_documents(
                all_chunks,
                self._embeddings,
                connection_args={"uri": self.milvus_uri},
                collection_name=self.collection_name,
                drop_old=(not incremental),  # Only drop if doing full refresh
            )
            print(f"[RETRIEVAL] Done: {len(all_chunks)} chunks ingested")

        # Save registry
        os.makedirs(os.path.dirname(registry_path) or ".", exist_ok=True)
        with open(registry_path, "w", encoding="utf-8") as f:
            json.dump(new_registry, f, ensure_ascii=False, indent=2)

        return stats


def run_ingestion(data_dir: str = "mock_data", incremental: bool = True):
    """Convenience entry point."""
    ingestor = EnhancedIngestor(
        milvus_uri=f"http://{os.getenv('MILVUS_HOST', 'localhost')}:{os.getenv('MILVUS_PORT', '19530')}",
        collection_name="gov_policy_docs",
    )
    return ingestor.ingest(data_dir, incremental=incremental)


if __name__ == "__main__":
    import sys
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "mock_data"
    incremental = "--full" not in sys.argv
    stats = run_ingestion(data_dir, incremental=incremental)
    print(f"\nIngestion complete: {stats}")
