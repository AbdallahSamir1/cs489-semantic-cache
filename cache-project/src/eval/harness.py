"""Replays a query stream through any CacheStrategy and measures it.

Ground truth: a hit is correct when the matched cached query is in the same duplicate
cluster as the incoming query. A miss costs one LLM call and inserts the query.

What is measured and what is simulated (say this in the report):
  measured   embedding time per query, lookup time (perf_counter on this machine)
  simulated  LLM latency (seeded lognormal around median_ms) and LLM cost (token
             estimate x configured price). No real LLM API is called.
"""
from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from ..cache.interface import CacheStrategy
from ..llm import estimate_tokens


@dataclass
class LLMSim:
    median_ms: float = 900.0
    sigma: float = 0.3
    out_tokens: int = 120
    in_price_per_m: float = 0.25   # ASSUMED prices (USD per 1M tokens): replace with a real price list
    out_price_per_m: float = 1.25

    def cost(self, text: str) -> float:
        return (estimate_tokens(text) * self.in_price_per_m + self.out_tokens * self.out_price_per_m) / 1e6


def git_commit() -> str:
    try:
        root = Path(__file__).resolve().parents[2]
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=root, stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "no-git"


def run_stream(
    strategy: CacheStrategy,
    vectors: np.ndarray,
    texts: Sequence[str],
    clusters: Sequence[int],
    llm: LLMSim = LLMSim(),
    embed_ms: float = 0.0,
    seed: int = 0,
) -> dict:
    """Replay the stream. embed_ms is the measured per-query embedding time (0 for no-cache)."""
    rng = np.random.default_rng(seed)
    n = len(texts)
    entry_cluster, entry_cost = {}, {}
    hits = wrong = 0
    llm_calls = 0
    cost = saved = 0.0
    latencies = np.zeros(n)
    lookup_ms = np.zeros(n)
    for i in range(n):
        v = vectors[i]
        t0 = time.perf_counter()
        r = strategy.lookup(v, texts[i])
        look = (time.perf_counter() - t0) * 1000.0
        lookup_ms[i] = look
        if r.hit:
            hits += 1
            if entry_cluster[r.match_id] != clusters[i]:
                wrong += 1
            saved += entry_cost[r.match_id]
            latencies[i] = embed_ms + look
        else:
            c = llm.cost(texts[i])
            llm_calls += 1
            cost += c
            latencies[i] = embed_ms + look + llm.median_ms * float(rng.lognormal(0.0, llm.sigma))
            eid = str(i)
            strategy.insert(eid, v, texts[i], texts[i])
            entry_cluster[eid] = clusters[i]
            entry_cost[eid] = c
    return {
        "n_queries": n,
        "hits": hits,
        "wrong_hits": wrong,
        "hit_rate": hits / n,
        "error_rate": wrong / hits if hits else 0.0,       # wrong answers among cache hits
        "false_hit_rate": wrong / n,                        # wrong answers among all queries
        "p50_ms": float(np.percentile(latencies, 50)),
        "p95_ms": float(np.percentile(latencies, 95)),
        "mean_lookup_ms": float(lookup_ms.mean()),
        "llm_calls": llm_calls,
        "cost_usd": cost,
        "cost_saved_usd": saved,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
    }
