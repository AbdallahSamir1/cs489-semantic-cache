"""The request flow: embed -> look up -> (miss) ask the LLM -> store."""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Deque, Dict, List, Optional

import numpy as np

from ..cache import build_strategy
from ..cache.embedder import Embedder, build_embedder
from ..cache.registry import load_plugins
from ..llm import LLMBackend, build_llm


def _pct(values: Deque[float], q: float) -> Optional[float]:
    return round(float(np.percentile(list(values), q)), 2) if values else None


class CacheEngine:
    def __init__(self, cfg: dict, embedder: Optional[Embedder] = None, llm: Optional[LLMBackend] = None):
        self.cfg = cfg
        load_plugins(cfg["cache"].get("plugins"))
        self.embedder = embedder or build_embedder(cfg["embedder"])
        self.llm = llm or build_llm(cfg["llm"])
        self._lock = threading.Lock()
        self._counter = 0
        self.strategy = build_strategy(cfg["cache"], self.embedder.dim)
        self._reset_stats()

    # ---- state -------------------------------------------------------
    def _reset_stats(self) -> None:
        self._entry_cost: Dict[str, float] = {}
        self.requests = 0
        self.hits = 0
        self.saved_usd = 0.0
        self.spent_usd = 0.0
        self._hit_ms: Deque[float] = deque(maxlen=10000)
        self._miss_ms: Deque[float] = deque(maxlen=10000)

    def reset(self) -> None:
        with self._lock:
            self.strategy.reset()
            self._counter = 0
            self._reset_stats()

    def set_strategy(self, name: str, threshold: Optional[float] = None) -> dict:
        cache_cfg = dict(self.cfg["cache"])
        cache_cfg["strategy"] = name
        if threshold is not None:
            cache_cfg["threshold"] = threshold
        new = build_strategy(cache_cfg, self.embedder.dim)  # raises ValueError on a bad name or threshold
        with self._lock:
            self.cfg["cache"] = cache_cfg
            self.strategy = new
            self._counter = 0
            self._reset_stats()
        return new.describe()

    def _next_id(self) -> str:
        self._counter += 1
        return f"q{self._counter}"

    # ---- main flow ---------------------------------------------------
    def ask(self, query: str) -> dict:
        t0 = time.perf_counter()
        vec = self.embedder.encode([query])[0]
        t1 = time.perf_counter()
        with self._lock:
            result = self.strategy.lookup(vec, query)
        t2 = time.perf_counter()

        if result.hit:
            with self._lock:
                saved = self._entry_cost.get(result.match_id, 0.0)
                self.requests += 1
                self.hits += 1
                self.saved_usd += saved
                total_ms = (time.perf_counter() - t0) * 1000.0
                self._hit_ms.append(total_ms)
            return {
                "answer": result.response,
                "cache_hit": True,
                "score": round(result.score, 4),
                "matched_query": result.matched_text,
                "strategy": self.strategy.describe(),
                "timing_ms": {
                    "embed": round((t1 - t0) * 1000, 2),
                    "lookup": round((t2 - t1) * 1000, 2),
                    "llm": 0.0,
                    "total": round(total_ms, 2),
                },
                "cost_usd": 0.0,
                "cost_saved_usd": round(saved, 8),
            }

        llm_response = self.llm.generate(query)  # may raise BudgetExceeded
        with self._lock:
            entry_id = self._next_id()
            self.strategy.insert(entry_id, vec, llm_response.text, query)
            self._entry_cost[entry_id] = llm_response.cost_usd
            self.requests += 1
            self.spent_usd += llm_response.cost_usd
            total_ms = (time.perf_counter() - t0) * 1000.0
            self._miss_ms.append(total_ms)
        return {
            "answer": llm_response.text,
            "cache_hit": False,
            "score": round(result.score, 4),
            "matched_query": None,
            "strategy": self.strategy.describe(),
            "timing_ms": {
                "embed": round((t1 - t0) * 1000, 2),
                "lookup": round((t2 - t1) * 1000, 2),
                "llm": round(llm_response.latency_ms, 2),
                "total": round(total_ms, 2),
            },
            "cost_usd": round(llm_response.cost_usd, 8),
            "cost_saved_usd": 0.0,
        }

    def warm(self, items: List[dict]) -> int:
        """Store known question/answer pairs without calling the LLM (free, for demos)."""
        queries = [i["query"] for i in items]
        vecs = self.embedder.encode(queries)
        with self._lock:
            for item, vec in zip(items, vecs):
                entry_id = self._next_id()
                self.strategy.insert(entry_id, vec, item["answer"], item["query"])
                self._entry_cost[entry_id] = float(item.get("cost_usd", 0.0))
        return len(items)

    def stats(self) -> dict:
        with self._lock:
            misses = self.requests - self.hits
            return {
                "strategy": self.strategy.describe(),
                "cache_size": len(self.strategy),
                "requests": self.requests,
                "hits": self.hits,
                "misses": misses,
                "hit_rate": round(self.hits / self.requests, 4) if self.requests else 0.0,
                "llm_backend": self.llm.name,
                "llm_calls_total": self.llm.calls,
                "spent_usd": round(self.spent_usd, 8),
                "saved_usd": round(self.saved_usd, 8),
                "llm_spend_cap_usd": self.llm.max_spend_usd,
                "latency_ms": {
                    "hit_p50": _pct(self._hit_ms, 50),
                    "hit_p95": _pct(self._hit_ms, 95),
                    "miss_p50": _pct(self._miss_ms, 50),
                    "miss_p95": _pct(self._miss_ms, 95),
                },
            }
