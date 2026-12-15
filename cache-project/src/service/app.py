"""Web service. Start it with:

    uvicorn src.service.app:create_app --factory --host 0.0.0.0 --port 8000

Settings come from configs/config.yaml (or the file named by $CACHE_CONFIG).
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ..cache.registry import available_strategies
from ..config import load_config
from ..llm import BudgetExceeded
from .engine import CacheEngine


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1)


class StrategyRequest(BaseModel):
    strategy: str
    threshold: Optional[float] = None


class WarmItem(BaseModel):
    query: str = Field(..., min_length=1)
    answer: str
    cost_usd: float = 0.0


class WarmRequest(BaseModel):
    items: List[WarmItem]


def create_app(config: Optional[dict] = None, engine: Optional[CacheEngine] = None) -> FastAPI:
    """config: a full config dict (tests); engine: a ready engine (tests). Both optional."""
    cfg = config or load_config()
    engine = engine or CacheEngine(cfg)
    max_chars = int(cfg["service"].get("max_query_chars", 2000))

    app = FastAPI(title="Semantic cache service")
    app.state.engine = engine

    @app.get("/health")
    def health():
        return {"status": "ok", "strategies": available_strategies(), "strategy": engine.strategy.describe()}

    @app.post("/ask")
    def ask(req: AskRequest):
        query = req.query.strip()
        if not query:
            raise HTTPException(status_code=422, detail="query is empty")
        if len(query) > max_chars:
            raise HTTPException(status_code=422, detail=f"query is longer than {max_chars} characters")
        try:
            return engine.ask(query)
        except BudgetExceeded as exc:
            raise HTTPException(status_code=503, detail=str(exc))
        except Exception as exc:  # LLM provider errors
            raise HTTPException(status_code=502, detail=f"LLM backend error: {exc}")

    @app.get("/stats")
    def stats():
        return engine.stats()

    @app.post("/reset")
    def reset():
        engine.reset()
        return {"status": "reset", "strategy": engine.strategy.describe()}

    @app.post("/strategy")
    def set_strategy(req: StrategyRequest):
        """Switch the cache method live (this also clears the cache and the stats)."""
        try:
            described = engine.set_strategy(req.strategy, req.threshold)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        return {"status": "switched", "strategy": described}

    @app.post("/warm")
    def warm(req: WarmRequest):
        count = engine.warm([item.model_dump() for item in req.items])
        return {"stored": count, "cache_size": len(engine.strategy)}

    return app
