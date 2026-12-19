"""Fill the official CS489 Phase 2 template with the project's real results.

    python report/build_report.py

Reads cache-project/results/*.csv, results/logs/*, data/embeddings/*/timing.json
(all produced on the EC2 instance and synced back) and writes
report/CS489_Phase2_Report.docx. Text that the team still has to supply is
highlighted in yellow.
"""
import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CP = ROOT / "cache-project"
RES = CP / "results"
TEMPLATE = ROOT / "CS489_Phase2_Report_Template.docx"
OUT = HERE / "CS489_Phase2_Report.docx"
BLACK = RGBColor(0, 0, 0)

# --------------------------------------------------------------------- data
df = pd.read_csv(RES / "results.csv")
load = pd.read_csv(RES / "load_test.csv") if (RES / "load_test.csv").exists() else None
env = (RES / "logs" / "environment.txt").read_text(encoding="utf-8") if (RES / "logs" / "environment.txt").exists() else ""
pipe = (RES / "logs" / "pipeline.log").read_text(encoding="utf-8") if (RES / "logs" / "pipeline.log").exists() else ""
timing = {m: json.loads((CP / "data" / "embeddings" / m / "timing.json").read_text()) for m in ("all-MiniLM-L6-v2", "bge-small-en-v1.5")}
meta = json.loads((CP / "data" / "quora_meta.json").read_text())


def envv(key, default="n/a"):
    m = re.search(rf"^{re.escape(key)}[:=]=?\s*(.+)$", env, re.M)
    return m.group(1).strip() if m else default


def step_seconds(name):
    m = re.search(rf"== {name} .*?\n== done in (\d+) s", pipe, re.S)
    return int(m.group(1)) if m else None


def row(model, method, thr=None, target=None):
    d = df[(df.embedding_model == model) & (df.method == method)]
    if thr is not None:
        d = d[(d.threshold - thr).abs() < 1e-9]
    if target is not None:
        d = d[(d.target_error - target).abs() < 1e-9]
    assert len(d) == 1, (model, method, thr, target, len(d))
    return d.iloc[0]


MINI, BGE = "all-MiniLM-L6-v2", "bge-small-en-v1.5"
R = {}
for m in (MINI, BGE):
    R[m] = {"none": row(m, "none"), "exact": row(m, "exact"), "static": row(m, "static", 0.85),
            "prop": row(m, "proposed+guard", target=0.15), "prop_ng": row(m, "proposed", target=0.15)}
pct = lambda x: f"{100 * x:.1f}"
pct2 = lambda x: f"{100 * x:.2f}"
usd = lambda x: f"{x:.2f}"
ms = lambda x: f"{x:.0f}"
sm, pm, sb, pb = R[MINI]["static"], R[MINI]["prop"], R[BGE]["static"], R[BGE]["prop"]
no = R[MINI]["none"]
err_cut = 1 - pm.error_rate / sm.error_rate
fh_cut = 1 - pm.false_hit_rate / sm.false_hit_rate
err_cut_b = 1 - pb.error_rate / sb.error_rate
targets_tried = sorted(df.target_error.dropna().unique())
met = {}
for m in (MINI, BGE):
    p = df[(df.embedding_model == m) & (df.method == "proposed+guard")]
    met[m] = int((p.error_rate <= p.target_error).sum()), len(p)
def feas(m):
    p = df[(df.embedding_model == m) & (df.method == "proposed+guard")]
    return ", ".join(f"{100 * x:g}%" for x in sorted(p.target_error)) or "no target"


def guard_effect(m, target=0.15):
    a, b = row(m, "proposed", target=target), row(m, "proposed+guard", target=target)
    return a, b


strictest = {m: df[(df.embedding_model == m) & (df.method == "proposed+guard")].sort_values("target_error").iloc[0] for m in (MINI, BGE)}
exp_s = step_seconds("experiments")
emb_s = step_seconds("embed")

ge_a, ge_b = guard_effect(MINI)

# ------------------------------------------------------------------ helpers
doc = Document(TEMPLATE)
TODO = []


def _runs(p, text, size=None, bold=None):
    """Replace the paragraph's runs with plain black text. **x** = bold, ~~x~~ = italic, [[x]] = yellow (to do)."""
    if size is None and p.runs:
        size = p.runs[0].font.size
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    for part in re.split(r"(\*\*.+?\*\*|~~.+?~~|\[\[.+?\]\])", text):
        if not part:
            continue
        r = p.add_run()
        if part.startswith("**"):
            r.text, r.bold = part[2:-2], True
        elif part.startswith("[["):
            r.text = "[" + part[2:-2] + "]"
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            TODO.append(part[2:-2])
        elif part.startswith("~~"):
            r.text, r.italic = part[2:-2], True
        else:
            r.text = part
        if bold is not None and not part.startswith("**"):
            r.bold = bold
        r.font.color.rgb = BLACK
        if size is not None:
            r.font.size = size
    return p


def find(start):
    for p in doc.paragraphs:
        if p.text.startswith(start):
            return p
    raise KeyError(start)


def after(p, text, like=None):
    src = (like or p)._p
    new = copy.deepcopy(src)
    p._p.addnext(new)
    para = Paragraph(new, p._parent)
    return _runs(para, text)


def fill(start, *paras):
    p = _runs(find(start), paras[0])
    for t in paras[1:]:
        p = after(p, t)
    return p


def remove(p):
    p._p.getparent().remove(p._p)


def keep_label(start, text):
    """For 'Abstract—...' and 'Index Terms—...': keep the first two runs (label and dash)."""
    p = find(start)
    for r in p.runs[2:]:
        r._r.getparent().remove(r._r)
    r = p.add_run(text)
    r.font.color.rgb, r.font.size = BLACK, p.runs[0].font.size


def set_cell(cell, text, bold=None, size=Pt(8)):
    p = cell.paragraphs[0]
    for extra in cell.paragraphs[1:]:
        remove(extra)
    _runs(p, text, size=size, bold=bold)


