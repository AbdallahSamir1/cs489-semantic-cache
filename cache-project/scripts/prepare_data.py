"""Build the Quora query streams (validation + test) used by every experiment.

    python scripts/prepare_data.py --val 10000 --test 20000 --seed 42

Source: sentence-transformers/quora-duplicates (pair-class), 404,290 labelled pairs.
Ground truth: two questions are "the same" when they are in the same duplicate
cluster. Clusters are the connected components of the label==1 edges (union-find),
so duplicates that are linked through a third question count as duplicates.

Stream design (all choices are logged in data/quora_meta.json):
  * validation and test streams use disjoint questions (split by cluster hash)
  * questions come from sampled pairs, both questions of a pair are added, so
    hard "similar but not duplicate" pairs (label 0) appear as near-miss traps
  * --dup-frac of the sampled pairs are duplicate pairs (label 1)
  * the stream is shuffled; the first question seen of a cluster is a forced miss
Output per split (data/quora_<split>.csv): id, text, cluster, seen_before
  seen_before = 1 if an earlier query in the stream belongs to the same cluster
  (the best any cache could do is hit exactly those queries).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def download(cache_dir: Path) -> pd.DataFrame:
    from huggingface_hub import hf_hub_download

    p = hf_hub_download(
        "sentence-transformers/quora-duplicates",
        "pair-class/train-00000-of-00001.parquet",
        repo_type="dataset",
        local_dir=str(cache_dir),
    )
    return pd.read_parquet(p)


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def split_of(cluster_root: int, seed: int) -> int:
    """0 = validation, 1 = test, stable across runs."""
    h = hashlib.md5(f"{seed}:{cluster_root}".encode()).digest()[0]
    return h % 2


def build_stream(rows, qtext, cluster, n_queries, dup_frac, rng):
    dup = rows[rows.label == 1]
    non = rows[rows.label == 0]
    n_pairs = n_queries // 2
    n_dup = int(n_pairs * dup_frac)
    pick = pd.concat(
        [dup.sample(min(n_dup, len(dup)), random_state=int(rng.integers(1 << 31))),
         non.sample(min(n_pairs - n_dup, len(non)), random_state=int(rng.integers(1 << 31)))]
    )
    qids = []
    seen = set()
    for a, b in zip(pick.q1, pick.q2):  # a question appearing twice is kept once
        for q in (a, b):
            if q not in seen:
                seen.add(q)
                qids.append(q)
    rng.shuffle(qids)
    first_seen = set()
    out = []
    for i, q in enumerate(qids):
        c = int(cluster[q])
        out.append((i, qtext[q], c, int(c in first_seen)))
        first_seen.add(c)
    return pd.DataFrame(out, columns=["id", "text", "cluster", "seen_before"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--val", type=int, default=10000)
    ap.add_argument("--test", type=int, default=20000)
    ap.add_argument("--dup-frac", type=float, default=0.4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "data"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    df = download(out / "raw_quora")
    texts = pd.unique(pd.concat([df.sentence1, df.sentence2], ignore_index=True))
    index = {t: i for i, t in enumerate(texts)}
    q1 = df.sentence1.map(index).to_numpy()
    q2 = df.sentence2.map(index).to_numpy()
    label = df.label.to_numpy()
    print(f"{len(df):,} pairs, {len(texts):,} unique questions")

    uf = UnionFind(len(texts))
    for a, b in zip(q1[label == 1], q2[label == 1]):
        uf.union(int(a), int(b))
    cluster = np.array([uf.find(i) for i in range(len(texts))])
    sizes = pd.Series(cluster).value_counts()
    print(f"{len(sizes):,} clusters, {int((sizes > 1).sum()):,} with >=2 questions, largest {int(sizes.max())}")

    qsplit = np.array([split_of(int(c), args.seed) for c in cluster])
    rows = pd.DataFrame({"q1": q1, "q2": q2, "label": label})
    meta = {"seed": args.seed, "dup_frac": args.dup_frac, "source": "sentence-transformers/quora-duplicates",
            "n_pairs": int(len(df)), "n_questions": int(len(texts)), "splits": {}}
    rng = np.random.default_rng(args.seed)
    for name, sid, n in (("val", 0, args.val), ("test", 1, args.test)):
        keep = rows[(qsplit[rows.q1] == sid) & (qsplit[rows.q2] == sid)]
        stream = build_stream(keep, texts, cluster, n, args.dup_frac, rng)
        stream.to_csv(out / f"quora_{name}.csv", index=False)
        meta["splits"][name] = {
            "n_queries": int(len(stream)),
            "oracle_hit_rate": round(float(stream.seen_before.mean()), 4),
            "n_clusters": int(stream.cluster.nunique()),
        }
        print(name, meta["splits"][name])
    a = set(pd.read_csv(out / "quora_val.csv").text)
    b = set(pd.read_csv(out / "quora_test.csv").text)
    assert not (a & b), "validation and test share questions"
    (out / "quora_meta.json").write_text(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
