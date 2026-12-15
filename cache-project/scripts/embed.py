"""Embed each stream with a model. Saves float32, L2-normalised arrays.

    python scripts/embed.py --models sentence-transformers/all-MiniLM-L6-v2 BAAI/bge-small-en-v1.5

Output: data/embeddings/<model-name>/<dataset>_<split>.npy  (the data contract in the plan;
the S3 layout is the same: s3://BUCKET/embeddings/<model-name>/<dataset>_<split>.npy)
Also writes data/embeddings/<model-name>/timing.json with ms per query (for the latency tables).
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.cache.embedder import SentenceTransformerEmbedder  # noqa: E402


def short(model: str) -> str:
    return model.split("/")[-1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["sentence-transformers/all-MiniLM-L6-v2"])
    ap.add_argument("--dataset", default="quora")
    ap.add_argument("--splits", nargs="+", default=["val", "test"])
    ap.add_argument("--data", default=str(ROOT / "data"))
    args = ap.parse_args()
    data = Path(args.data)

    for model in args.models:
        emb = SentenceTransformerEmbedder(model, batch_size=128)
        out = data / "embeddings" / short(model)
        out.mkdir(parents=True, exist_ok=True)
        timing = {}
        for split in args.splits:
            texts = pd.read_csv(data / f"{args.dataset}_{split}.csv").text.tolist()
            t0 = time.perf_counter()
            vecs = emb.encode(texts)
            sec = time.perf_counter() - t0
            np.save(out / f"{args.dataset}_{split}.npy", vecs.astype(np.float32))
            timing[split] = {"n": len(texts), "total_s": round(sec, 1), "ms_per_query_batched": round(1000 * sec / len(texts), 2)}
            print(short(model), split, vecs.shape, timing[split])
        # single-query latency, what the live service pays per request
        sample = texts[:100]
        t0 = time.perf_counter()
        for t in sample:
            emb.encode([t])
        timing["single_query_ms"] = round(1000 * (time.perf_counter() - t0) / len(sample), 2)
        timing["dim"] = emb.dim
        (out / "timing.json").write_text(json.dumps(timing, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
