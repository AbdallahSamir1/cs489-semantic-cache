"""Builds a cache method from its name, and lets new methods register themselves.

To add the proposed method without touching this file:

    # src/cache/proposed.py
    from .registry import register_strategy
    from .baselines import StaticThreshold

    class Proposed(StaticThreshold):
        name = "proposed"
        ...

    register_strategy("proposed", lambda cfg, dim: Proposed(dim, cfg.get("threshold", 0.85)))

Then list the module in configs/config.yaml under cache.plugins
(for example "src.cache.proposed"); the service imports it at startup.
"""
from __future__ import annotations

import importlib
from typing import Callable, Dict

from .baselines import ExactMatch, NoCache, StaticThreshold
from .interface import CacheStrategy

Factory = Callable[[dict, int], CacheStrategy]

_FACTORIES: Dict[str, Factory] = {
    "none": lambda cfg, dim: NoCache(),
    "exact": lambda cfg, dim: ExactMatch(dim),
    "static": lambda cfg, dim: StaticThreshold(dim, float(cfg.get("threshold", 0.85))),
}


def register_strategy(name: str, factory: Factory) -> None:
    _FACTORIES[name] = factory


def available_strategies() -> list:
    return sorted(_FACTORIES)


def load_plugins(modules) -> None:
    for module in modules or []:
        importlib.import_module(module)


def build_strategy(cfg: dict, dim: int) -> CacheStrategy:
    """cfg is the cache section of the config: {"strategy": "static", "threshold": 0.85, ...}."""
    name = cfg.get("strategy", "static")
    if name not in _FACTORIES:
        raise ValueError(f"unknown strategy '{name}'. Available: {', '.join(available_strategies())}")
    return _FACTORIES[name](cfg, dim)