def table_rows(t, rows, first=1):
    """Write rows starting at row index `first`, cloning the last row when more are needed."""
    while len(t.rows) - first < len(rows):
        t._tbl.append(copy.deepcopy(t.rows[-1]._tr))
    while len(t.rows) - first > len(rows):
        t._tbl.remove(t.rows[-1]._tr)
    for r, values in zip(t.rows[first:], rows):
        for c, v in zip(r.cells, values):
            set_cell(c, str(v))


def picture(table_idx, path, width):
    tr = doc.tables[table_idx].rows[0]._tr
    for h in tr.xpath("./w:trPr/w:trHeight"):
        h.getparent().remove(h)
    cell = doc.tables[table_idx].rows[0].cells[0]
    p = cell.paragraphs[0]
    for extra in cell.paragraphs[1:]:
        remove(extra)
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.add_run().add_picture(str(path), width=width)


# ------------------------------------------------------------------ header
title = find("[Project Title")
_runs(title, "Calibrated-Threshold Semantic Caching for Cost- and Latency-Efficient LLM Applications on AWS")
for r in title.runs:
    r.bold = True
remove(find("Delete all blue italic guidance"))

# Names and student IDs are kept out of the repository: report/team.json (git-ignored) holds
# [["Name", "ID", "email"], ...] in the order of the template's author columns.
TEAM_FILE = HERE / "team.json"
team = [tuple(x) + ("[[email@msa.edu.eg]]",) * (3 - len(x)) for x in json.loads(TEAM_FILE.read_text(encoding="utf-8"))] \
    if TEAM_FILE.exists() else \
    [(n, "[[ID]]", "[[email@msa.edu.eg]]") for n in ("Youssef Gamal", "Ahmed Walid", "Lydia Wagdi", "Abdallah Samir")]
ID = {name: sid for name, sid, _ in team}
for cell, (name, sid, email) in zip(doc.tables[0].rows[0].cells, team):
    for p in cell.paragraphs:
        t = p.text
        if t.startswith("[Student Name"):
            _runs(p, name)
        elif t.startswith("[ID"):
            remove(p)  # no student IDs in the report
        elif "@" in t:
            _runs(p, email)

# ------------------------------------------------------------------ abstract
keep_label("Abstract", (
    "Many prompts sent to a large language model (LLM) repeat or paraphrase earlier ones, so a semantic cache can return "
    "a stored answer instead of paying for a new call. The weak point is the similarity threshold: set it low and the "
    "cache returns wrong answers, set it high and it saves little. We built a semantic cache service with FastAPI and "
    "FAISS and ran it on Amazon Web Services (AWS): one Elastic Compute Cloud (EC2) instance runs the service and all "
    "experiments, and one Simple Storage Service (S3) bucket holds the raw data, the processed query streams, the "
    "embeddings and the results. The baseline is a static cosine threshold of 0.85. The proposed method calibrates the "
    "threshold on a validation stream: it picks the lowest threshold whose 95% Wilson upper bound on the error among "
    "cache hits stays under a target, and it refuses hits between questions that contain different numbers. On an "
    f"{meta['splits']['test']['n_queries']:,}-query test stream built from Quora Question Pairs with the all-MiniLM-L6-v2 "
    f"embedding model, the proposed method at a 15% target cut the error among hits from {pct(sm.error_rate)}% to "
    f"{pct(pm.error_rate)}% and wrong answers per query from {pct2(sm.false_hit_rate)}% to {pct2(pm.false_hit_rate)}%, "
    f"while the hit rate fell from {pct(sm.hit_rate)}% to {pct(pm.hit_rate)}%. A CloudFormation stack also serves the "
    "cache from an Auto Scaling group behind a load balancer in a custom VPC; under load it grew from two to three "
    "instances. LLM latency and price were simulated."))
keep_label("Index Terms", "Amazon Web Services, embeddings, large language models, semantic caching, threshold calibration.")

# ------------------------------------------------------------------ I. intro
fill("[Introduce the problem",
     "LLM applications such as assistants and support bots pay for every call, and each call adds close to a second of "
     "latency. Users often ask the same thing in different words, so answers can be reused. A semantic cache embeds "
     "each prompt, finds the most similar stored prompt, and returns its answer when the cosine similarity passes a "
     "threshold. Choosing that threshold is the hard part: two questions with almost the same words can need different "
     "answers (for example “How do I convert Celsius to Fahrenheit?” and the reverse question score 0.995 with "
     "all-MiniLM-L6-v2), so a fixed threshold either returns wrong answers or saves little.",
     "A cache is a shared service, so it belongs in the cloud: it must sit between many clients and a paid LLM API, its "
     "data and results must be stored durably, and its cost must be measured. In Phase 1 we reviewed five 2025–2026 "
     "papers and found that none reports hit rate, error rate and cost together for a simple threshold cache or checks "
     "whether a threshold carries over between workloads. In Phase 2 we implemented the cache, the baselines and a "
     "calibrated-threshold method, deployed the service on AWS, and ran all experiments on the EC2 instance.")
fill("A working cloud-based prototype of",
     "A working semantic cache service (FastAPI, FAISS, two embedding models) deployed on an AWS EC2 instance.")
fill("A preprocessed dataset stored",
     "Quora Question Pairs processed into disjoint validation and test streams on EC2 and stored in Amazon S3.")
fill("A baseline solution and a proposed",
     "Three baselines (no cache, exact match, static threshold) and a calibrated-threshold method, compared on the same streams.")
fill("Preliminary results showing",
     f"Preliminary results showing that calibration lowers the error among hits from {pct(sm.error_rate)}% to "
     f"{pct(pm.error_rate)}% (MiniLM), at the price of a lower hit rate.")
