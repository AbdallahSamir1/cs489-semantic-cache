"""Vector index used by the semantic cache methods.

Exact (brute force) cosine search. FAISS is used when installed; a NumPy
fallback gives identical results so tests run anywhere.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

import numpy as np

try:  # pragma: no cover - depends on the machine
    import faiss  # type: ignore
except ImportError:  # pragma: no cover
    faiss = None


def unit(vectors: np.ndarray) -> np.ndarray:
    """Return float32 vectors with L2 norm 1 (zero vectors stay zero)."""
    v = np.asarray(vectors, dtype=np.float32)
    norm = np.linalg.norm(v, axis=-1, keepdims=True)
    norm[norm == 0] = 1.0
    return v / norm


class VectorIndex:
    """Stores unit vectors under string ids and returns the top-k by cosine."""

    def __init__(self, dim: int, use_faiss: bool = True):
        self.dim = int(dim)
        self.use_faiss = bool(use_faiss and faiss is not None)
        self._ids: List[str] = []
        self._init_storage()

    def _init_storage(self) -> None:
        self._ids = []
        if self.use_faiss:
            self._index = faiss.IndexFlatIP(self.dim)
        else:
            self._mat = np.zeros((1024, self.dim), dtype=np.float32)

    def __len__(self) -> int:
        return len(self._ids)

    def reset(self) -> None:
        self._init_storage()

    def add(self, id: str, vector: np.ndarray) -> None:
        self.add_batch([id], np.atleast_2d(vector))

    def add_batch(self, ids: Sequence[str], vectors: np.ndarray) -> None:
        vecs = unit(np.atleast_2d(vectors))
        if vecs.shape[1] != self.dim:
            raise ValueError(f"expected vectors of dim {self.dim}, got {vecs.shape[1]}")
        if len(ids) != len(vecs):
            raise ValueError("ids and vectors must have the same length")
        start = len(self._ids)
        if self.use_faiss:
            self._index.add(vecs)
        else:
            need = start + len(vecs)
            if need > len(self._mat):
                grown = np.zeros((max(need, 2 * len(self._mat)), self.dim), dtype=np.float32)
                grown[:start] = self._mat[:start]
                self._mat = grown
            self._mat[start:need] = vecs
        self._ids.extend(ids)

    def search(self, vector: np.ndarray, k: int = 1) -> List[Tuple[str, float]]:
        """Top-k (id, cosine) pairs, best first. Empty list if the index is empty."""
        n = len(self._ids)
        if n == 0:
            return []
        q = unit(np.atleast_2d(vector))
        if q.shape[1] != self.dim:
            raise ValueError(f"expected a vector of dim {self.dim}, got {q.shape[1]}")
        k = max(1, min(int(k), n))
        if self.use_faiss:
            scores, idx = self._index.search(q, k)
            pairs = zip(idx[0], scores[0])
        else:
            sims = self._mat[:n] @ q[0]
            top = np.argpartition(-sims, k - 1)[:k] if k < n else np.arange(n)
            top = top[np.argsort(-sims[top])]
            pairs = ((i, sims[i]) for i in top)
        return [(self._ids[int(i)], float(np.clip(s, -1.0, 1.0))) for i, s in pairs if i >= 0]
