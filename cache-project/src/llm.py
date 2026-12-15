"""LLM backends.

replay      No API call. Waits (or just reports) a latency sampled from real
            measurements, and prices tokens with the configured price list.
            Use it for the big threshold sweeps and for free demos.
anthropic   Real calls through the Anthropic SDK (needs ANTHROPIC_API_KEY).
openai      Real calls through the OpenAI SDK (needs OPENAI_API_KEY).

Every backend counts what it spends and refuses to go over max_spend_usd.
"""
from __future__ import annotations

import json
import math
import random
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


def estimate_tokens(text: str) -> int:
    """Rough count (about 1.3 tokens per word) for the replay backend."""
    return max(1, int(math.ceil(len(text.split()) * 1.3)))


@dataclass
class Pricing:
    input_per_million: float = 0.0
    output_per_million: float = 0.0

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.input_per_million + output_tokens * self.output_per_million) / 1_000_000


@dataclass
class LLMResponse:
    text: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    cost_usd: float


class BudgetExceeded(RuntimeError):
    pass


class LLMBackend(ABC):
    name = "base"

    def __init__(self, pricing: Pricing, max_spend_usd: Optional[float] = None):
        self.pricing = pricing
        self.max_spend_usd = max_spend_usd
        self.spent_usd = 0.0
        self.calls = 0
        self._lock = threading.Lock()

    def generate(self, prompt: str) -> LLMResponse:
        with self._lock:
            if self.max_spend_usd is not None and self.spent_usd >= self.max_spend_usd:
                raise BudgetExceeded(
                    f"spent ${self.spent_usd:.4f} of the ${self.max_spend_usd:.2f} cap; no more LLM calls"
                )
        response = self._generate(prompt)
        with self._lock:
            self.spent_usd += response.cost_usd
            self.calls += 1
        return response

    @abstractmethod
    def _generate(self, prompt: str) -> LLMResponse:
        ...


class ReplayLLM(LLMBackend):
    name = "replay"

    def __init__(
        self,
        pricing: Pricing,
        latencies_ms: Optional[List[float]] = None,
        output_tokens: Optional[List[int]] = None,
        default_latency_ms: float = 900.0,
        default_output_tokens: int = 120,
        sleep: bool = True,
        seed: int = 0,
        max_spend_usd: Optional[float] = None,
    ):
        super().__init__(pricing, max_spend_usd)
        self.latencies_ms = list(latencies_ms or [])
        self.output_tokens = list(output_tokens or [])
        self.default_latency_ms = default_latency_ms
        self.default_output_tokens = default_output_tokens
        self.sleep = sleep
        self._rng = random.Random(seed)

    @classmethod
    def from_file(cls, path: str, pricing: Pricing, **kwargs) -> "ReplayLLM":
        """Read the file written by scripts/measure_llm.py."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            pricing,
            latencies_ms=data.get("latencies_ms"),
            output_tokens=data.get("output_tokens"),
            **kwargs,
        )

    def _generate(self, prompt: str) -> LLMResponse:
        with self._lock:
            latency = self._rng.choice(self.latencies_ms) if self.latencies_ms else self.default_latency_ms
            out_tokens = self._rng.choice(self.output_tokens) if self.output_tokens else self.default_output_tokens
        if self.sleep:
            time.sleep(latency / 1000.0)
        in_tokens = estimate_tokens(prompt)
        return LLMResponse(
            text=f"[replayed answer] {prompt}",
            latency_ms=float(latency),
            input_tokens=in_tokens,
            output_tokens=int(out_tokens),
            cost_usd=self.pricing.cost(in_tokens, int(out_tokens)),
        )


class AnthropicLLM(LLMBackend):
    name = "anthropic"

    def __init__(self, pricing: Pricing, model: str, max_tokens: int = 300, max_spend_usd: Optional[float] = None):
        super().__init__(pricing, max_spend_usd)
        import anthropic  # imported here so the package is optional

        self._client = anthropic.Anthropic()
        self.model = model
        self.max_tokens = max_tokens

    def _generate(self, prompt: str) -> LLMResponse:
        start = time.perf_counter()
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        latency = (time.perf_counter() - start) * 1000.0
        text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
        i, o = msg.usage.input_tokens, msg.usage.output_tokens
        return LLMResponse(text, latency, i, o, self.pricing.cost(i, o))


class OpenAILLM(LLMBackend):
    name = "openai"

    def __init__(self, pricing: Pricing, model: str, max_tokens: int = 300, max_spend_usd: Optional[float] = None):
        super().__init__(pricing, max_spend_usd)
        import openai  # imported here so the package is optional

        self._client = openai.OpenAI()
        self.model = model
        self.max_tokens = max_tokens

    def _generate(self, prompt: str) -> LLMResponse:
        start = time.perf_counter()
        resp = self._client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        latency = (time.perf_counter() - start) * 1000.0
        i, o = resp.usage.prompt_tokens, resp.usage.completion_tokens
        return LLMResponse(resp.choices[0].message.content or "", latency, i, o, self.pricing.cost(i, o))


def build_llm(cfg: dict) -> LLMBackend:
    """cfg is the llm section of the config."""
    pricing = Pricing(**cfg.get("pricing", {}))
    cap = cfg.get("max_spend_usd")
    backend = cfg.get("backend", "replay")
    if backend == "replay":
        rc = dict(cfg.get("replay", {}))
        path = rc.pop("latency_file", None)
        if path and Path(path).exists():
            return ReplayLLM.from_file(path, pricing, max_spend_usd=cap, **rc)
        return ReplayLLM(pricing, max_spend_usd=cap, **rc)
    if backend == "anthropic":
        ac = cfg.get("anthropic", {})
        return AnthropicLLM(pricing, ac.get("model", "claude-haiku-5-5"), int(ac.get("max_tokens", 300)), cap)
    if backend == "openai":
        oc = cfg.get("openai", {})
        return OpenAILLM(pricing, oc.get("model", "gpt-4o-mini"), int(oc.get("max_tokens", 300)), cap)
    raise ValueError(f"unknown llm backend '{backend}' (use replay, anthropic or openai)")
