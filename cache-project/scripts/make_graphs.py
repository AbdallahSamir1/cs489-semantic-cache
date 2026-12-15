"""Make the figures and tables for the report from results/results.csv.

    python scripts/make_graphs.py
Writes results/fig_*.png and results/table_*.csv
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
C = {"static": "#1f6feb", "proposed": "#d9480f", "proposed+guard": "#2b8a3e", "exact": "#868e96", "none": "#212529"}


def main() -> int:
    df = pd.read_csv(RES / "results.csv")
    cal = pd.read_csv(RES / "calibration_val.csv")
    models = df.embedding_model.unique()
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # 1. trade-off: hit rate vs error among hits, static sweep + proposed points
    fig, axes = plt.subplots(1, len(models), figsize=(5.6 * len(models), 4.2), squeeze=False)
    for ax, m in zip(axes[0], models):
        d = df[df.embedding_model == m]
        s = d[d.method == "static"].sort_values("threshold")
        ax.plot(s.error_rate * 100, s.hit_rate * 100, "-o", color=C["static"], ms=4, label="static threshold (sweep)")
        for _, r in s.iterrows():
            if r.threshold in (0.7, 0.85, 0.92):
                ax.annotate(f"{r.threshold:.2f}", (r.error_rate * 100, r.hit_rate * 100), textcoords="offset points", xytext=(5, 4), fontsize=8)
        for meth in ("proposed", "proposed+guard"):
            p = d[d.method == meth]
            ax.scatter(p.error_rate * 100, p.hit_rate * 100, color=C[meth], s=46, zorder=3, label=f"{meth} (calibrated)")
        ax.set_xlabel("error among hits (%)")
        ax.set_ylabel("hit rate (%)")
        ax.set_title(m)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("Quora test stream: hits gained vs wrong answers returned")
    fig.tight_layout()
    fig.savefig(RES / "fig_tradeoff.png", dpi=170)
    plt.close(fig)

    # 2. error target vs achieved error on test (does calibration hold?)
    p = df[df.method.isin(["proposed", "proposed+guard"])].dropna(subset=["target_error"])
    if len(p):
        fig, ax = plt.subplots(figsize=(5.2, 4.2))
        lim = max(p.target_error.max(), p.error_rate.max()) * 100 * 1.1
        ax.plot([0, lim], [0, lim], "--", color="#868e96", label="target (y = x)")
        for (m, meth), g in p.groupby(["embedding_model", "method"]):
            ax.scatter(g.target_error * 100, g.error_rate * 100, color=C[meth], marker="o" if "MiniLM" in m else "s", s=44,
                       label=f"{meth}, {m}")
        ax.set_xlabel("error target set on validation (%)")
        ax.set_ylabel("error measured on test (%)")
        ax.legend(fontsize=7)
        ax.grid(alpha=0.25)
        ax.set_title("Does the calibrated threshold keep its promise?")
        fig.tight_layout()
        fig.savefig(RES / "fig_target_vs_test.png", dpi=170)
        plt.close(fig)

    # 3. cost and p95 latency, baselines vs methods at the same operating points
    pick = []
    for m in models:
        d = df[df.embedding_model == m]
        pick.append(d[d.method == "none"].assign(label="no cache"))
        pick.append(d[d.method == "exact"].assign(label="exact match"))
        pick.append(d[(d.method == "static") & (d.threshold == 0.85)].assign(label="static 0.85"))
        pr = d[(d.method == "proposed+guard") & (d.target_error == 0.15)]
        if pr.empty:
            pr = d[(d.method == "proposed") & (d.target_error == 0.15)]
        pick.append(pr.assign(label="proposed (15% target)"))
    t = pd.concat(pick)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9))
    for ax, col, title in zip(axes, ["cost_usd", "p95_ms", "error_rate"], ["LLM cost (USD, assumed prices)", "p95 latency (ms)", "error among hits"]):
        piv = t.pivot_table(index="label", columns="embedding_model", values=col, sort=False)
        piv.plot.bar(ax=ax, rot=20, legend=ax is axes[2], width=0.75)
        ax.set_title(title)
        if ax is axes[2]:
            ax.legend(fontsize=8, loc="upper left")
        ax.set_xlabel("")
        ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(RES / "fig_cost_latency.png", dpi=170)
    plt.close(fig)

    # 4. validation calibration curves: error among hits per threshold
    fig, axes = plt.subplots(1, len(models), figsize=(5.6 * len(models), 4), squeeze=False)
    for ax, m in zip(axes[0], models):
        for guard, color, lab in ((False, C["proposed"], "no guard"), (True, C["proposed+guard"], "number guard")):
            g = cal[(cal.embedding_model == m) & (cal.guard == guard)].sort_values("threshold")
            ax.plot(g.threshold, g.error_rate * 100, color=color, label=lab)
        ax.set_xlabel("threshold")
        ax.set_ylabel("error among hits on validation (%)")
        ax.set_title(m)
        ax.grid(alpha=0.25)
        ax.legend()
    fig.tight_layout()
    fig.savefig(RES / "fig_calibration_val.png", dpi=170)
    plt.close(fig)

    # tables
    cols = ["embedding_model", "label", "threshold", "hit_rate", "error_rate", "false_hit_rate", "p50_ms", "p95_ms", "llm_calls", "cost_usd", "cost_saved_usd"]
    t[cols].round(4).to_csv(RES / "table_main.csv", index=False)
    pr_all = df[df.method.isin(["proposed", "proposed+guard"])]
    pr_all[["embedding_model", "method", "target_error", "threshold", "hit_rate", "error_rate", "false_hit_rate", "cost_saved_usd"]].round(4).to_csv(RES / "table_proposed.csv", index=False)
    print("figures and tables written to", RES)
    return 0


if __name__ == "__main__":
    sys.exit(main())
