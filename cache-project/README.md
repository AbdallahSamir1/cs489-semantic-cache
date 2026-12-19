# Semantic cache for LLM apps (CS489 Phase 2)

Cache core, three baselines, and a FastAPI service. Everything is driven by `configs/config.yaml`.

## Run it

```bash
pip install -r requirements.txt
uvicorn src.service.app:create_app --factory --host 0.0.0.0 --port 8000
python scripts/demo.py --show-failure        # in another terminal
```

First start downloads all-MiniLM-L6-v2 (~90 MB).

## Tests

```bash
pytest                              # fast, no download (hashing embedder)
RUN_SLOW=1 pytest tests/test_real_model.py   # real MiniLM, pins the demo numbers
```

## Endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/ask` `{"query": "..."}` | answer, `cache_hit`, `score`, `matched_query`, timing (embed/lookup/llm/total), cost |
| GET | `/stats` | hits, misses, hit rate, LLM calls, spent, saved, p50/p95 (hit and miss separately) |
| POST | `/reset` | empty the cache and the counters |
| POST | `/strategy` `{"strategy": "static", "threshold": 0.9}` | switch method live (clears cache) |
| POST | `/warm` | store known Q/A pairs without calling the LLM |
| GET | `/health` | status, available strategies |

## Cache interface (the contract for everyone)

`src/cache/interface.py`:
`lookup(query_vector, query_text=None) -> LookupResult(hit, match_id, score, response, matched_text)`,
`insert(id, vector, response, text=None)`, `reset()`, `len()`.
On a miss, `match_id` and `score` still describe the nearest entry, so the harness can read each query's score once and sweep thresholds offline.

## Strategies

`none`, `exact`, `static` (cosine >= threshold, default 0.85), and `proposed` (`src/cache/proposed.py`):
a threshold calibrated on the validation stream (lowest threshold whose 95% Wilson upper bound on the
error among hits is under a target) plus an optional number guard. It is registered through
`cache.plugins` in the config; switch live with `POST /strategy {"strategy": "proposed", "threshold": 0.97}`
or `python scripts/demo.py --strategy proposed --threshold 0.97`.

## LLM backends (`llm.backend`)

- `replay` (default): no API call. Waits a latency sampled from `data/llm_latency.json` (made by `scripts/measure_llm.py`), or the config default. Free, good for sweeps (`replay.sleep: false`).
- `anthropic` / `openai`: real calls, key from `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` only. **Not tested here (no keys).** Set real prices under `llm.pricing` and a `max_spend_usd` cap first; the service returns 503 once the cap is reached.

Prices in the config are placeholders (0), so cost shows as 0 until you fill them in.

## Demo numbers (MiniLM, threshold 0.85)

| Scenario | Score | Result |
|---|---|---|
| New question | - | miss, LLM call |
| Same question again | 1.00 | hit |
| "Which city is the capital of France?" | 0.94 | hit |
| "What is the capital of Germany?" | 0.66 | miss (correct) |
| Celsius->Fahrenheit vs Fahrenheit->Celsius | 0.995 | **wrong hit**: the weakness the proposed method targets |

## Reproduce the experiments (Quora)

```bash
python scripts/prepare_data.py            # downloads Quora pairs, builds data/quora_val.csv and quora_test.csv (seed 42)
python scripts/embed.py --models sentence-transformers/all-MiniLM-L6-v2 BAAI/bge-small-en-v1.5
python scripts/run_experiments.py --models all-MiniLM-L6-v2 bge-small-en-v1.5   # about 25 min on 2 CPU cores
python scripts/make_graphs.py             # results/fig_*.png, results/table_*.csv
```

What is measured vs simulated: embedding and lookup time are measured; LLM latency (lognormal around 900 ms)
and LLM price (assumed 0.25 / 1.25 USD per 1M input / output tokens) are SIMULATED, no LLM API is called.
LMSYS-Chat-1M is not included: it is gated on Hugging Face and needs a token from an account that accepted its license.

## Cloud

Deployed on AWS us-east-1: the service and every experiment run on one EC2 instance (c7i-flex.large),
data and results are in S3. Steps, resources and the S3 layout: `deploy/AWS.md`.
`deploy/run_pipeline.sh` runs the full pipeline on the instance and uploads everything to S3;
`scripts/load_test.py` measures the live service. Diagrams: `docs/architecture.png` (wide) and
`docs/architecture_column.png` (for the two-column report). The deployment uses a Python venv and tmux.
The embedding arrays (`.npy`) are not kept locally: get them with `python scripts/s3_sync.py down --bucket <bucket>`
or rebuild them with `scripts/embed.py`.

### Scalable serving stack (CloudFormation)

`deploy/cloudformation/semcache-stack.yaml` serves the cache behind an Application Load Balancer:
a VPC with public and private subnets in two Availability Zones, an Auto Scaling group of EC2
instances in the private subnets (launch template + user data, scaling on requests per target),
a NAT gateway, CloudWatch logs, dashboard and alarms, and a Lambda that stops the experiment
instance when it is idle. Deploy it from CloudShell, show it scaling with `scripts/alb_load.py`,
and delete it afterwards: `deploy/CLOUDFORMATION.md`. In the test on 19 Dec 2026 it grew from two to
three instances under load (`results/alb_scaling_test.csv`); the diagram is `report/aws_architecture_stack.png`.