fill("[End with a one-sentence outline",
     "Section II reviews related work, Section III the dataset, Section IV the cloud architecture, Section V the methods, "
     "Section VI the setup, Section VII the results, and Sections VIII–IX the limitations and conclusion.")

# ------------------------------------------------------------------ II. related
fill("[Briefly review 3",
     "vCache [1] learns a separate threshold for each cached prompt and gives a user-set bound on the error rate; it "
     "needs an online labelling signal and was evaluated on its own benchmarks. Gill et al. [2] fine-tune small "
     "embedding models for caching with real and synthetic pairs, including Quora; they improve embedding precision "
     "but do not report hit rate, error and cost of a running cache. Couturier et al. [3] cache intermediate summaries "
     "for document question answering and show that the useful threshold changes from dataset to dataset. Baral et al. "
     "[4] show that thresholds tuned offline lose accuracy once deployed. Singh [5] reports a production cache for "
     "natural-language-to-code with real cost numbers, on private data.",
     "Our method borrows the idea of an error bound from [1] but keeps one global threshold, picked once on a "
     "validation stream with a binomial confidence bound [10]. It needs no extra model and no online labels, so it fits "
     "the static cache that most deployments use, and we evaluate it end to end (hit rate, error, latency, cost).")

# ------------------------------------------------------------------ III. dataset
v, t = meta["splits"]["val"], meta["splits"]["test"]
fill("[Name the dataset, its source",
     f"We use Quora Question Pairs [6], in the “pair-class” version published by sentence-transformers on "
     f"Hugging Face. It has {meta['n_pairs']:,} labelled question pairs ({meta['n_questions']:,} unique questions); "
     "label 1 means the two questions are duplicates. LMSYS-Chat-1M, planned in Phase 1, is gated on Hugging Face and "
     "was not used. Table I summarises the data.")
table_rows(doc.tables[1], [
    ("Name and source", "Quora Question Pairs, sentence-transformers/quora-duplicates (Hugging Face)"),
    ("Size", f"{meta['n_pairs']:,} pairs, {meta['n_questions']:,} questions (about 20 MB parquet)"),
    ("Features / attributes", "question 1 text, question 2 text, label"),
    ("Classes / labels", "duplicate (1) / not duplicate (0); grouped into duplicate clusters"),
    ("Train / validation / test split", f"no training; validation stream {v['n_queries']:,} queries, test stream {t['n_queries']:,} queries, disjoint clusters"),
    ("Cloud storage location", "s3://cs489-semcache-lydia-2026-use1/{raw,processed,embeddings,results}/"),
])
fill("[Describe each preprocessing step",
     "All steps ran on the EC2 instance (scripts/prepare_data.py, seed 42): (1) download the parquet file from Hugging "
     "Face; (2) map every distinct question text to an id, which removes duplicate texts; (3) join all label-1 pairs with "
     "union-find, so questions linked through a third question share one duplicate cluster; this cluster is the ground "
     "truth for a correct cache hit; (4) assign each cluster to validation or test by a hash, so the two streams share "
     "no question; (5) sample pairs with 40% duplicate pairs, so similar-but-different questions (label 0) appear as "
     "traps, and shuffle them into an ordered query stream. The best possible hit rate (a later question whose cluster "
     f"was already seen) is {pct(v['oracle_hit_rate'])}% on validation and {pct(t['oracle_hit_rate'])}% on test. "
     "(6) scripts/embed.py encodes every query with all-MiniLM-L6-v2 [7] and bge-small-en-v1.5 [8] into 384-dimension, "
     "L2-normalised float32 vectors. The streams generated on EC2 were byte-identical (same MD5) to a local run, which "
     "confirms the preprocessing is reproducible.")
fill("[Explain how the raw and processed data",
     "scripts/s3_sync.py uploads the data with boto3 using the instance’s IAM role, so no access key is stored on the "
     "machine. The bucket has four prefixes: raw/ (the original parquet), processed/ (quora_val.csv, quora_test.csv, "
     "quora_meta.json), embeddings/<model>/ (.npy arrays and timing.json) and results/ (CSV tables, figures and the "
     "execution logs). Public access to the bucket is blocked; the role may only list the bucket and get or put objects in it.")

# ------------------------------------------------------------------ IV. architecture
fill("[Describe the end-to-end flow",
     "Fig. 1 shows the system. The data flow is: Hugging Face → EC2 (preprocessing and embedding) → S3 (raw/, "
     "processed/, embeddings/) → EC2 (experiments) → S3 (results/). At serving time a client sends POST /ask to "
     "the FastAPI service on the instance. The service embeds the query (embedder), searches the FAISS index (cache "
     "strategy), and on a hit returns the stored answer at once. On a miss it calls the LLM backend, stores the answer "
     "and returns it. /stats reports hits, cost spent and saved, and p50/p95 latency; /strategy switches between none, "
     "exact, static and proposed without a restart. The LLM backend runs in replay mode (simulated latency and price); "
     "Anthropic and OpenAI backends exist with a hard spend cap but were not called. The instance runs in a public subnet "
     "of the default VPC in us-east-1b (0.0.0.0/0 routed to the internet gateway); the full AWS diagram is "
     "report/aws_architecture.png in the repository.",
     "A second, scalable deployment of the same service is written as code in AWS CloudFormation "
     "(deploy/cloudformation/semcache-stack.yaml, diagram report/aws_architecture_stack.png) and was created with one "
     "command from CloudShell (Figs. A7–A11). It builds a custom VPC (10.20.0.0/16) with one public and one private "
     "subnet in each of us-east-1a and us-east-1b, an internet gateway and a NAT gateway; an internet-facing Application "
     "Load Balancer on port 80; and an Auto Scaling group of two to three instances in the private subnets, which install "
     "the service from the repository at boot. A target-tracking policy aims at 600 requests per instance per minute. "
     "CloudWatch collects the service log and memory use through its agent, shows a dashboard and raises alarms (CPU "
     "above 70%, unhealthy hosts). An EventBridge rule runs a Lambda function every 15 minutes that stops the experiment "
     "instance after an idle hour.")
