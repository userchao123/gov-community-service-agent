"""Preload 100 FAQ entries into Milvus semantic cache (qa_semantic_cache)."""
import sys, os, asyncio, json, time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
APP_DIR = os.path.join(PROJECT_DIR, "app")
AGENT_DIR = os.path.join(PROJECT_DIR, "agent")
sys.path.insert(0, APP_DIR)
sys.path.insert(0, AGENT_DIR)

from dotenv import load_dotenv
load_dotenv(os.path.join(AGENT_DIR, ".env"))

from langchain_community.embeddings import DashScopeEmbeddings
from pymilvus import MilvusClient

COLLECTION = "qa_semantic_cache"
EMBEDDING_DIM = 1536

async def preload():
    api_key = os.getenv("DASHSCOPE_API_KEY", "")
    milvus_host = os.getenv("MILVUS_HOST", "localhost")
    milvus_port = int(os.getenv("MILVUS_PORT", "19530"))
    uri = f"http://{milvus_host}:{milvus_port}"

    embeddings = DashScopeEmbeddings(dashscope_api_key=api_key, model="text-embedding-v2")
    client = MilvusClient(uri=uri)

    # Load FAQ
    faq_path = os.path.join(AGENT_DIR, "config", "hot_faq.json")
    with open(faq_path, "r", encoding="utf-8") as f:
        faqs = json.load(f)

    t0 = time.time()
    inserted = 0
    for faq in faqs:
        q = faq["question"]
        a = faq["answer"]
        norm = " ".join(q.strip().lower().split())
        emb = await embeddings.aembed_query(norm)

        # Delete existing entry with same normalized question
        safe_norm = norm.replace('"', '\\"')
        client.delete(collection_name=COLLECTION, filter=f'question_norm == "{safe_norm}"')

        client.insert(collection_name=COLLECTION, data=[{
            "question": q, "question_norm": norm, "answer": a,
            "scope": "public", "user_id": "", "enabled": 1,
            "embedding": emb,
        }])
        inserted += 1
        if inserted % 20 == 0:
            print(f"  {inserted}/{len(faqs)}...")

    elapsed = time.time() - t0
    print(f"Done: {inserted} FAQs in {elapsed:.0f}s")

    # Verify
    stats = client.get_collection_stats(COLLECTION)
    print(f"Collection '{COLLECTION}': {stats['row_count']} rows")


if __name__ == "__main__":
    asyncio.run(preload())
