"""Prometheus metrics, exposed by the API at /metrics.

Scrape them with Prometheus and graph them in Grafana, or just `curl localhost:8000/metrics`.
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

STAGE_SECONDS = Histogram(
    "reel2map_stage_seconds",
    "Time spent in each pipeline stage",
    ["stage"],
    buckets=(0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300),
)
JOBS = Counter("reel2map_jobs_total", "Finished jobs by outcome", ["status"])
JOBS_IN_PROGRESS = Gauge("reel2map_jobs_in_progress", "Jobs queued or running")
PLACES = Counter("reel2map_places_extracted_total", "Places extracted from posts")
PLACES_NEED_REVIEW = Counter(
    "reel2map_places_need_review_total", "Places whose map match looked suspicious"
)
CACHE_HITS = Counter("reel2map_cache_hits_total", "Results served from the cache")
LLM_TOKENS = Counter("reel2map_llm_tokens_total", "LLM tokens used", ["backend", "direction"])
LLM_COST = Counter("reel2map_llm_cost_usd_total", "LLM cost reported by the backend", ["backend"])


def record_result(result) -> None:
    PLACES.inc(len(result.places))
    PLACES_NEED_REVIEW.inc(sum(p.needs_review for p in result.places))
    usage = result.usage
    if usage:
        LLM_TOKENS.labels(usage.backend, "input").inc(usage.input_tokens)
        LLM_TOKENS.labels(usage.backend, "output").inc(usage.output_tokens)
        if usage.cost_usd:
            LLM_COST.labels(usage.backend).inc(usage.cost_usd)
