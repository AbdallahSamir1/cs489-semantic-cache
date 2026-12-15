#!/bin/bash
# Runs ON the EC2 instance (Ubuntu 24.04). Unpacks the code, installs what is missing, replaces the stub on :8000.
set -e
cd ~
rm -rf cache-project && unzip -q -o cache-project-deploy.zip
cd cache-project
PY=python3
if ! $PY -c "import fastapi, uvicorn, faiss, sentence_transformers, yaml, httpx" 2>/dev/null; then
  if [ -x ~/venv/bin/python ] && ~/venv/bin/python -c "import fastapi, uvicorn, faiss, sentence_transformers, yaml" 2>/dev/null; then
    PY=~/venv/bin/python
  else
    echo "== installing dependencies (one time, a few minutes)"
    sudo apt-get install -y -q python3-venv unzip tmux >/dev/null
    [ -d ~/venv ] || python3 -m venv ~/venv
    ~/venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu
    ~/venv/bin/pip install -q -r requirements.txt boto3
    PY=~/venv/bin/python
  fi
fi
echo "== python: $PY"
echo "== stopping whatever listens on 8000 (the stub)"
tmux kill-session -t cache 2>/dev/null || true
[ -x ~/stop_service.sh ] && ~/stop_service.sh 2>/dev/null || true
sudo fuser -k 8000/tcp 2>/dev/null || true
sleep 2
echo "== starting the real service in tmux session 'cache'"
tmux new-session -d -s cache "cd ~/cache-project && $PY -m uvicorn src.service.app:create_app --factory --host 0.0.0.0 --port 8000 2>&1 | tee ~/cache-service.log"
for i in $(seq 1 90); do curl -s localhost:8000/health >/dev/null && break; sleep 2; done
curl -s localhost:8000/health && echo && echo "== SERVICE UP" || { echo "== service did not start, last log lines:"; tail -30 ~/cache-service.log; exit 1; }
