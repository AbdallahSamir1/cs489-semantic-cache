"""Send a slice of the Quora test stream to a running service and measure it end to end.

By default the slice keeps only duplicate clusters that repeat in the stream (in stream order),
because the head of the raw stream has almost no repeats and no cache could hit.

    python scripts/load_test.py --url http://localhost:8000 --n 400 --workers 1 4 --strategies static:0.85 proposed:0.97

For each (strategy, workers) pair: switch the strategy (this empties the cache), send the
first --n queries of data/quora_test.csv in order, then read /stats.
Writes results/load_test.csv. Client latency is measured here; LLM latency inside the
service is the replay backend's (simulated, see README).
"""
import argparse
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def call(url, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"},
                                 method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 4])
    ap.add_argument("--strategies", nargs="+", default=["static:0.85", "proposed:0.97"])
    ap.add_argument("--out", default=str(ROOT / "results" / "load_test.csv"))
    ap.add_argument("--all-queries", dest="repeats", action="store_false",
                    help="use the raw stream head (few repeats) instead of only repeating clusters")
    args = ap.parse_args()
    test = pd.read_csv(ROOT / "data" / "quora_test.csv")
    if args.repeats:
        # keep only clusters that repeat later in the stream, in stream order, so a cache can actually hit
        repeating = test.loc[test.seen_before == 1, "cluster"].unique()
        rep = test[test.cluster.isin(repeating)]
        keep, size = [], 0
        for c, n in rep.groupby("cluster", sort=False).size().items():  # clusters in order of first appearance
            if size + n > args.n:
                break
            keep.append(c)
            size += n
        test = rep[rep.cluster.isin(keep)]  # all members of those clusters, in stream order
    queries = test.text.tolist()[: args.n]
    print(f"{len(queries)} queries, best possible hit rate {test.seen_before.head(args.n).mean():.3f}", flush=True)
    rows = []
    for spec in args.strategies:
        name, _, thr = spec.partition(":")
        for workers in args.workers:
            payload = {"strategy": name}
            if thr:
                payload["threshold"] = float(thr)
            call(args.url, "/strategy", payload)

            def one(q):
                t0 = time.perf_counter()
                call(args.url, "/ask", {"query": q})
                return (time.perf_counter() - t0) * 1000.0

            t0 = time.perf_counter()
            with ThreadPoolExecutor(workers) as pool:
                lat = np.array(list(pool.map(one, queries)))
            wall = time.perf_counter() - t0
            s = call(args.url, "/stats")
            row = {"strategy": name, "threshold": thr or None, "workers": workers, "n": len(queries),
                   "oracle_hit_rate": round(float(test.seen_before.head(args.n).mean()), 3),
                   "wall_s": round(wall, 1), "throughput_rps": round(len(queries) / wall, 2),
                   "client_p50_ms": round(float(np.percentile(lat, 50)), 1),
                   "client_p95_ms": round(float(np.percentile(lat, 95)), 1),
                   "hit_rate": s["hit_rate"], "llm_calls": s["misses"],
                   "hit_p50_ms": s["latency_ms"]["hit_p50"], "miss_p50_ms": s["latency_ms"]["miss_p50"]}
            rows.append(row)
            print(row, flush=True)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.out, index=False)
    call(args.url, "/strategy", {"strategy": "static", "threshold": 0.85})  # leave the service as it started
    print("saved", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
