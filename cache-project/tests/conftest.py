import pytest

from src.cache.embedder import HashingEmbedder
from src.config import load_config
from src.llm import Pricing, ReplayLLM
from src.service.engine import CacheEngine


@pytest.fixture
def embedder():
    return HashingEmbedder(256)


@pytest.fixture
def make_engine(embedder):
    def _make(strategy="static", threshold=0.85, price=1.0, cap=None):
        cfg = load_config(overrides={"cache": {"strategy": strategy, "threshold": threshold}})
        llm = ReplayLLM(Pricing(price, price), sleep=False, default_output_tokens=100, max_spend_usd=cap)
        return CacheEngine(cfg, embedder=embedder, llm=llm), cfg

    return _make