picture(2, CP / "docs" / "architecture_column.png", Inches(2.9))
fp = find("Fig. 1.")
for r in fp.runs[1:]:
    r._r.getparent().remove(r._r)
rr = fp.add_run("Cloud architecture of the experiments on AWS (us-east-1): one EC2 instance and one S3 bucket.")
rr.font.size, rr.font.color.rgb = fp.runs[0].font.size, BLACK

itype, az = envv("instance_type", "c7i-flex.large"), envv("az", "us-east-1b")
table_rows(doc.tables[3], [
    ("Amazon EC2", "Runs the cache service, preprocessing, embedding, experiments", f"{itype}, 2 vCPU, 4 GiB, Ubuntu 24.04, 29 GB EBS, {az}"),
    ("Amazon S3", "Raw, processed and embedded data; results and logs", "us-east-1, Standard class, public access blocked, versioning on"),
    ("AWS IAM", "Instance role for S3; one IAM user per student for the console", "role semcache-ec2-role, bucket-scoped policy"),
    ("VPC security group", "Network access to the instance", "TCP 22 from one team IP (/32); TCP 8000 open for the demo"),
    ("Amazon VPC (stack)", "Isolated network for the scalable service", "10.20.0.0/16; public + private subnet in 2 AZs; NAT gateway"),
    ("Elastic Load Balancing", "Spreads /ask requests over healthy instances", "Application LB, HTTP 80, health check /health every 15 s"),
    ("EC2 Auto Scaling", "Adds and removes service instances with load", f"2–3 × {itype}, target 600 requests per instance per minute"),
    ("Amazon CloudWatch", "Logs, metrics, dashboard and alarms", "agent: service log + memory; CPU > 70% and unhealthy-host alarms"),
    ("CloudFormation, Lambda, EventBridge", "Infrastructure as code; idle stop", "one stack; Lambda every 15 min stops the idle instance"),
])
fill("[Describe IAM roles/users and permissions",
     "Each team member signs in to the console with an individual IAM user, not the root account. The EC2 instance has "
     "the role semcache-ec2-role, whose policy allows s3:ListBucket on the bucket and s3:GetObject/PutObject on its "
     "objects only. Code on the instance therefore uses temporary role credentials; no access key is written to disk or "
     "to the repository. The security group admits SSH (22) only from one team address (/32) and leaves the API port (8000) open for the demo, "
     "SSH uses a key pair, and the S3 bucket blocks public access, encrypts objects at rest "
     "and has versioning on. LLM API keys, when used, are read from environment variables only, and the service stops calling the "
     "API once a configured spend cap is reached (HTTP 503). In the stack the instances have no public address and no "
     "SSH: port 8000 accepts traffic only from the load balancer’s security group, the instances are managed through "
     "Systems Manager, and their role may write only to their own log group.")
# Estimated cost from public on-demand list prices (us-east-1), not from the Billing console.
PRICE = {"ec2_h": 0.0848, "ipv4_h": 0.005, "gp3_gb_month": 0.08, "s3_gb_month": 0.023}
LAUNCH = datetime(2026, 12, 15, 13, 12, 40, tzinfo=timezone.utc)   # EC2 console launch time
COST_AT = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)       # cost reported up to this time
BILLED_MTD = 5.74   # Billing console, month-to-date, 18 Dec 2026 (screenshot 18)
hours = (COST_AT - LAUNCH).total_seconds() / 3600
cost = {"ec2": hours * PRICE["ec2_h"], "ipv4": hours * PRICE["ipv4_h"],
        "ebs": 29 * PRICE["gp3_gb_month"] * hours / 730, "s3": 1 * PRICE["s3_gb_month"] * hours / 730}
cost_total = sum(cost.values())
pipe_min = round(((exp_s or 0) + (emb_s or 0)) / 60)
fill("[Report the cloud resources consumed",
     f"Resources: one {itype} instance (on-demand, Linux) with a 29 GB gp3 volume and one public IPv4 address, one S3 "
     "bucket holding well under 1 GB, and negligible request and data-transfer volume. The whole pipeline "
     f"(preprocessing, embedding with two models, all experiments) takes about {pipe_min} minutes on the instance; the "
     "instance was otherwise kept running to serve the live demo.",
     f"The AWS Billing and Cost Management console reports a month-to-date cost of **${BILLED_MTD:.2f}** on 18 Dec 2026 "
     "(Fig. A6), almost all of it EC2 compute, with small amounts for the public IPv4 address (VPC), the EBS volume "
     "(EC2-Other) and S3. The previous month was $0.00, so the whole amount is this project. The account is on the AWS "
     "free plan, so the amount was covered by credits and nothing was charged to a card. As a cross-check from list "
     f"prices: from launch (15 Dec 2026, 13:12 UTC) to 18 Dec 12:00 UTC the instance ran about {hours:.0f} h, giving EC2 "
     f"{hours:.0f} h × ${PRICE['ec2_h']}/h = ${cost['ec2']:.2f}, IPv4 ${cost['ipv4']:.2f}, EBS 29 GB gp3 ${cost['ebs']:.2f} "
     f"and S3 ≈ ${cost['s3']:.2f}, about ${cost_total:.2f} in total; the billed figure is a little lower, as Billing data "
     f"lags usage by several hours. Running time costs about ${PRICE['ec2_h'] + PRICE['ipv4_h']:.3f} per hour, and the "
     f"pipeline alone ({pipe_min} min) about ${(PRICE['ec2_h'] + PRICE['ipv4_h']) * pipe_min / 60:.2f}. LLM cost was not "
     "incurred: prices in the experiments are assumed (0.25/1.25 USD per million input/output tokens). The scalable "
     "stack costs about $0.27 per hour while it runs (two instances, the NAT gateway and the load balancer at list "
     "prices), so it is created for tests and the demonstration and deleted afterwards.")

