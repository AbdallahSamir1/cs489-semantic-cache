import numpy as np
import pytest

from src.cache import ExactMatch, NoCache, StaticThreshold, available_strategies, build_strategy
from src.cache.core import VectorIndex, unit

DIM = 4


def v(*xs):
    return unit(np.array(xs, dtype=np.float32))


def test_index_returns_best_first():
    idx = VectorIndex(DIM)
    idx.add_batch(["a", "b", "c"], np.array([[1, 0, 0, 0], [0, 1, 0, 0], [1, 1, 0, 0]], dtype=np.float32))
    res = idx.search(v(1, 0.1, 0, 0), k=3)
    assert [r[0] for r in res] == ["a", "c", "b"]
    assert res[0][1] > res[1][1] > res[2][1]


def test_index_empty_and_reset():
    idx = VectorIndex(DIM)
    assert idx.search(v(1, 0, 0, 0)) == []
    idx.add("a", v(1, 0, 0, 0))
    assert len(idx) == 1
    idx.reset()
    assert len(idx) == 0 and idx.search(v(1, 0, 0, 0)) == []


def test_index_numpy_fallback_matches_faiss():
    rng = np.random.default_rng(0)
    data = unit(rng.normal(size=(50, 8)).astype(np.float32))
    ids = [f"i{n}" for n in range(50)]
    a, b = VectorIndex(8, use_faiss=True), VectorIndex(8, use_faiss=False)
    a.add_batch(ids, data)
    b.add_batch(ids, data)
    q = unit(rng.normal(size=(8,)).astype(np.float32))
    ra, rb = a.search(q, 5), b.search(q, 5)
    assert [x[0] for x in ra] == [x[0] for x in rb]
    assert np.allclose([x[1] for x in ra], [x[1] for x in rb], atol=1e-5)


def test_index_grows_past_initial_buffer():
    idx = VectorIndex(DIM, use_faiss=False)
    for n in range(1500):
        idx.add(f"i{n}", v(1, n % 7, 0, 1))
    assert len(idx) == 1500
    assert idx.search(v(1, 3, 0, 1), 1)[0][1] > 0.999


def test_index_rejects_wrong_dim():
    with pytest.raises(ValueError):
        VectorIndex(DIM).add("a", np.ones(5, dtype=np.float32))


def test_no_cache_never_hits():
    c = NoCache()
    c.insert("a", v(1, 0, 0, 0), "x", "q")
    assert not c.lookup(v(1, 0, 0, 0), "q").hit
    assert len(c) == 0


def test_exact_match_uses_text():
    c = ExactMatch(DIM)
    c.insert("a", v(1, 0, 0, 0), "answer", "What is the capital of France?")
    assert c.lookup(v(0, 1, 0, 0), "  what is the CAPITAL of France? ").hit
    assert not c.lookup(v(1, 0, 0, 0), "Which city is the capital of France?").hit


def test_exact_match_vector_fallback():
    c = ExactMatch(DIM)
    c.insert("a", v(1, 0, 0, 0), "answer", "q")
    assert c.lookup(v(1, 0, 0, 0)).hit
    assert not c.lookup(v(1, 0.2, 0, 0)).hit


def test_static_threshold_boundaries():
    c = StaticThreshold(DIM, 0.85)
    assert not c.lookup(v(1, 0, 0, 0)).hit  # empty cache
    c.insert("a", v(1, 0, 0, 0), "answer", "q")
    hit = c.lookup(v(1, 0.1, 0, 0))
    assert hit.hit and hit.response == "answer" and hit.matched_text == "q" and hit.match_id == "a"
    miss = c.lookup(v(1, 1, 0, 0))  # cosine ~0.71
    assert not miss.hit and miss.match_id == "a" and 0.7 < miss.score < 0.72 and miss.response is None


def test_threshold_is_inclusive():
    c = StaticThreshold(DIM, 1.0)
    c.insert("a", v(1, 0, 0, 0), "r")
    assert c.lookup(v(1, 0, 0, 0)).hit


def test_static_reset_and_len():
    c = StaticThreshold(DIM)
    c.insert("a", v(1, 0, 0, 0), "r")
    assert len(c) == 1
    c.reset()
    assert len(c) == 0 and not c.lookup(v(1, 0, 0, 0)).hit


def test_static_rejects_bad_threshold():
    with pytest.raises(ValueError):
        StaticThreshold(DIM, 1.5)


def test_registry():
    assert {"none", "exact", "static"} <= set(available_strategies())
    assert isinstance(build_strategy({"strategy": "static", "threshold": 0.9}, DIM), StaticThreshold)
    assert build_strategy({"strategy": "static", "threshold": 0.9}, DIM).describe()["threshold"] == 0.9
    with pytest.raises(ValueError):
        build_strategy({"strategy": "nope"}, DIM)
