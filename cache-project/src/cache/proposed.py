"""Proposed method: threshold calibrated on a validation stream to meet an error target.

A fixed threshold (for example 0.85) is a guess. Here the threshold is chosen from data:
run the cache on a validation stream for a grid of thresholds, and take the LOWEST
threshold whose error among hits is, with 95% confidence (Wilson upper bound), at most
the target. Lowest means the most hits that still respect the error budget.

Optional second check (guard): even above the threshold, refuse the hit when the two
questions contain different numbers. Embeddings treat "top 5" and "top 10" as almost
the same text; this catches that class of wrong hit at almost no cost.

Registered as "proposed". To use it in the service:
    cache: {strategy: proposed, threshold: 0.88, guard: true, plugins: [src.cache.proposed]}
"""
from __future__ import annotations

import math
import re
from typing import Optional

import numpy as np

from .baselines import StaticThreshold
from .interface import LookupResult
from .registry import register_strategy

_NUM = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> frozenset:
    return frozenset(_NUM.findall(text or ""))


def guard_ok(query_text: Optional[str], cached_text: Optional[str]) -> bool:
    """True when the guard has no objection. Missing text means no objection."""
    if query_text is None or cached_text is None:
        return True
    return numbers_in(query_text) == numbers_in(cached_text)


def wilson_upper(errors: int, n: int, z: float = 1.96) -> float:
    """Upper end of the Wilson score interval for an error rate errors/n."""
    if n == 0:
        return 1.0
    p = errors / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return min(1.0, (centre + margin) / denom)


def calibrate_threshold(grid, hits, wrong, target_error: float, z: float = 1.96, min_hits: int = 30):
    """Pick the lowest threshold whose Wilson upper bound on error-among-hits <= target.

    grid, hits, wrong are parallel sequences measured on the validation stream.
    Thresholds with fewer than min_hits hits are skipped (the bound would be meaningless).
    Returns (threshold, info) or (None, info) if no threshold meets the target.
    """
    order = np.argsort(grid)
    for i in order:
        if hits[i] >= min_hits and wilson_upper(int(wrong[i]), int(hits[i]), z) <= target_error:
            return float(grid[i]), {"hits": int(hits[i]), "wrong": int(wrong[i]),
                                    "upper_bound": wilson_upper(int(wrong[i]), int(hits[i]), z)}
    return None, {}


class CalibratedThreshold(StaticThreshold):
    name = "proposed"

    def __init__(self, dim: int, threshold: float, guard: bool = False):
        super().__init__(dim, threshold)
        self.guard = guard

    def lookup(self, query_vector, query_text: Optional[str] = None) -> LookupResult:
        result = super().lookup(query_vector, query_text)
        if result.hit and self.guard and not guard_ok(query_text, result.matched_text):
            return LookupResult(False, result.match_id, result.score)
        return result

    def describe(self) -> dict:
        return {"name": self.name, "threshold": self.threshold, "guard": self.guard}


register_strategy(
    "proposed",
    lambda cfg, dim: CalibratedThreshold(dim, float(cfg.get("threshold", 0.85)), bool(cfg.get("guard", False))),
)
