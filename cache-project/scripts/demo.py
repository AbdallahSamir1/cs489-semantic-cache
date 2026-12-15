"""Live demo: runs the four scenarios against a running service and prints a table.

    python scripts/demo.py --url http://localhost:8000

Scenarios (scores measured with all-MiniLM-L6-v2, static threshold 0.85):
  1. miss             new question          -> LLM call
  2. exact repeat     same question         -> hit, score 1.0
  3. paraphrase hit   same meaning          -> hit, score ~0.94
  4. near-miss        similar words, different meaning -> must NOT hit (score ~0.66)
Extra (optional, --show-failure): the known weakness of a plain threshold.
  "Celsius to Fahrenheit" vs "Fahrenheit to Celsius" scores ~0.995 -> a WRONG hit.
  This is the case the proposed method has to fix.
"""
import argparse
import json
import sys
import urllib.request

BASE_QUESTION = "What is the capital of France?"
SCENARIOS = [
    ("1. miss", BASE_QUESTION, False),
    ("2. exact repeat", BASE_QUESTION, True),
    ("3. paraphrase", "Which city is the capital of France?", True),
    ("4. near-miss", "What is the capital of Germany?", False),
]
FAILURE_CASE = [
    ("5a. seed", "How do I convert Celsius to Fahrenheit?", False),
    ("5b. wrong-way", "How do I convert Fahrenheit to Celsius?", False),
]


def call(url, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url.rstrip("/") + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--show-failure", action="store_true", help="also run the known failure case")
    ap.add_argument("--keep", action="store_true", help="do not reset the cache first")
    ap.add_argument("--strategy", default=None, help="switch method first, e.g. static or proposed")
    ap.add_argument("--threshold", type=float, default=None, help="threshold for --strategy")
    args = ap.parse_args()

    if args.strategy:
        payload = {"strategy": args.strategy}
        if args.threshold is not None:
            payload["threshold"] = args.threshold
        call(args.url, "/strategy", payload)  # switching also empties the cache
    elif not args.keep:
        call(args.url, "/reset", {})
    strategy = call(args.url, "/health")["strategy"]
    print("strategy:", strategy)
    # the expected hit/miss column was measured for the baseline (static 0.85); other methods are only reported
    check = strategy.get("name") == "static" and abs(strategy.get("threshold", 0) - 0.85) < 1e-9
    scenarios = SCENARIOS + (FAILURE_CASE if args.show_failure else [])
    ok = True
    print(f"{'scenario':<16}{'hit':<7}{'score':<8}{'total ms':<10}{'llm ms':<9}query")
    for name, query, expect_hit in scenarios:
        r = call(args.url, "/ask", {"query": query})
        t = r["timing_ms"]
        print(f"{name:<16}{str(r['cache_hit']):<7}{r['score']:<8}{t['total']:<10}{t['llm']:<9}{query}")
        if check and not name.startswith("5") and r["cache_hit"] != expect_hit:
            ok = False
            print(f"   ^ UNEXPECTED: wanted hit={expect_hit}")
    print("\nstats:", json.dumps(call(args.url, "/stats"), indent=2))
    if check:
        print("\nRESULT:", "all scenarios behaved as expected" if ok else "SOMETHING DIFFERED (see above)")
    else:
        print("\nRESULT: reported only (expected hits were measured for static 0.85)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
