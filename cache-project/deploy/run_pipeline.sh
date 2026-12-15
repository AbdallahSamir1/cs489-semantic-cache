#!/bin/bash
# Full pipeline ON the EC2 instance. Every step's output goes to results/logs/.
set -eo pipefail
cd ~/cache-project
PY=~/venv/bin/python
BUCKET=cs489-semcache-lydia-2026-use1
mkdir -p results/logs
L=results/logs
TOK=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
md() { curl -s -H "X-aws-ec2-metadata-token: $TOK" http://169.254.169.254/latest/meta-data/$1; }
{
  echo "date_utc: $(date -u +%FT%TZ)"
  echo "instance_id: $(md instance-id)"; echo "instance_type: $(md instance-type)"; echo "az: $(md placement/availability-zone)"
  echo "cpus: $(nproc)"; free -h | sed -n 2p
  echo "os: $(. /etc/os-release; echo $PRETTY_NAME)"; $PY --version
  $PY -m pip freeze | grep -iE "^(numpy|pandas|faiss-cpu|sentence-transformers|torch|fastapi|uvicorn|transformers|scikit-learn|matplotlib|boto3|pyyaml)=="
} > $L/environment.txt 2>&1
step() { echo "== $1 $(date -u +%T)"; s=$(date +%s); shift; "$@"; echo "== done in $(( $(date +%s) - s )) s"; }
step tests        bash -c "RUN_SLOW=1 $PY -m pytest -v > $L/01_tests.log 2>&1"
step prepare      bash -c "$PY scripts/prepare_data.py > $L/02_prepare_data.log 2>&1"
step embed        bash -c "$PY scripts/embed.py --models sentence-transformers/all-MiniLM-L6-v2 BAAI/bge-small-en-v1.5 > $L/03_embed.log 2>&1"
step experiments  bash -c "$PY scripts/run_experiments.py --models all-MiniLM-L6-v2 bge-small-en-v1.5 > $L/04_experiments.log 2>&1"
step graphs       bash -c "$PY scripts/make_graphs.py > $L/05_graphs.log 2>&1"
step s3_upload    bash -c "$PY scripts/s3_sync.py up --bucket $BUCKET > $L/06_s3_upload.log 2>&1"
$PY scripts/s3_sync.py up --bucket $BUCKET > /dev/null 2>&1   # second pass so the upload log itself is in S3
echo "== PIPELINE FINISHED $(date -u +%FT%TZ)"
