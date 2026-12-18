"""Steady load on the service behind the load balancer, to show the Auto Scaling group scale out.

Standard library only, so it runs in AWS CloudShell or on any laptop with Python 3:

    python3 scripts/alb_load.py --url http://<ServiceUrl> --minutes 15 --workers 32

Each worker sends POST /ask in a loop. Questions come from a small pool, so after the first
round most requests are cache hits (fast), which keeps the request rate high. Prints the
request rate, error count and p95 latency every 30 s. Stop early with Ctrl+C.
Watch the CloudWatch dashboard: requests per target pass the scaling target, the group adds an
instance, and once it passes /health the load balancer spreads the requests over more targets.
"""
import argparse
import json
import random
import threading
import time
import urllib.request

POOL = [
    "What is the capital of France?", "Which city is the capital of France?",
    "How do I convert Celsius to Fahrenheit?", "How do I convert Fahrenheit to Celsius?",
    "How can I learn Python quickly?", "What is the best way to learn Python fast?",
    "How do I lose weight without exercise?", "What are good ways to lose weight?",
    "What is machine learning?", "Can you explain machine learning simply?",
    "How does a semantic cache work?", "What is cloud computing?",
    "How do I improve my English speaking?", "What is the meaning of life?",
    "Why is the sky blue?", "How do airplanes fly?",
]


def worker(url, stop, stats, lock):
    while not stop.is_set():
        q = random.choice(POOL)
        req = urllib.request.Request(url.rstrip("/") + "/ask", data=json.dumps({"query": q}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        t0 = time.perf_counter()
        ok = True
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                r.read()
        except Exception:
            ok = False
        ms = (time.perf_counter() - t0) * 1000
        with lock:
            stats["n"] += 1
            stats["err"] += 0 if ok else 1
            stats["lat"].append(ms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--minutes", type=float, default=15)
    ap.add_argument("--workers", type=int, default=32)
    a = ap.parse_args()

    stop, lock = threading.Event(), threading.Lock()
    stats = {"n": 0, "err": 0, "lat": []}
    threads = [threading.Thread(target=worker, args=(a.url, stop, stats, lock), daemon=True) for _ in range(a.workers)]
    for t in threads:
        t.start()
    end = time.time() + a.minutes * 60
    try:
        while time.time() < end:
            time.sleep(30)
            with lock:
                n, err, lat = stats["n"], stats["err"], sorted(stats["lat"])
                stats.update(n=0, err=0, lat=[])
            p95 = lat[int(0.95 * (len(lat) - 1))] if lat else float("nan")
            print(f"{time.strftime('%H:%M:%S')}  {n / 30:7.1f} req/s  ({n * 2} per min)  errors {err:4d}  p95 {p95:7.0f} ms",
                  flush=True)
    except KeyboardInterrupt:
        pass
    stop.set()


if __name__ == "__main__":
    main()