# ------------------------------------------------------------------ V. methodology
fill("[Describe the baseline solution",
     "Three baselines share one interface (lookup, insert, reset). No cache sends every query to the LLM and gives the "
     "cost and latency reference. Exact match hits only when the text is identical after lower-casing and collapsing "
     "spaces. Static threshold, the main baseline, returns the nearest stored question’s answer when the cosine "
     "similarity is at least τ = 0.85, a common default; we also sweep τ from 0.50 to 0.98 to draw the full trade-off.")
fill("[Describe your proposed improvement",
     "The proposed method keeps the static cache but chooses τ from data. We replay the validation stream once for "
     "every τ in a grid G = {0.60, 0.61, …, 0.98, 0.99, 0.995, 0.998}. For each τ we count the hits h(τ) and the "
     "wrong hits e(τ) (matched question in another duplicate cluster) and compute the upper end of the 95% Wilson "
     "interval [10] for the error rate p = e/h, with z = 1.96:")
fill("[Equation, e.g.",
     "U = [p + z²/2h + z√(p(1−p)/h + z²/4h²)] / (1 + z²/h)\t(1)")
eq = find("U = [p")
for r in eq.runs:
    r.font.size = Pt(9)
eq2 = after(eq, "τ* = min { τ ∈ G : h(τ) ≥ 30 and U(e(τ), h(τ)) ≤ ε }\t(2)")
after(eq2, "Equation (2) picks the lowest threshold, i.e. the most hits, whose error bound meets the target ε; "
      "thresholds with fewer than 30 hits are skipped. A second check, the number guard, refuses a hit when the two "
      "questions contain different sets of numbers (“top 5” versus “top 10”), because embeddings treat "
      "such questions as nearly identical. τ* is then fixed and used unchanged on the test stream.",
      like=find("[Programming language"))
fill("[Programming language",
     f"Python {(re.search(r'^Python (\S+)', env, re.M) or [None, '3.12'])[1]} with numpy {envv('numpy')}, pandas {envv('pandas')}, "
     f"faiss-cpu {envv('faiss-cpu')} (exact inner-product index [9]), sentence-transformers {envv('sentence-transformers')} "
     f"on CPU PyTorch {envv('torch')}, FastAPI {envv('fastapi')} with uvicorn {envv('uvicorn')}, boto3 {envv('boto3')}, "
     f"matplotlib {envv('matplotlib')} and pytest. Modules: src/cache (index, embedders, baselines, proposed method, "
     "registry), src/service (API and request engine), src/eval (stream replay harness), scripts/ (data, embedding, "
     "experiments, graphs, S3 sync, demo, load test) and configs/config.yaml, which holds every setting. "
     "deploy/deploy_ec2.ps1 copies the code to the instance and deploy/remote_start.sh starts the service; "
     "deploy/run_pipeline.sh runs the full pipeline on the instance and uploads the outputs to S3. 38 unit and "
     "integration tests pass on the instance. Code repository: https://github.com/AbdallahSamir1/cs489-semantic-cache.")

# ------------------------------------------------------------------ VI. setup
fill("[Describe the execution environment",
     f"Everything ran on the EC2 instance ({itype}, 2 vCPU, 4 GiB RAM, {az}, Ubuntu 24.04). Each method processes the "
     f"{t['n_queries']:,}-query test stream in order, starting from an empty cache; a miss stores the query. Metrics: "
     "hit rate (hits/queries); error among hits (wrong hits/hits), which measures how far a returned answer can be "
     "trusted; false-hit rate (wrong hits/queries), the share of all users who get a wrong answer; p50/p95 latency per "
     "query; LLM calls and cost; and cost saved. Embedding and lookup times are measured on the instance. LLM latency is "
     "simulated as a log-normal around 900 ms (σ = 0.3) and LLM cost from estimated tokens at assumed prices, since "
     "no LLM API was called. Error targets ε ∈ {5, 10, 15, 20, 30}% were tried; on validation a threshold met "
     f"{feas(MINI)} for MiniLM and {feas(BGE)} for bge-small (1% and 2% had been tried earlier and none met them). "
     "All runs use seed 42 and one run per setting; results are deterministic for a given seed.")

# ------------------------------------------------------------------ VII. results
fill("[Report genuine results",
     "Table III compares the methods on the test stream (MiniLM unless stated; the proposed method uses the number "
     f"guard and a 15% target, which gave τ* = {pm.threshold:.2f} for MiniLM and {pb.threshold:.2f} for bge-small). "
     f"Relative to the static baseline, calibration cut the error among hits by {100 * err_cut:.0f}% "
     f"({pct(sm.error_rate)}% → {pct(pm.error_rate)}%) and the wrong answers per query by {100 * fh_cut:.0f}%, but "
     f"the hit rate dropped from {pct(sm.hit_rate)}% to {pct(pm.hit_rate)}%, so the LLM cost saved fell from "
     f"${usd(sm.cost_saved_usd)} to ${usd(pm.cost_saved_usd)}. With bge-small the error fell from {pct(sb.error_rate)}% "
     f"to {pct(pb.error_rate)}%. The calibrated threshold kept its promise on unseen data: the test error stayed under "
     f"the target in {met[MINI][0]} of {met[MINI][1]} MiniLM settings and {met[BGE][0]} of {met[BGE][1]} bge-small "
     "settings. Fig. 2 shows the whole trade-off: every static threshold and the calibrated points lie on one curve, so "
     "the method’s value is that it lands on the point the error target asks for, chosen without looking at test data.")
