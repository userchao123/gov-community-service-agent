"""
MetricsCollector: lightweight in-memory metrics with JSON snapshot.

Read by scripts/metrics_report.py for 24h reports.
Toggle: ENABLE_OBSERVABILITY=true
"""

import os
import json
import time
import threading
from collections import defaultdict
from datetime import datetime, timedelta

METRICS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "logs", "metrics_snapshot.json"
)


class MetricsCollector:
    """Thread-safe in-memory metrics collector."""

    def __init__(self, window_hours: int = 24):
        self._lock = threading.Lock()
        self._window_hours = window_hours
        self._records: list[dict] = []

    def record(self, trace_summary: dict):
        """Record a conversation turn."""
        with self._lock:
            self._records.append({
                "ts": time.time(),
                "routing_agent": trace_summary.get("routing_agent", ""),
                "total_latency_ms": trace_summary.get("total_latency_ms", 0),
                "ttft_ms": trace_summary.get("ttft_ms", 0),
                "input_tokens": trace_summary.get("input_tokens", 0),
                "output_tokens": trace_summary.get("output_tokens", 0),
                "tool_calls": len(trace_summary.get("tool_calls", [])),
                "tool_failures": sum(1 for t in trace_summary.get("tool_calls", []) if not t.get("success")),
                "cache_hit": trace_summary.get("cache_hit", False),
                "human_transfer": trace_summary.get("human_transfer", False),
                "fallback_triggered": trace_summary.get("fallback_triggered", False),
                "bad_case_tags": trace_summary.get("bad_case_tags", []),
            })
            self._prune()

    def _prune(self):
        """Remove records older than window."""
        cutoff = time.time() - self._window_hours * 3600
        self._records = [r for r in self._records if r["ts"] > cutoff]

    def report(self) -> dict:
        """Generate a summary report for the current window."""
        with self._lock:
            self._prune()
            recs = list(self._records)

        if not recs:
            return {"message": "No data in current window", "total_requests": 0}

        total = len(recs)
        agents = defaultdict(int)
        for r in recs:
            agents[r["routing_agent"] or "unknown"] += 1

        tool_total = sum(r["tool_calls"] for r in recs)
        tool_failures = sum(r["tool_failures"] for r in recs)
        cache_hits = sum(1 for r in recs if r["cache_hit"])
        transfers = sum(1 for r in recs if r["human_transfer"])
        fallbacks = sum(1 for r in recs if r["fallback_triggered"])

        avg_latency = sum(r["total_latency_ms"] for r in recs) / total
        avg_ttft = sum(r["ttft_ms"] for r in recs if r["ttft_ms"] > 0)
        avg_ttft = avg_ttft / max(1, sum(1 for r in recs if r["ttft_ms"] > 0))
        total_input = sum(r["input_tokens"] for r in recs)
        total_output = sum(r["output_tokens"] for r in recs)

        # Bad case distribution
        bad_case_tags: dict[str, int] = defaultdict(int)
        for r in recs:
            for tag in r.get("bad_case_tags", []):
                bad_case_tags[tag] += 1

        return {
            "window_hours": self._window_hours,
            "generated_at": datetime.now().isoformat(),
            "total_requests": total,
            "routing_distribution": dict(agents),
            "avg_latency_ms": round(avg_latency, 1),
            "avg_ttft_ms": round(avg_ttft, 1),
            "tool_call_success_rate": f"{round((1 - tool_failures/max(1, tool_total))*100, 1)}%",
            "total_tool_calls": tool_total,
            "tool_failures": tool_failures,
            "cache_hit_rate": f"{round(cache_hits/max(1, total)*100, 1)}%",
            "human_transfer_rate": f"{round(transfers/max(1, total)*100, 1)}%",
            "fallback_rate": f"{round(fallbacks/max(1, total)*100, 1)}%",
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "bad_case_distribution": dict(bad_case_tags),
        }

    def snapshot_to_disk(self):
        """Write current report to disk."""
        try:
            report = self.report()
            os.makedirs(os.path.dirname(METRICS_FILE), exist_ok=True)
            with open(METRICS_FILE, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


# Singleton
_collector: MetricsCollector = None


def get_collector() -> MetricsCollector:
    global _collector
    if _collector is None:
        _collector = MetricsCollector()
    return _collector
