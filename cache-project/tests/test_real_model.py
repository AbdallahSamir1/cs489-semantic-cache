"""Uses the real all-MiniLM-L6-v2 model (downloads ~90 MB the first time).

    RUN_SLOW=1 pytest tests/test_real_model.py -v

These pin the numbers the live demo relies on, so a model or threshold change
that would break the demo is caught here first.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(not os.environ.get("RUN_SLOW"), reason="set RUN_SLOW=1 to run")


@pytest.fixture(scope="module")
def embedder():
    from src.cache.embedder import SentenceTransformerEmbedder

    return SentenceTransformerEmbedder()


def sim(embedder, a, b):
    va, vb = embedder.encode([a, b])
    return float(va @ vb)


def test_embedding_shape_and_norm(embedder):
    import numpy as np

    out = embedder.encode(["hello", "world"])
    assert out.shape == (2, 384) and out.dtype == np.float32
    assert np.allclose(np.linalg.norm(out, axis=1), 1.0, atol=1e-5)


def test_demo_paraphrase_hits_at_085(embedder):
    assert sim(embedder, "What is the capital of France?", "Which city is the capital of France?") >= 0.85


def test_demo_near_miss_does_not_hit_at_085(embedder):
    assert sim(embedder, "What is the capital of France?", "What is the capital of Germany?") < 0.85


def test_known_failure_case_is_a_false_hit(embedder):
    # Opposite meaning, almost identical words: a plain threshold wrongly accepts it.
    # This is the weakness the proposed method must handle.
    assert sim(embedder, "How do I convert Celsius to Fahrenheit?", "How do I convert Fahrenheit to Celsius?") >= 0.85


def test_end_to_end_demo_sequence(embedder):
    from fastapi.testclient import TestClient

    from src.config import load_config
    from src.llm import Pricing, ReplayLLM
    from src.service.app import create_app
    from src.service.engine import CacheEngine

    cfg = load_config(overrides={"cache": {"strategy": "static", "threshold": 0.85}})
    engine = CacheEngine(cfg, embedder=embedder, llm=ReplayLLM(Pricing(1, 1), sleep=False))
    c = TestClient(create_app(cfg, engine))
    hits = [
        c.post("/ask", json={"query": q}).json()["cache_hit"]
        for q in [
            "What is the capital of France?",
            "What is the capital of France?",
            "Which city is the capital of France?",
            "What is the capital of Germany?",
        ]
    ]
    assert hits == [False, True, True, False]
