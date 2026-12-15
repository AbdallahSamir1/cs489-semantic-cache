"""Turns text into unit vectors."""
from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from typing import List

import numpy as np

from .core import unit


class Embedder(ABC):
    dim: int

    @abstractmethod
    def encode(self, texts: List[str]) -> np.ndarray:
        """Return an array of shape (len(texts), dim), float32, L2 normalised."""


class SentenceTransformerEmbedder(Embedder):
    """Real embeddings. Downloads the model from Hugging Face on first use."""

    def __init__(self, model: str = "sentence-transformers/all-MiniLM-L6-v2", device: str = "cpu", batch_size: int = 64):
        from sentence_transformers import SentenceTransformer  # imported here: heavy

        self.model_name = model
        self.batch_size = batch_size
        self._model = SentenceTransformer(model, device=device)
        getter = getattr(self._model, "get_embedding_dimension", None) or self._model.get_sentence_embedding_dimension
        self.dim = int(getter())

    def encode(self, texts: List[str]) -> np.ndarray:
        vecs = self._model.encode(
            list(texts),
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return unit(vecs)


class HashingEmbedder(Embedder):
    """Bag-of-words hashing. No download, deterministic. Only for tests and
    for running the service without a model; it does not understand meaning,
    only shared words."""

    def __init__(self, dim: int = 512):
        self.dim = dim

    def encode(self, texts: List[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                digest = hashlib.md5(word.encode("utf-8")).digest()
                col = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                out[row, col] += sign
        return unit(out)


def build_embedder(cfg: dict) -> Embedder:
    kind = cfg.get("type", "sentence_transformer")
    if kind == "hashing":
        return HashingEmbedder(int(cfg.get("dim", 512)))
    if kind == "sentence_transformer":
        return SentenceTransformerEmbedder(
            cfg.get("model", "sentence-transformers/all-MiniLM-L6-v2"),
            cfg.get("device", "cpu"),
            int(cfg.get("batch_size", 64)),
        )
    raise ValueError(f"unknown embedder type '{kind}' (use sentence_transformer or hashing)")
