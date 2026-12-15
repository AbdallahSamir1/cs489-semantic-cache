import pytest
from fastapi.testclient import TestClient

from src.llm import BudgetExceeded, Pricing, ReplayLLM
from src.service.app import create_app

Q = "what is the capital of france"
PARAPHRASE = "what is the capital city of france"  # shares most words, hashing embedder cosine ~0.9
OTHER = "how do I bake sourdough bread at home"


@pytest.fixture
def client(make_engine):
    engine, cfg = make_engine("static", 0.8)
    return TestClient(create_app(cfg, engine)), engine


def test_health(client):
    c, _ = client
    body = c.get("/health").json()
    assert body["status"] == "ok" and body["strategy"]["name"] == "static"


def test_miss_then_exact_then_paraphrase(client):
    c, _ = client
    first = c.post("/ask", json={"query": Q}).json()
    assert first["cache_hit"] is False and first["cost_usd"] > 0 and first["timing_ms"]["llm"] > 0
    again = c.post("/ask", json={"query": Q}).json()
    assert again["cache_hit"] is True and again["score"] == pytest.approx(1.0, abs=1e-3)
    assert again["answer"] == first["answer"] and again["cost_usd"] == 0.0
    assert again["cost_saved_usd"] == pytest.approx(first["cost_usd"])
    para = c.post("/ask", json={"query": PARAPHRASE}).json()
    assert para["cache_hit"] is True and para["matched_query"] == Q


def test_unrelated_query_misses(client):
    c, _ = client
    c.post("/ask", json={"query": Q})
    r = c.post("/ask", json={"query": OTHER}).json()
    assert r["cache_hit"] is False and r["score"] < 0.8


def test_stats(client):
    c, _ = client
    c.post("/ask", json={"query": Q})
    c.post("/ask", json={"query": Q})
    c.post("/ask", json={"query": OTHER})
    s = c.get("/stats").json()
    assert (s["requests"], s["hits"], s["misses"]) == (3, 1, 2)
    assert s["hit_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert s["llm_calls_total"] == 2 and s["cache_size"] == 2
    assert s["saved_usd"] > 0 and s["spent_usd"] > 0
    assert s["latency_ms"]["hit_p50"] is not None and s["latency_ms"]["miss_p95"] is not None


def test_reset(client):
    c, _ = client
    c.post("/ask", json={"query": Q})
    c.post("/reset")
    s = c.get("/stats").json()
    assert s["requests"] == 0 and s["cache_size"] == 0
    assert c.post("/ask", json={"query": Q}).json()["cache_hit"] is False


def test_switch_strategy(client):
    c, _ = client
    c.post("/ask", json={"query": Q})
    assert c.post("/strategy", json={"strategy": "none"}).status_code == 200
    assert c.post("/ask", json={"query": Q}).json()["cache_hit"] is False
    assert c.post("/ask", json={"query": Q}).json()["cache_hit"] is False  # no cache never hits
    assert c.post("/strategy", json={"strategy": "exact"}).status_code == 200
    c.post("/ask", json={"query": Q})
    assert c.post("/ask", json={"query": Q.upper()}).json()["cache_hit"] is True
    assert c.post("/ask", json={"query": PARAPHRASE}).json()["cache_hit"] is False
    assert c.post("/strategy", json={"strategy": "static", "threshold": 0.99}).status_code == 200
    assert c.post("/strategy", json={"strategy": "static", "threshold": 5}).status_code == 422
    assert c.post("/strategy", json={"strategy": "bogus"}).status_code == 422


def test_input_validation(client):
    c, _ = client
    assert c.post("/ask", json={}).status_code == 422
    assert c.post("/ask", json={"query": ""}).status_code == 422
    assert c.post("/ask", json={"query": "   "}).status_code == 422
    assert c.post("/ask", json={"query": "x" * 5000}).status_code == 422


def test_warm_is_free(client):
    c, engine = client
    r = c.post("/warm", json={"items": [{"query": Q, "answer": "Paris", "cost_usd": 0.01}]}).json()
    assert r["stored"] == 1
    hit = c.post("/ask", json={"query": Q}).json()
    assert hit["cache_hit"] is True and hit["answer"] == "Paris" and hit["cost_saved_usd"] == pytest.approx(0.01)
    assert engine.llm.calls == 0


def test_spend_cap_returns_503(make_engine):
    engine, cfg = make_engine("static", 0.8, price=1000.0, cap=0.0001)
    c = TestClient(create_app(cfg, engine))
    assert c.post("/ask", json={"query": Q}).status_code == 200  # first call allowed, then over the cap
    r = c.post("/ask", json={"query": OTHER})
    assert r.status_code == 503 and "cap" in r.json()["detail"]


def test_llm_error_returns_502(make_engine):
    engine, cfg = make_engine()

    def boom(prompt):
        raise RuntimeError("provider down")

    engine.llm._generate = boom
    c = TestClient(create_app(cfg, engine))
    assert c.post("/ask", json={"query": Q}).status_code == 502
    assert c.get("/stats").json()["requests"] == 0  # a failed call is not counted


def test_replay_llm_uses_measured_latency():
    llm = ReplayLLM(Pricing(1, 2), latencies_ms=[250.0], output_tokens=[40], sleep=False)
    r = llm.generate("hello world")
    assert r.latency_ms == 250.0 and r.output_tokens == 40
    assert r.cost_usd == pytest.approx((r.input_tokens * 1 + 40 * 2) / 1e6)
    assert llm.calls == 1 and llm.spent_usd == r.cost_usd


def test_budget_exceeded_raises():
    llm = ReplayLLM(Pricing(1e6, 1e6), sleep=False, max_spend_usd=1.0)
    llm.generate("a")
    with pytest.raises(BudgetExceeded):
        llm.generate("b")
