# Calibrated-Threshold Semantic Caching on AWS (CS489, Phase 2)

A semantic cache for LLM applications: it embeds each prompt, finds the most similar stored prompt with
FAISS, and returns the stored answer when the similarity passes a threshold. The baseline is a fixed
threshold (0.85). The proposed method picks the threshold on a validation stream so that the 95% Wilson
upper bound on the error among cache hits stays under a target, and refuses hits between questions that
contain different numbers.

Everything ran on AWS (us-east-1): one EC2 instance runs the FastAPI service and the full experiment
pipeline, and one S3 bucket holds the raw data, the processed query streams, the embeddings and the results.

| | Static 0.85 | Proposed (15% target) |
|---|---|---|
| Error among hits (MiniLM) | 28.9% | 9.8% |
| Wrong answers per query | 6.12% | 0.36% |
| Hit rate | 21.2% | 3.7% |

Quora Question Pairs, 18,740-query test stream. LLM latency and price are simulated (no LLM API was called).

## Layout

- `cache-project/` — the code: cache core, baselines, proposed method, FastAPI service, tests, experiment
  scripts, AWS deployment scripts, results and execution logs. Start with [cache-project/README.md](cache-project/README.md)
  and [cache-project/deploy/AWS.md](cache-project/deploy/AWS.md).
- `cache-project/results/` — tables, figures, `logs/` from the EC2 run (environment, every pipeline step, demo, load test).
- `report/` — scripts that build the report (from the course template) and the slides from the results,
  and the slides themselves.

## Reproduce

```bash
cd cache-project
pip install -r requirements.txt
python scripts/prepare_data.py        # Quora streams, seed 42
python scripts/embed.py --models sentence-transformers/all-MiniLM-L6-v2 BAAI/bge-small-en-v1.5
python scripts/run_experiments.py --models all-MiniLM-L6-v2 bge-small-en-v1.5
python scripts/make_graphs.py
pytest
```

On the EC2 instance the same steps run with `deploy/run_pipeline.sh`.

Team: Youssef Gamal, Ahmed Walid, Lydia Wagdi, Abdallah Samir. Supervised by Dr. Rabab Nabawy.