t3 = doc.tables[4]
set_cell(t3.rows[0].cells[1], "Hit rate (%)", bold=True)
set_cell(t3.rows[0].cells[2], "Error among hits (%)", bold=True)
set_cell(t3.rows[0].cells[3], "p50 latency (ms)", bold=True)
set_cell(t3.rows[0].cells[4], "LLM cost ($)", bold=True)
ex = R[MINI]["exact"]
table_rows(t3, [
    ("No cache", "0.0", "–", ms(no.p50_ms), usd(no.cost_usd)),
    ("Exact match", pct(ex.hit_rate), pct(ex.error_rate), ms(ex.p50_ms), usd(ex.cost_usd)),
    ("Baseline: static 0.85", pct(sm.hit_rate), pct(sm.error_rate), ms(sm.p50_ms), usd(sm.cost_usd)),
    (f"Proposed (τ*={pm.threshold:.2f})", pct(pm.hit_rate), pct(pm.error_rate), ms(pm.p50_ms), usd(pm.cost_usd)),
    ("Change, proposed vs static", f"{100 * (pm.hit_rate / sm.hit_rate - 1):+.0f} %", f"{-100 * err_cut:+.0f} %",
     f"{100 * (pm.p50_ms / sm.p50_ms - 1):+.0f} %", f"{100 * (pm.cost_usd / sm.cost_usd - 1):+.0f} %"),
    ("bge-small: static 0.85", pct(sb.hit_rate), pct(sb.error_rate), ms(sb.p50_ms), usd(sb.cost_usd)),
    (f"bge-small: proposed (τ*={pb.threshold:.3g})", pct(pb.hit_rate), pct(pb.error_rate), ms(pb.p50_ms), usd(pb.cost_usd)),
])
picture(5, RES / "fig_tradeoff.png", Inches(3.3))
fp2 = find("Fig. 2.")
for r in fp2.runs[1:]:
    r._r.getparent().remove(r._r)
rr = fp2.add_run("Hit rate (%) versus error among hits (%) on the Quora test stream for each embedding model. The line is "
                 "the static-threshold sweep (labels give τ); dots are the calibrated thresholds for each error target.")
rr.font.size, rr.font.color.rgb = fp2.runs[0].font.size, BLACK

perf = [
    f"Embedding on the instance takes {timing[MINI]['single_query_ms']:.1f} ms per single query with MiniLM and "
    f"{timing[BGE]['single_query_ms']:.1f} ms with bge-small ({timing[MINI]['test']['ms_per_query_batched']:.1f} and "
    f"{timing[BGE]['test']['ms_per_query_batched']:.1f} ms in batches). "
    f"A hit therefore answers in milliseconds while a miss waits for the LLM (about 900 ms here). Embedding both streams "
    f"with both models took {emb_s} s, and the full experiment run took {exp_s} s ({exp_s / 60:.0f} min) on the 2 vCPUs."
    if emb_s and exp_s else "[[pipeline timings]]"]
if load is not None and len(load):
    parts = []
    for _, L in load.iterrows():
        parts.append(f"{L.strategy} with {L.workers} worker{'s' if L.workers > 1 else ''}: {L.throughput_rps:.2f} req/s, "
                     f"client p50 {L.client_p50_ms:.0f} ms, p95 {L.client_p95_ms:.0f} ms, hit rate {100 * L.hit_rate:.1f}%")
    h = load.iloc[0]
    perf.append(f"A load test sent {int(h.n)} test-stream queries to the live service on the instance "
                "(scripts/load_test.py). It keeps whole duplicate clusters that repeat, in stream order, so that "
                f"{100 * h.oracle_hit_rate:.0f}% of the queries could be answered from the cache at best: "
                + "; ".join(parts) + ". Inside the service a hit took "
                f"{h.hit_p50_ms:.0f} ms (p50) against {h.miss_p50_ms:.0f} ms for a miss. Throughput grows with concurrent "
                "clients because misses mostly wait on the LLM; the stricter proposed threshold has fewer hits and so a "
                "lower throughput on this short slice.")
perf.append("Scaling test on the CloudFormation stack (19 Dec 2026): scripts/alb_load.py ran in CloudShell for 15 "
            "minutes with 32 threads against the load balancer and sent 207,639 requests, of which 3 failed (0.001%). "
            "Two instances served about 11,000 requests per minute, far above the 600-per-instance target, so the "
            "target-tracking alarm fired after four minutes and the group launched a third instance. Once it passed the "
            "health check, throughput rose from about 185 to 270 requests/s and the client p95 latency fell from about "
            "375 ms to 330 ms (Figs. A9–A11). Most requests were cache hits from a pool of 16 questions, so this test "
            "measures the serving path and the load balancer, not the LLM.")
fill("[Report cloud-specific measurements", *perf)
fill("[Interpret the results",
     "Calibration does not make the embedding smarter; it chooses where on the existing trade-off curve the cache "
     "operates, and does so with a guarantee measured on data instead of a guess. The default 0.85 returns a wrong "
     f"answer for {pct(sm.error_rate)}% of hits with MiniLM and {pct(sb.error_rate)}% with bge-small; the same threshold "
     "behaves very differently with the two models, which is exactly why a fixed number should not be reused across "
     "models or datasets. Strict targets cost hits: Quora duplicates are often rephrased heavily, so many true "
     "duplicates score below the high thresholds that keep errors low. The strictest target met was "
     f"{100 * strictest[BGE].target_error:g}% for bge-small, at τ* = {strictest[BGE].threshold:g}, which cached only "
     f"{pct(strictest[BGE].hit_rate)}% of queries. The number guard removes some wrong hits, which let calibration pick a "
     f"lower threshold for the same target (MiniLM, 15%: τ* {ge_a.threshold:.2f} → {ge_b.threshold:.2f}, hit rate "
     f"{pct(ge_a.hit_rate)}% → {pct(ge_b.hit_rate)}%), but it cannot catch errors without numbers: the "
     f"Celsius/Fahrenheit pair (0.995) is still a wrong hit at τ* = {pm.threshold:.2f}. The live demo on the instance "
     "shows both sides: with the proposed threshold the correct paraphrase “Which city is the capital of France?” "
     "(0.94) became a miss, while the reversed conversion question was still answered from the cache. The latency "
     "benefit follows the hit rate, so the gain in trust is paid in savings.")

