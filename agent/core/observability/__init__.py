"""
Observability module — trace middleware, bad-case tagging, metrics.

Non-invasive: all logic wraps around existing flow via middleware/decorators.
Toggle: ENABLE_OBSERVABILITY=true in .env
"""
from .trace_middleware import TraceMiddleware
from .bad_case_tagger import BadCaseTagger
from .metrics import MetricsCollector

__all__ = ["TraceMiddleware", "BadCaseTagger", "MetricsCollector"]
