import numpy as np
import pytest

from src.cache import build_strategy
from src.cache.core import unit
from src.cache.proposed import CalibratedThreshold, calibrate_threshold, guard_ok, numbers_in, wilson_upper
from src.eval.harness import LLMSim, run_stream


def test_wilson_upper_known_values():
    assert wilson_upper(0, 0) == 1.0
    assert wilson_upper(0, 100) == pytest.approx(0.0370, abs=1e-3)   # rule of three, roughly
    assert wilson_upper(10, 100) == pytest.approx(0.1744, abs=2e-3)
    assert wilson_upper(5, 10) > 0.5


def test_calibrate_picks_lowest_feasible():
    grid = [0.7, 0.8, 0.9, 0.95]
    hits = [1000, 800, 500, 200]
    wrong = [300, 100, 10, 1]
    thr, info = calibrate_threshold(grid, hits, wrong, target_error=0.05)
    assert thr == 0.9 and info["hits"] == 500
    assert calibrate_threshold(grid, hits, wrong, target_error=0.001)[0] is None


def test_calibrate_skips_thresholds_with_too_few_hits():
    thr, _ = calibrate_threshold([0.9, 0.99], [5, 200], [0, 1], 0.05, min_hits=30)
    assert thr == 0.99


def test_numbers_guard():
    assert numbers_in("top 10 books of 2020") == frozenset({"10", "2020"})
    assert guard_ok("best 5 phones", "best 5 phones 2019".replace(" 2019", ""))
    assert not guard_ok("best 5 phones", "best 10 phones")
    assert guard_ok(None, "best 10 phones")


def test_guard_blocks_hit_only_when_enabled():
    v = unit(np.array([1, 0, 0, 0], dtype=np.float32))
    for guard, expect in ((False, True), (True, False)):
        c = CalibratedThreshold(4, 0.9, guard)
        c.insert("a", v, "r", "best 5 phones")
        assert c.lookup(v, "best 10 phones").hit is expect


def test_registered_in_registry():
    s = build_strategy({"strategy": "proposed", "threshold": 0.93, "guard": True}, 4)
    assert s.describe() == {"name": "proposed", "threshold": 0.93, "guard": True}


def test_harness_counts_hits_and_wrong_hits():
    # stream: A, A' (same cluster, hit, correct), B (different cluster but identical vector, wrong hit)
    vecs = unit(np.array([[1, 0, 0], [1, 0, 0], [1, 0, 0]], dtype=np.float32))
    texts = ["a", "a2", "b"]
    clusters = [1, 1, 2]
    from src.cache import StaticThreshold

    r = run_stream(StaticThreshold(3, 0.9), vecs, texts, clusters, LLMSim(), embed_ms=5.0)
    assert r["hits"] == 2 and r["wrong_hits"] == 1 and r["llm_calls"] == 1
    assert r["error_rate"] == pytest.approx(0.5) and r["false_hit_rate"] == pytest.approx(1 / 3)
    assert r["cost_saved_usd"] == pytest.approx(2 * LLMSim().cost("a"))


def test_harness_no_cache_calls_llm_every_time():
    from src.cache import NoCache

    vecs = unit(np.eye(3, dtype=np.float32))
    r = run_stream(NoCache(), vecs, ["x", "y", "z"], [1, 2, 3], LLMSim())
    assert r["hits"] == 0 and r["llm_calls"] == 3 and r["cost_saved_usd"] == 0