# ------------------------------------------------------------------ VIII / IX
fill("[State the current limitations",
     "LLM latency and price are simulated and no real LLM was called, so cost figures are relative, not real bills. "
     "Only Quora was used: its short, clean questions differ from chat prompts, and LMSYS-Chat-1M (gated) was not "
     "tested, so threshold transfer between workloads remains open. Correctness is judged by Quora duplicate labels, "
     "which are noisy, not by comparing answers. Each setting was run once with one seed on a single instance; the "
     "autoscaled stack was used only for serving and load tests. Next steps: measure a real LLM with a small spend cap, add LMSYS-Chat-1M and test transfer, try a "
     "re-ranker or per-entry thresholds for the word-order errors that the guard misses, and add multiple seeds.")
fill("[Summarise the problem",
     "A semantic cache can cut LLM calls, but a fixed similarity threshold silently returns wrong answers. We deployed a "
     "cache service on AWS EC2 with data, embeddings and results in S3, and replaced the fixed threshold with one "
     "calibrated on validation data under a Wilson error bound, plus a number guard. On the Quora test stream the "
     f"calibrated cache reduced the error among hits from {pct(sm.error_rate)}% to {pct(pm.error_rate)}% (MiniLM) and "
     f"from {pct(sb.error_rate)}% to {pct(pb.error_rate)}% (bge-small), while the hit rate fell from {pct(sm.hit_rate)}% "
     f"to {pct(pm.hit_rate)}%.")

# ------------------------------------------------------------------ team, refs, appendix
# No student IDs in the report: drop the template's ID column (index 1), then fill name + contribution.
t6 = doc.tables[6]
grid = t6._tbl.tblGrid
cols = grid.findall(qn("w:gridCol"))
if len(cols) == 3:
    w_id = int(cols[1].get(qn("w:w")))
    cols[2].set(qn("w:w"), str(int(cols[2].get(qn("w:w"))) + w_id))
    grid.remove(cols[1])
    for tr in t6._tbl.tr_lst:
        tcs = tr.findall(qn("w:tc"))
        tw = tcs[2].find(qn("w:tcPr") + "/" + qn("w:tcW"))
        tw_id = tcs[1].find(qn("w:tcPr") + "/" + qn("w:tcW"))
        if tw is not None and tw_id is not None:
            tw.set(qn("w:w"), str(int(tw.get(qn("w:w"))) + int(tw_id.get(qn("w:w")))))
        tr.remove(tcs[1])
table_rows(t6, [
    ("Youssef Gamal", "Dataset preparation, embeddings, Table I"),
    ("Ahmed Walid", "Baselines, cache core and service tests"),
    ("Lydia Wagdi", "AWS setup: IAM, S3 bucket, EC2, security group, deployment"),
    ("Abdallah Samir", "Proposed calibrated method, experiments, graphs and report"),
])

refs = [
    "L. G. Schroeder et al., “vCache: Verified semantic prompt caching,” in ~~Proc. Int. Conf. Learn. Represent. (ICLR)~~, 2026. [Online]. Available: https://arxiv.org/abs/2502.03771",
    "W. Gill et al., “Advancing semantic caching for LLMs with domain-specific embeddings and synthetic data,” arXiv:2504.02268, Apr. 2025. [Online]. Available: https://arxiv.org/abs/2504.02268",
    "C. Couturier, S. Mastorakis, H. Shen, S. Rajmohan, and V. Rühle, “Semantic caching of contextual summaries for efficient question-answering with language models,” in ~~Proc. IEEE Int. Conf. Comput. Commun. Netw. (ICCCN)~~, 2025. [Online]. Available: https://arxiv.org/abs/2505.11271",
    "A. Baral, R. Ralev, I. S. Zhechev, S. Rajamohan, and J. Agarwal, “Closing the operational gap in semantic caching,” in ~~Proc. Conf. Empirical Methods Natural Lang. Process. (EMNLP), Industry Track~~, 2026. [Online]. Available: https://arxiv.org/abs/2606.19719",
    "H. Singh, “Semantic caching and intent-driven context optimization for multi-agent natural language to code systems: A production study in enterprise analytics,” arXiv:2601.11687, Jan. 2026. [Online]. Available: https://arxiv.org/abs/2601.11687",
    "Quora Question Pairs (sentence-transformers/quora-duplicates), Hugging Face. [Online]. Available: https://huggingface.co/datasets/sentence-transformers/quora-duplicates",
    "W. Wang et al., “MiniLM: Deep self-attention distillation for task-agnostic compression of pre-trained transformers,” in ~~Proc. Adv. Neural Inf. Process. Syst. (NeurIPS)~~, 2020.",
    "S. Xiao et al., “C-Pack: Packed resources for general Chinese embeddings,” in ~~Proc. ACM SIGIR Conf.~~, 2024. (BAAI bge-small-en-v1.5)",
    "M. Douze et al., “The Faiss library,” arXiv:2401.08281, 2024.",
    "E. B. Wilson, “Probable inference, the law of succession, and statistical inference,” ~~J. Amer. Statist. Assoc.~~, vol. 22, no. 158, pp. 209–212, 1927.",
    "Amazon Web Services, “Amazon EC2 User Guide,” “Amazon S3 User Guide,” “Elastic Load Balancing User Guide,” “Amazon EC2 Auto Scaling User Guide,” “AWS CloudFormation User Guide” and “Amazon CloudWatch User Guide,” 2026. [Online]. Available: https://docs.aws.amazon.com/",
]
first = find("[1]\t[A. Author")
for p in [find("[2]\t[A. Author"), find("[3]\t[Name of Dataset"), find("[4]\t[Amazon Web")]:
    remove(p)
