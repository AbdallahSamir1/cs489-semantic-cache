# Running on AWS (what was actually deployed)

Account set up by Lydia. Region `us-east-1`.

| Resource | Value |
|---|---|
| EC2 instance | `c7i-flex.large` (2 vCPU, 4 GiB), Ubuntu 24.04, 29 GB EBS, `us-east-1b` |
| S3 bucket | `cs489-semcache-lydia-2026-use1` (public access blocked, versioning enabled) |
| IAM role on the instance | `semcache-ec2-role` (S3 list/get/put on that bucket only, see `s3-policy.json`, `trust-ec2.json`) |
| Security group | TCP 22 (SSH) from one team member's IP (/32) only; TCP 8000 (API) open for the live demo |
| Console access | one IAM user per student (never the root account) |

No access key is stored on the instance or in the code: boto3 picks up the instance role.

## 1. Deploy or update the service (from the laptop, PowerShell, in the Project folder)

Rebuild `cache-project-deploy.zip` (code only, no data), then:

```powershell
.\cache-project\deploy\deploy_ec2.ps1 -Ip <PUBLIC_IP> -Key <path\to\semcache.pem>
```

It copies the zip and `remote_start.sh`, unpacks the code in `~/cache-project`, installs the Python
dependencies into `~/venv` the first time, starts uvicorn in the tmux session `cache` on port 8000,
checks `/health`, and runs `scripts/demo.py --show-failure` against the public IP.

## 2. Run the whole pipeline on the instance

```bash
ssh -i semcache.pem ubuntu@<PUBLIC_IP>
tmux new -s pipeline "bash ~/cache-project/deploy/run_pipeline.sh 2>&1 | tee ~/pipeline.log"
```

`run_pipeline.sh` runs, in order, with one log per step in `results/logs/`:
tests (including the real-model tests) -> `prepare_data.py` (downloads Quora from Hugging Face) ->
`embed.py` (MiniLM and bge-small) -> `run_experiments.py` -> `make_graphs.py` -> `s3_sync.py up`.
It also writes `results/logs/environment.txt` (instance id and type, zone, library versions).
About 35 minutes on the c7i-flex.large.

Load test of the live service (on the instance):

```bash
~/venv/bin/python scripts/load_test.py --url http://localhost:8000 --n 400 --workers 1 4
```

## 3. S3 layout

```
s3://cs489-semcache-lydia-2026-use1/
  raw/          original Quora parquet
  processed/    quora_val.csv, quora_test.csv, quora_meta.json
  embeddings/   <model>/quora_{val,test}.npy, timing.json
  results/      results.csv, tables, fig_*.png, load_test.csv, logs/
```

`python scripts/s3_sync.py {up|down|ls} --bucket cs489-semcache-lydia-2026-use1`

## 4. Live demo

```bash
python scripts/demo.py --url http://<PUBLIC_IP>:8000 --show-failure                                  # baseline, static 0.85
python scripts/demo.py --url http://<PUBLIC_IP>:8000 --strategy proposed --threshold 0.97 --show-failure
```
Then open `http://<PUBLIC_IP>:8000/docs` and `/stats` in the browser.

## 5. Evidence to screenshot for the report

EC2 instance running (with the instance id), S3 bucket contents, IAM role, security group rules,
`/docs` from the public IP, and the Billing dashboard.

## 6. Stop paying

Stop the instance after the demo (`aws ec2 stop-instances --instance-ids i-034bc3b291c0fe8c5`, or from
the console); terminate it once the course is graded.
