"""Run every experiment and write results/results.csv (+ results/calibration_val.csv).

    python scripts/run_experiments.py --models all-MiniLM-L6-v2 bge-small-en-v1.5

Per model:
  1. baselines on the test stream: none, exact, static @ 0.85
  2. static threshold sweep on the test stream (the trade-off curve)
  3. calibration on the VALIDATION stream (grid of thresholds, online simulation)
  4. proposed on the TEST stream for each error target, with and without the number guard
Same seed, same streams => same numbers. Results CSV columns follow the plan's contract,
then a few extra columns (guard, target_error, val_hits, val_wrong).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.cache.baselines import ExactMatch, NoCache, StaticThreshold  # noqa: E402
from src.cache.proposed import CalibratedThreshold, calibrate_threshold  # noqa: E402
from src.eval.harness import LLMSim, run_stream  # noqa: E402

COLUMNS = ["dataset", "embedding_model", "method", "threshold", "n_queries", "hit_rate", "error_rate",
           "false_hit_rate", "p50_ms", "p95_ms", "llm_calls", "cost_usd", "cost_saved_usd", "seed",
           "git_commit", "timestamp", "guard", "target_error", "val_hits", "val_wrong"]

SWEEP = [0.50, 0.60, 0.70, 0.75, 0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98]
GRID = [round(x, 3) for x in list(np.arange(0.60, 0.99, 0.01)) + [0.99, 0.995, 0.998]]
# 1% and 2% were tried first and no threshold met them on validation (see the report); these are the achievable ones
TARGETS = [0.05, 0.10, 0.15, 0.20, 0.30]


def load(data: Path, model: str, split: str, dataset: str):
    df = pd.read_csv(data / f"{dataset}_{split}.csv")
    vecs = np.load(data / "embeddings" / model / f"{dataset}_{split}.npy")
    assert len(df) == len(vecs)
    return df.text.tolist(), df.cluster.to_numpy(), vecs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["all-MiniLM-L6-v2"])
    ap.add_argument("--dataset", default="quora")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    args = ap.parse_args()
    data, out = Path(args.data), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    llm = LLMSim()
    rows, calib_rows = [], []

    def add(model, method, thr, res, **extra):
        rows.append({"dataset": args.dataset, "embedding_model": model, "method": method, "threshold": thr,
                     "seed": args.seed, **{k: res[k] for k in res if k in COLUMNS}, **extra})
        print(f"  {model:20s} {method:16s} thr={thr!s:5s} hit={res['hit_rate']:.3f} err={res['error_rate']:.3f} "
              f"p95={res['p95_ms']:.0f}ms cost=${res['cost_usd']:.2f}", flush=True)

    for model in args.models:
        print("==", model, flush=True)
        embed_ms = json.loads((data / "embeddings" / model / "timing.json").read_text())["single_query_ms"]
        vt, vc, vv = load(data, model, "val", args.dataset)
        tt, tc, tv = load(data, model, "test", args.dataset)
        dim = tv.shape[1]

        add(model, "none", None, run_stream(NoCache(), tv, tt, tc, llm, 0.0, args.seed))
        add(model, "exact", None, run_stream(ExactMatch(dim), tv, tt, tc, llm, 0.0, args.seed))
        for t in sorted(set(SWEEP + [0.85])):
            add(model, "static", t, run_stream(StaticThreshold(dim, t), tv, tt, tc, llm, embed_ms, args.seed))

        # calibration on validation: online simulation per threshold, with and without guard
        val = {}
        for guard in (False, True):
            hits, wrong = [], []
            for t in GRID:
                r = run_stream(CalibratedThreshold(dim, t, guard), vv, vt, vc, llm, embed_ms, args.seed)
                hits.append(r["hits"])
                wrong.append(r["wrong_hits"])
                calib_rows.append({"embedding_model": model, "guard": guard, "threshold": t,
                                   "hits": r["hits"], "wrong_hits": r["wrong_hits"],
                                   "error_rate": r["error_rate"], "hit_rate": r["hit_rate"]})
            val[guard] = (hits, wrong)
        for guard in (False, True):
            for target in TARGETS:
                thr, info = calibrate_threshold(GRID, *val[guard], target)
                if thr is None:
                    print(f"  {model} guard={guard} target={target}: no threshold meets the target on validation", flush=True)
                    continue
                res = run_stream(CalibratedThreshold(dim, thr, guard), tv, tt, tc, llm, embed_ms, args.seed)
                add(model, "proposed+guard" if guard else "proposed", thr, res, guard=guard, target_error=target,
                    val_hits=info["hits"], val_wrong=info["wrong"])
        pd.DataFrame(rows).reindex(columns=COLUMNS).to_csv(out / "results.csv", index=False)
        pd.DataFrame(calib_rows).to_csv(out / "calibration_val.csv", index=False)
    print("saved", out / "results.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
