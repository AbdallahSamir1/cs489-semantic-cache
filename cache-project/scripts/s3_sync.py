"""Upload / download the dataset, embeddings and results to the S3 bucket.

    export AWS_PROFILE=...            # or run on EC2 with an instance role
    python scripts/s3_sync.py up   --bucket my-bucket          # data/ -> s3://my-bucket/data/, results/ -> .../results/
    python scripts/s3_sync.py down --bucket my-bucket          # back again (for the EC2 instance)
    python scripts/s3_sync.py ls   --bucket my-bucket

Layout:
    s3://BUCKET/raw/...                     the downloaded Quora parquet (data/raw_quora)
    s3://BUCKET/processed/quora_val.csv, quora_test.csv, quora_meta.json
    s3://BUCKET/embeddings/<model>/<dataset>_<split>.npy, timing.json
    s3://BUCKET/results/results.csv, fig_*.png, logs ...
Credentials are never read from files in this repo: boto3 uses the standard AWS chain
(on EC2: the instance role).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MAP = [  # (local dir, key prefix)
    ("data/raw_quora", "raw"),
    ("data", "processed"),
    ("data/embeddings", "embeddings"),
    ("results", "results"),
]
LOCAL_OF = {prefix: local for local, prefix in MAP}


def local_files(local: Path, prefix: str):
    for p in sorted(local.rglob("*")):
        rel = p.relative_to(local).parts
        if not p.is_file() or p.name == ".gitkeep" or ".cache" in rel:
            continue
        if prefix == "processed" and rel[0] in ("embeddings", "raw_quora"):
            continue
        yield p, f"{prefix}/{p.relative_to(local).as_posix()}"


def main() -> int:
    import boto3

    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["up", "down", "ls"])
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--region", default=None)
    args = ap.parse_args()
    s3 = boto3.client("s3", region_name=args.region)

    if args.action == "up":
        n = 0
        for local, prefix in MAP:
            base = ROOT / local
            if not base.exists():
                continue
            for path, key in local_files(base, prefix):
                s3.upload_file(str(path), args.bucket, key)
                print("uploaded", key)
                n += 1
        print(f"{n} files uploaded")
    elif args.action == "down":
        pag = s3.get_paginator("list_objects_v2")
        n = 0
        for page in pag.paginate(Bucket=args.bucket):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                top, _, rest = key.partition("/")
                if top not in LOCAL_OF or not rest or key.endswith("/"):
                    continue
                dest = ROOT / LOCAL_OF[top] / rest
                dest.parent.mkdir(parents=True, exist_ok=True)
                s3.download_file(args.bucket, key, str(dest))
                print("downloaded", key)
                n += 1
        print(f"{n} files downloaded")
    else:
        pag = s3.get_paginator("list_objects_v2")
        for page in pag.paginate(Bucket=args.bucket):
            for obj in page.get("Contents", []):
                print(f"{obj['Size']:>12,}  {obj['Key']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
