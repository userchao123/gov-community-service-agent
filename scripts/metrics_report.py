"""
Metrics report generator — reads trace logs and outputs 24h summary.

Usage: python scripts/metrics_report.py
"""

import os
import sys
import json
from datetime import datetime, timedelta
from collections import defaultdict

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACE_LOG = os.path.join(PROJECT_DIR, "logs", "traces.jsonl")
BAD_CASE_LOG = os.path.join(PROJECT_DIR, "logs", "bad_cases.log")


def parse_timestamp(ts_str: str) -> datetime:
    try:
        return datetime.fromisoformat(ts_str)
    except Exception:
        return datetime.min


def generate_report(hours: int = 24):
    cutoff = datetime.now() - timedelta(hours=hours)

    # Read traces
    traces = []
    if os.path.exists(TRACE_LOG):
        with open(TRACE_LOG, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    t = json.loads(line)
                    if parse_timestamp(t.get("timestamp", "")) >= cutoff:
                        traces.append(t)
                except json.JSONDecodeError:
                    continue

    if not traces:
        print("No trace data in the last", hours, "hours.")
        return

    total = len(traces)

    # Routing distribution
    agents = defaultdict(int)
    for t in traces:
        agents[t.get("routing_agent", "unknown")] += 1

    # Tool call stats
    tool_total = sum(len(t.get("tool_calls", [])) for t in traces)
    tool_failures = sum(
        sum(1 for tc in t.get("tool_calls", []) if not tc.get("success"))
        for t in traces
    )

    # Latency
    latencies = [t.get("total_latency_ms", 0) for t in traces if t.get("total_latency_ms")]
    avg_latency = sum(latencies) / max(1, len(latencies))
    ttfts = [t.get("ttft_ms", 0) for t in traces if t.get("ttft_ms", 0) > 0]
    avg_ttft = sum(ttfts) / max(1, len(ttfts))

    # Cache / Transfer / Fallback
    cache_hits = sum(1 for t in traces if t.get("cache_hit"))
    transfers = sum(1 for t in traces if t.get("human_transfer"))
    fallbacks = sum(1 for t in traces if t.get("fallback_triggered"))

    # Tokens
    total_input = sum(t.get("input_tokens", 0) for t in traces)
    total_output = sum(t.get("output_tokens", 0) for t in traces)

    # Bad case distribution
    bad_tags = defaultdict(int)
    for t in traces:
        for tag in t.get("bad_case_tags", []):
            bad_tags[tag] += 1

    print("=" * 60)
    print(f"  METRICS REPORT (last {hours}h, {datetime.now().strftime('%Y-%m-%d %H:%M')})")
    print("=" * 60)
    print(f"  Total Requests:        {total}")
    print(f"  Avg Latency (ms):      {round(avg_latency, 1)}")
    print(f"  Avg TTFT (ms):         {round(avg_ttft, 1)}")
    print(f"  Total Tool Calls:      {tool_total}")
    print(f"  Tool Success Rate:     {round((1 - tool_failures/max(1,tool_total))*100, 1)}%")
    print(f"  Cache Hit Rate:        {round(cache_hits/max(1,total)*100, 1)}%")
    print(f"  Human Transfer Rate:   {round(transfers/max(1,total)*100, 1)}%")
    print(f"  Fallback Rate:         {round(fallbacks/max(1,total)*100, 1)}%")
    print(f"  Total Input Tokens:    {total_input:,}")
    print(f"  Total Output Tokens:   {total_output:,}")
    print()
    print("  Routing Distribution:")
    for agent, count in sorted(agents.items(), key=lambda x: -x[1]):
        print(f"    {agent}: {count} ({round(count/max(1,total)*100,1)}%)")
    if bad_tags:
        print()
        print("  Bad Case Distribution:")
        for tag, count in sorted(bad_tags.items(), key=lambda x: -x[1]):
            print(f"    {tag}: {count}")
    print("=" * 60)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=int, default=24, help="Time window in hours")
    args = parser.parse_args()
    generate_report(hours=args.hours)
