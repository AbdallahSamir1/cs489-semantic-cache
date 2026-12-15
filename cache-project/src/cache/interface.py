"""The contract every cache method (baselines and the proposed method) follows.

The evaluation harness (src/eval) and the web service (src/service) only use
this interface, so any new method plugs in without changing either of them.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class LookupResult:
    """What lookup() returns.

    hit          True if the cache decided to answer from a stored entry.
    match_id     Id of the nearest stored entry. On a miss it still names the
                 nearest entry (when there is one), so a harness can read the
                 score of every query once and sweep thresholds offline.
    score        Cosine similarity to that entry, in [-1, 1]. 0.0 when empty.
    response     The stored answer, only when hit is True.
    matched_text The stored question, only when hit is True (None if it was
                 inserted without text).
    """

    hit: bool
    match_id: Optional[str] = None
    score: float = 0.0
    response: Optional[str] = None
    matched_text: Optional[str] = None


class CacheStrategy(ABC):
    """Base class. Vectors are float32, L2 normalised, so a dot product is the
    cosine similarity. query_text is optional and used only by methods that
    need the raw text (exact match, or a second verification step)."""

    name: str = "base"

    @abstractmethod
    def lookup(self, query_vector: np.ndarray, query_text: Optional[str] = None) -> LookupResult:
        ...

    @abstractmethod
    def insert(
        self,
        id: str,
        vector: np.ndarray,
        response: str,
        text: Optional[str] = None,
    ) -> None:
        ...

    @abstractmethod
    def reset(self) -> None:
        """Remove every stored entry."""

    @abstractmethod
    def __len__(self) -> int:
        ...

    def describe(self) -> dict:
        """Settings to log next to every result (name, threshold, ...)."""
        return {"name": self.name}
