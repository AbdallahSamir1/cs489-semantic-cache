"""The three baselines: no cache, exact-match cache, semantic cache with a fixed threshold."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np

from .core import VectorIndex
from .interface import CacheStrategy, LookupResult


@dataclass
class _Entry:
    response: str
    text: Optional[str]


class NoCache(CacheStrategy):
    """Every request goes to the LLM. Reference point for cost and latency."""

    name = "none"

    def lookup(self, query_vector, query_text=None) -> LookupResult:
        return LookupResult(hit=False)

    def insert(self, id, vector, response, text=None) -> None:
        return None

    def reset(self) -> None:
        return None

    def __len__(self) -> int:
        return 0


def normalise_text(text: str) -> str:
    """The only change exact match tolerates: case, outer spaces, repeated spaces."""
    return re.sub(r"\s+", " ", text.strip().lower())


class ExactMatch(CacheStrategy):
    """Hit only when the text is identical after trivial normalisation.

    Pass query_text to lookup() (the service and the harness do). Without it
    the method falls back to comparing vectors and accepts cosine >= 0.9999.
    """

    name = "exact"

    def __init__(self, dim: int):
        self.dim = dim
        self._by_text: Dict[str, str] = {}
        self._entries: Dict[str, _Entry] = {}
        self._index = VectorIndex(dim)

    def lookup(self, query_vector, query_text: Optional[str] = None) -> LookupResult:
        if query_text is not None:
            mid = self._by_text.get(normalise_text(query_text))
            if mid is not None:
                e = self._entries[mid]
                return LookupResult(True, mid, 1.0, e.response, e.text)
            return LookupResult(False)
        best = self._index.search(query_vector, 1)
        if best and best[0][1] >= 0.9999:
            mid, score = best[0]
            e = self._entries[mid]
            return LookupResult(True, mid, score, e.response, e.text)
        return LookupResult(False)

    def insert(self, id, vector, response, text=None) -> None:
        self._entries[id] = _Entry(response, text)
        self._index.add(id, vector)
        if text is not None:
            self._by_text.setdefault(normalise_text(text), id)

    def reset(self) -> None:
        self._by_text.clear()
        self._entries.clear()
        self._index.reset()

    def __len__(self) -> int:
        return len(self._entries)


class StaticThreshold(CacheStrategy):
    """Semantic cache: nearest stored question, hit when cosine >= threshold.

    Subclass this to build the proposed method: search(k) gives the top
    candidates, and lookup() can add a second check before returning a hit.
    """

    name = "static"

    def __init__(self, dim: int, threshold: float = 0.85):
        if not -1.0 <= threshold <= 1.0:
            raise ValueError("threshold must be between -1 and 1")
        self.dim = dim
        self.threshold = float(threshold)
        self._index = VectorIndex(dim)
        self._entries: Dict[str, _Entry] = {}

    def search(self, query_vector: np.ndarray, k: int = 1):
        """Top-k (id, cosine) from the index. Exposed for subclasses and the harness."""
        return self._index.search(query_vector, k)

    def entry(self, id: str) -> _Entry:
        return self._entries[id]

    def lookup(self, query_vector, query_text: Optional[str] = None) -> LookupResult:
        best = self._index.search(query_vector, 1)
        if not best:
            return LookupResult(hit=False)
        mid, score = best[0]
        if score >= self.threshold:
            e = self._entries[mid]
            return LookupResult(True, mid, score, e.response, e.text)
        return LookupResult(False, mid, score)

    def insert(self, id, vector, response, text=None) -> None:
        self._entries[id] = _Entry(response, text)
        self._index.add(id, vector)

    def reset(self) -> None:
        self._entries.clear()
        self._index.reset()

    def __len__(self) -> int:
        return len(self._entries)

    def describe(self) -> dict:
        return {"name": self.name, "threshold": self.threshold}
