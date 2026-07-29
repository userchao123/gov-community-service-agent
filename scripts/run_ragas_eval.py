"""
RAGAS auto-evaluation script for government service RAG system.

Evaluates 3 core metrics:
  - faithfulness      (is the answer grounded in retrieved context?)
  - context_recall    (does the context cover what the answer says?)
  - answer_relevancy  (is the answer relevant to the question?)

Usage:
  python -m scripts.run_ragas_eval              # full eval (40 cases)
  python -m scripts.run_ragas_eval --mock       # mock mode (skip real retrieval)
  python -m scripts.run_ragas_eval --limit 10   # only first 10 cases

Depends on: ragas, langchain-openai, dashscope
"""

import os
import sys
import json
import time
import argparse
from typing import Optional
from collections import defaultdict

# Add paths
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_DIR, "agent"))

from dotenv import load_dotenv
load_dotenv(os.path.join(PROJECT_DIR, "agent", ".env"))


# ── Configuration ────────────────────────────────────────────────────
LLM_CONFIG = {
    "model": os.getenv("MODEL", "qwen-plus"),
    "api_key": os.getenv("DASHSCOPE_API_KEY", ""),
    "base_url": os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    "temperature": 0,
}


def load_test_cases(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_retrieval_context(query: str) -> list[str]:
    """Call vector_tool to retrieve context chunks."""
    try:
        from tools.vector_tool import search_policy_docs
        raw = search_policy_docs.invoke({"query": query})
        if isinstance(raw, str) and raw:
            # Parse the formatted output back into chunks
            chunks = []
            for block in raw.split("\n\n"):
                block = block.strip()
                if block and "【来源:" in block:
                    # Strip the source header
                    content = block.split("\n", 1)[-1] if "\n" in block else block
                    if len(content) > 30:
                        chunks.append(content)
                elif block and len(block) > 30:
                    chunks.append(block)
            return chunks[:3]
    except Exception as e:
        print(f"  [WARN] Retrieval failed: {e}")
    return [f"[Mock context for: {query}]"]


def generate_answer(query: str, contexts: list[str]) -> str:
    """Call LLM to generate an answer based on retrieved contexts."""
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = ChatOpenAI(**LLM_CONFIG)
        context_text = "\n\n---\n\n".join(contexts[:3])

        prompt = f"""你是一个政务智能客服。请根据以下检索到的政策文档片段回答用户问题。
只使用文档中的信息，不要编造。

文档片段：
{context_text}

用户问题：{query}

请用中文回答："""

        response = llm.invoke([HumanMessage(content=prompt)])
        return response.content.strip()
    except Exception as e:
        print(f"  [WARN] LLM generation failed: {e}")
        return f"根据您的问题'{query}'，建议您查阅相关政策文件或拨打12345咨询。"


def run_ragas_eval(
    test_cases: list[dict],
    mock: bool = False,
    limit: Optional[int] = None,
) -> dict:
    """Run RAGAS evaluation on test cases."""
    try:
        from ragas import evaluate, EvaluationDataset
    except ImportError:
        print("ERROR: ragas not installed. Run: pip install ragas")
        sys.exit(1)

    # Setup RAGAS evaluator LLM via langchain (compatible with DashScope)
    from langchain_openai import ChatOpenAI
    eval_llm_lc = ChatOpenAI(**LLM_CONFIG)

    # Use legacy RAGAS metrics with LangChain LLM wrapper
    from ragas.llms import LangchainLLMWrapper
    ragas_llm = LangchainLLMWrapper(eval_llm_lc)

    from ragas.metrics import faithfulness, context_recall, answer_relevancy
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from langchain_community.embeddings import DashScopeEmbeddings
    ragas_embeddings = LangchainEmbeddingsWrapper(DashScopeEmbeddings(
        model="text-embedding-v2", dashscope_api_key=LLM_CONFIG["api_key"],
    ))

    metrics = [faithfulness, context_recall, answer_relevancy]
    for m in metrics:
        m.llm = ragas_llm
        if hasattr(m, 'embeddings'):
            m.embeddings = ragas_embeddings

    dataset = []
    cases_to_run = test_cases[:limit] if limit else test_cases

    print(f"Running RAGAS eval on {len(cases_to_run)} test cases...")
    print(f"Mode: {'MOCK' if mock else 'REAL (Milvus + LLM)'}")
    print()

    for i, case in enumerate(cases_to_run):
        question = case["question"]
        print(f"[{i+1}/{len(cases_to_run)}] {question[:60]}...", end=" ", flush=True)

        t0 = time.time()
        if mock:
            contexts = [f"Mock context paragraph for: {question}"]
            answer = f"根据相关政策，{case.get('keywords', ['请咨询'])[0]}相关内容请参考官方文件。"
        else:
            contexts = get_retrieval_context(question)
            answer = generate_answer(question, contexts)

        elapsed = time.time() - t0
        print(f"({elapsed:.1f}s) contexts={len(contexts)}")

        # Use ground truth reference if available, otherwise fall back to keywords
        reference = case.get("reference", "")
        if not reference:
            reference = f"应包含: {', '.join(case.get('keywords', []))}"

        dataset.append({
            "user_input": question,
            "response": answer,
            "retrieved_contexts": contexts,
            "reference": reference,
            "category": case.get("category", ""),
            "expected_agent": case.get("expected_agent", ""),
        })

    # Run RAGAS evaluation
    print(f"\nRunning RAGAS metrics calculation on {len(dataset)} samples...")
    from ragas import EvaluationDataset
    ragas_dataset = EvaluationDataset.from_list(dataset)
    result = evaluate(ragas_dataset, metrics=metrics)
    return result, dataset


def generate_report(result, dataset: list[dict]) -> str:
    """Generate a readable text report."""
    df = result.to_pandas()

    lines = []
    lines.append("=" * 70)
    lines.append("  RAGAS 自动评测报告 — 苏州某政务服务智能助手")
    lines.append("=" * 70)
    lines.append(f"  评测时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"  评测用例数: {len(dataset)}")
    lines.append("")

    # Overall scores
    lines.append("  一、整体指标")
    lines.append("-" * 50)
    for col in df.columns:
        if col in ("faithfulness", "context_recall", "answer_relevancy"):
            val = df[col].mean()
            lines.append(f"  {col:25s}: {val:.4f}  ({val*100:.1f}%)")
    lines.append("")

    # By category
    lines.append("  二、按场景分类")
    lines.append("-" * 50)
    cats = defaultdict(list)
    for i, row in df.iterrows():
        cat = dataset[i].get("category", "未知")
        for col in ("faithfulness", "context_recall", "answer_relevancy"):
            if col in row:
                cats[(cat, col)].append(row[col])

    cat_names = sorted(set(k[0] for k in cats))
    for cat in cat_names:
        scores = {}
        for col in ("faithfulness", "context_recall", "answer_relevancy"):
            vals = cats.get((cat, col), [])
            scores[col] = sum(vals) / len(vals) if vals else 0
        lines.append(f"  [{cat}]")
        for col, val in scores.items():
            lines.append(f"    {col}: {val:.4f} ({val*100:.1f}%)")
    lines.append("")

    # Bad cases (lowest 5 by average score)
    lines.append("  三、Bad Cases（综合得分最低的 5 个）")
    lines.append("-" * 50)

    scored = []
    for i, row in df.iterrows():
        scores = [row.get(c, 0) for c in ("faithfulness", "context_recall", "answer_relevancy")]
        avg = sum(scores) / len(scores) if scores else 0
        scored.append((i, avg, row.to_dict(), dataset[i]))

    scored.sort(key=lambda x: x[1])

    for rank, (idx, avg, row_dict, ds) in enumerate(scored[:5], 1):
        lines.append(f"  #{rank} (avg={avg:.3f})")
        lines.append(f"    问题: {ds['user_input'][:80]}")
        lines.append(f"    分类: {ds.get('category','?')}")
        for col in ("faithfulness", "context_recall", "answer_relevancy"):
            if col in row_dict:
                lines.append(f"    {col}: {row_dict[col]:.4f}")
        lines.append(f"    回答摘要: {ds['response'][:100]}...")
        lines.append("")

    lines.append("=" * 70)
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="RAGAS Evaluation for Gov Service RAG")
    parser.add_argument("--mock", action="store_true", help="Mock mode: skip real retrieval")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of test cases")
    parser.add_argument("--output", type=str, default=None, help="Output report file path")
    args = parser.parse_args()

    test_path = os.path.join(PROJECT_DIR, "test", "gov_test_grounded.json")
    if not os.path.exists(test_path):
        test_path = os.path.join(PROJECT_DIR, "test", "gov_test_cases.json")
    if not os.path.exists(test_path):
        print(f"Test cases not found: {test_path}")
        sys.exit(1)

    cases = load_test_cases(test_path)

    # Verify ragas available
    try:
        import ragas
        print(f"ragas version: {ragas.__version__}")
    except ImportError:
        print("Installing ragas...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "ragas", "-q"])
        import ragas
        print(f"ragas version: {ragas.__version__}")

    result, dataset = run_ragas_eval(cases, mock=args.mock, limit=args.limit)
    report = generate_report(result, dataset)
    print("\n" + report)

    # Save report
    report_path = args.output or os.path.join(PROJECT_DIR, "logs", "ragas_report.txt")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    main()
