"""Measure real LLM latency/output size once, so the replay backend can reuse it for free.

    export ANTHROPIC_API_KEY=...       # or OPENAI_API_KEY
    python scripts/measure_llm.py --backend anthropic --n 30 --out data/llm_latency.json

Cost control: the call count is small (default 30, short answers) and the
configured max_spend_usd cap in configs/config.yaml still applies.
Set the real prices in configs/config.yaml first, otherwise the cap cannot work.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import load_config  # noqa: E402
from src.llm import BudgetExceeded, build_llm  # noqa: E402

PROMPTS = [
    "What is the capital of France?",
    "How do I reset my password?",
    "What is the difference between a list and a tuple in Python?",
    "How can I lose weight fast?",
    "Explain what a hash table is.",
    "How long does it take to fly from Cairo to London?",
    "What causes the seasons on Earth?",
    "How do I convert Celsius to Fahrenheit?",
    "What is machine learning?",
    "Give me tips for a job interview.",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["anthropic", "openai"], required=True)
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--out", default="data/llm_latency.json")
    ap.add_argument("--config", default=None)
    args = ap.parse_args()

    cfg = load_config(args.config, {"llm": {"backend": args.backend}})
    if cfg["llm"]["pricing"]["input_per_million"] == 0 and cfg["llm"]["pricing"]["output_per_million"] == 0:
        print("WARNING: pricing in the config is 0, so the spend cap cannot work. Set real prices first.")
    llm = build_llm(cfg["llm"])

    latencies, out_tokens = [], []
    for i in range(args.n):
        try:
            r = llm.generate(PROMPTS[i % len(PROMPTS)])
        except BudgetExceeded as exc:
            print("stopped:", exc)
            break
        latencies.append(round(r.latency_ms, 1))
        out_tokens.append(r.output_tokens)
        print(f"{i + 1}/{args.n}  {r.latency_ms:.0f} ms  {r.output_tokens} tokens")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {"backend": args.backend, "latencies_ms": latencies, "output_tokens": out_tokens, "spent_usd": llm.spent_usd},
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"saved {len(latencies)} measurements to {out}  (spent ${llm.spent_usd:.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
