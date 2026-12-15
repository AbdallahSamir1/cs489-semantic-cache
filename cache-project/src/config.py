"""Loads configs/config.yaml, fills missing keys with the defaults below."""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Optional

import yaml

DEFAULTS = {
    "embedder": {
        "type": "sentence_transformer",  # or "hashing" (tests only)
        "model": "sentence-transformers/all-MiniLM-L6-v2",
        "device": "cpu",
        "batch_size": 64,
    },
    "cache": {
        "strategy": "static",  # none | exact | static | anything registered by a plugin
        "threshold": 0.85,
        "guard": False,  # used by "proposed" only
        "plugins": [],
    },
    "llm": {
        "backend": "replay",  # replay | anthropic | openai
        "max_spend_usd": None,  # hard cap for real backends; the service stops calling the API above it
        "pricing": {"input_per_million": 0.0, "output_per_million": 0.0},
        "replay": {
            "latency_file": None,
            "default_latency_ms": 900.0,
            "default_output_tokens": 120,
            "sleep": True,
            "seed": 0,
        },
        "anthropic": {"model": "claude-haiku-5-5", "max_tokens": 300},
        "openai": {"model": "gpt-4o-mini", "max_tokens": 300},
    },
    "service": {"host": "0.0.0.0", "port": 8000, "max_query_chars": 2000},
}


def deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path: Optional[str] = None, overrides: Optional[dict] = None) -> dict:
    """Order of precedence: overrides > file (path, or $CACHE_CONFIG, or configs/config.yaml) > DEFAULTS."""
    path = path or os.environ.get("CACHE_CONFIG") or str(Path(__file__).resolve().parents[1] / "configs" / "config.yaml")
    cfg = copy.deepcopy(DEFAULTS)
    if path and Path(path).exists():
        with open(path, "r", encoding="utf-8") as f:
            cfg = deep_merge(cfg, yaml.safe_load(f) or {})
    return deep_merge(cfg, overrides or {})