p = _runs(first, f"[1]\t{refs[0]}")
for i, ref in enumerate(refs[1:], start=2):
    p = after(p, f"[{i}]\t{ref}")

checks = {
    "Link to code repository": ("☑", "Code repository with README: https://github.com/AbdallahSamir1/cs489-semantic-cache"),
    "Cloud storage path": ("☑", "s3://cs489-semcache-lydia-2026-use1/raw/ (raw parquet) and /processed/ (validation and test streams); embeddings/ and results/ in the same bucket."),
    "Screenshots of the cloud console": ("☑", "Console screenshots of the EC2 instance, IAM role, security group, S3 bucket and running service (Figs. A1–A5), and of the CloudFormation stack: VPC, load balancer targets, scaling activity, CloudWatch dashboard and load test (Figs. A7–A11)."),
    "Execution logs or job history": ("☑", "results/logs/ in S3: environment.txt, pipeline.log and one log per step (tests, preprocessing, embedding, experiments, graphs, upload, demo, load test)."),
    "Configuration details": ("☑", f"us-east-1 ({az}), {itype}, seed 42, library versions in Section V-C and results/logs/environment.txt."),
    "Billing or usage screenshot": ("☑", f"Billing and Cost Management: month-to-date cost ${BILLED_MTD:.2f}, covered by free-plan credits, and cost by service (Fig. A6 below)."),
}
last_check = None
for p in doc.paragraphs:
    for key, (box, text) in checks.items():
        if p.text.startswith("☐") and key in p.text:
            last_check = _runs(p, f"{box}\t{text}")

# Console screenshots (report/screenshots, git-ignored: they show the account id and public IP).
SHOTS = HERE / "screenshots"
evidence = [
    ("02_ec2_running_3of3_checks.jpg", "EC2 instance semcache-main (c7i-flex.large, us-east-1b) running, 3/3 status checks passed."),
    ("05_ec2_iam_role_imdsv2.jpg", "Instance details: IAM role semcache-ec2-role attached, IMDSv2 required."),
    ("06_security_group.jpg", "Security group semcache-sg (SSH and service port)."),
    ("07_s3_create_bucket_cli.jpg", "S3 bucket cs489-semcache-lydia-2026-use1 created with public access blocked and the four prefixes."),
    ("15_service_uvicorn_running.jpg", "FastAPI service started with uvicorn on the instance (port 8000)."),
    ("18_billing_cost_usage.jpg", f"Billing and Cost Management: month-to-date cost ${BILLED_MTD:.2f}, covered by free-plan credits; "
     "by service it is almost all EC2 compute, with small VPC (IPv4), EC2-Other (EBS) and S3 parts."),
    ("23_vpc_resource_map.jpg", "CloudFormation stack: VPC resource map of semcache-vpc, with a public and a private subnet in "
     "us-east-1a and us-east-1b, route tables, internet gateway and NAT gateway."),
    ("22_target_group_3_healthy.jpg", "Load balancer target group: three healthy targets on port 8000 after the scale-out."),
    ("20_asg_scale_out.jpg", "Auto Scaling activity: the target-tracking alarm raised the desired capacity from 2 to 3 "
     "and a third instance was launched."),
    ("21_cloudwatch_dashboard.jpg", "CloudWatch dashboard during the load test: about 11,000 requests per minute, p95 "
     "response time, instances in service (2 → 3), CPU, memory, no 5xx errors and the service log."),
    ("24_alb_load_test.jpg", "Load test output in CloudShell (requests/s, errors, p95 every 30 s): throughput rises from "
     "about 185 to 270 requests/s once the third instance is in service."),
]
WIDTH = {"18_billing_cost_usage.jpg": 2.4, "23_vpc_resource_map.jpg": 3.3, "24_alb_load_test.jpg": 3.0}
if last_check is not None and SHOTS.exists():
    p = last_check
    for i, (name, caption) in enumerate(evidence, start=1):
        if not (SHOTS / name).exists():
            continue
        img = after(p, "")
        img.paragraph_format.alignment = 1
        img.paragraph_format.left_indent = img.paragraph_format.first_line_indent = None
        img.add_run().add_picture(str(SHOTS / name), width=Inches(WIDTH.get(name, 3.2)))
        p = after(img, f"Fig. A{i}. {caption}", like=img)
        for r in p.runs:
            r.font.size = Pt(8)

doc.save(OUT)


def pick(r):
    return {k: (None if pd.isna(r[k]) else float(r[k])) for k in
            ("threshold", "hit_rate", "error_rate", "false_hit_rate", "p50_ms", "p95_ms", "llm_calls", "cost_usd", "cost_saved_usd")}


summary = {
    "n_test": t["n_queries"], "n_val": v["n_queries"], "oracle_test": t["oracle_hit_rate"],
    "n_pairs": meta["n_pairs"], "n_questions": meta["n_questions"],
    "instance_type": itype, "az": az, "embed_s": emb_s, "experiments_s": exp_s,
    "single_query_ms": {m: timing[m]["single_query_ms"] for m in timing},
    "models": {m: {k: pick(R[m][k]) for k in R[m]} for m in R},
    "sweep": {m: [pick(r) for _, r in df[(df.embedding_model == m) & (df.method == "static")].sort_values("threshold").iterrows()] for m in R},
    "proposed": {m: [dict(pick(r), target=float(r.target_error)) for _, r in df[(df.embedding_model == m) & (df.method == "proposed+guard")].sort_values("target_error").iterrows()] for m in R},
    "met": met,
    "load": load.to_dict("records") if load is not None else [],
}
(HERE / "summary.json").write_text(json.dumps(summary, indent=2))
left = [p.text for p in doc.paragraphs if re.search(r"\[(Enter|Describe|Insert|Student|e\.g\.)", p.text)]
print("saved", OUT)
print("still to fill by the team:", sorted(set(TODO)))
print("template placeholders left:", left)
