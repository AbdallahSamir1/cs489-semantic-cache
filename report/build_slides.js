// Build the Phase 2 presentation from report/summary.json (written by build_report.py).
//   node report/build_slides.js        (needs pptxgenjs: npm install pptxgenjs)
// Slide order follows the structure required by Dr. Rabab Nabawy's email (15 sections, 15-20 slides).
// Console screenshots come from report/screenshots (git-ignored: account id, ARNs, IPs), so the
// generated .pptx is git-ignored as well and submitted directly.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const ROOT = path.join(HERE, "..");
const SHOTS = path.join(HERE, "screenshots");
const S = JSON.parse(fs.readFileSync(path.join(HERE, "summary.json"), "utf8"));
const MINI = "all-MiniLM-L6-v2", BGE = "bge-small-en-v1.5";
const M = S.models[MINI], B = S.models[BGE];
const pct = (x, d = 1) => (100 * x).toFixed(d);

const THEME = {
  name: "Semantic Cache",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1F24", lt1: "FFFFFF", dk2: "0B2545", lt2: "EEF3F8",
    accent1: "13A89E", accent2: "F4A259", accent3: "E4572E", accent4: "5B6C8F",
    accent5: "8DA9C4", accent6: "2E7D32", hlink: "13A89E", folHlink: "5B6C8F",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.title = "Calibrated-Threshold Semantic Caching on AWS";
pres.author = "CS489 Team 52";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 1.6, w: 11.9, h: 1.8, fontSize: 44, bold: true, color: C.background1, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 3.6, w: 11.9, h: 3.4, fontSize: 18, color: C.background2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.3, w: 12.1, h: 0.85, fontSize: 32, bold: true, color: C.text2, valign: "middle" }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent4 },
});

const notes = (s, t) => s.addNotes(t);
const box = (s, x, y, w, h, fill, name) =>
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
const txt = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontSize: 16, color: C.text1, margin: 0.08, valign: "top" }, o));
const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } });
const bullets = (items, extra = {}) => items.map((t, i) => ({ text: t, options: Object.assign({ bullet: true, breakLine: i < items.length - 1 }, extra) }));
function stat(s, x, y, w, big, label, color, name, h = 1.9) {
  box(s, x, y, w, h, C.background2, name);
  txt(s, big, { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: h * 0.5, fontSize: big.length > 9 ? 30 : 40, bold: true, color, fontFace: THEME.headFontFace, valign: "middle", objectName: name + " value" });
  txt(s, label, { x: x + 0.2, y: y + h * 0.58, w: w - 0.4, h: h * 0.38, fontSize: 14, color: C.text1, objectName: name + " label" });
}
function circle(s, x, y, label, color, name, d = 0.55) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { color }, objectName: name });
  txt(s, label, { x, y, w: d, h: d, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, objectName: name + " label" });
}
function card(s, x, y, w, h, title, body, name, dark = false, size = 14) {
  box(s, x, y, w, h, dark ? C.text2 : C.background2, name);
  txt(s, title, { x: x + 0.2, y: y + 0.12, w: w - 0.4, h: 0.45, fontSize: 18, bold: true, color: dark ? C.background1 : C.text2, fontFace: THEME.headFontFace, objectName: name + " title" });
  txt(s, body, { x: x + 0.2, y: y + 0.6, w: w - 0.4, h: h - 0.7, fontSize: size, color: dark ? C.background1 : C.text1, paraSpaceAfter: 4, objectName: name + " body" });
}
// Console screenshot with a thin frame and a caption; skipped (with a note) when the file is missing.
const SIZE = {};
function shot(s, file, x, y, w, caption, name) {
  const f = path.join(SHOTS, file);
  const [pw, ph] = SIZE[file];
  const h = w * ph / pw;
  if (fs.existsSync(f)) {
    s.addImage({ path: f, x, y, w, h, objectName: name, altText: caption, line: { color: HEX.accent5, width: 0.75 } });
  } else {
    box(s, x, y, w, h, C.background2, name);
    txt(s, `[screenshot ${file}]`, { x, y, w, h, align: "center", valign: "middle", fontSize: 12, color: C.accent4 });
  }
  if (caption) txt(s, caption, { x, y: y + h + 0.03, w, h: 0.35, fontSize: 11, color: C.accent4, objectName: name + " caption" });
  return y + h;
}
Object.assign(SIZE, {
  "05_ec2_iam_role_imdsv2.jpg": [1600, 744], "06_security_group.jpg": [1600, 727], "16_service_swagger_docs.jpg": [1138, 860],
  "20_asg_scale_out.jpg": [1127, 725], "21_cloudwatch_dashboard.jpg": [1127, 725], "22_target_group_3_healthy.jpg": [1127, 725],
  "23_vpc_resource_map.jpg": [1014, 242], "08_s3_prefixes_ls.jpg": [1150, 157],
});
const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt" };
const tableOpts = (o) => Object.assign({ fontSize: 12, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: HEX.accent5 }, fill: { color: HEX.lt1 }, valign: "middle", margin: 0.05 }, o);

// ================================================================ 1 title and team
pres.addSection({ title: "1 Title" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "1 Title" });
s.addText("Calibrated-Threshold Semantic Caching on AWS", { placeholder: "title" });
s.addText([
  { text: "Cutting LLM cost and latency without returning wrong answers", options: { breakLine: true, italic: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Team 52: Youssef Gamal · Ahmed Walid · Lydia Wagdi · Abdallah Samir", options: { breakLine: true } },
  { text: "CS489 Cloud Computing, Project 4 · Supervised by Dr. Rabab Nabawy", options: { breakLine: true } },
  { text: "MSA University, Faculty of Computer Science" },
], { placeholder: "body" });
notes(s, "Project 4 from the course list: semantic caching for cloud-hosted LLM applications. We built a cache service, ran every experiment on AWS, and also deployed a scalable version with CloudFormation. 10 minutes, then questions.");

// ================================================================ 2 problem, objectives, motivation
pres.addSection({ title: "2 Problem" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "2 Problem" });
s.addText("Problem, objectives and motivation", { placeholder: "title" });
stat(s, 0.6, 1.35, 3.8, "~900 ms", "per LLM call, paid again for every repeated question", C.accent3, "stat latency", 1.6);
stat(s, 4.75, 1.35, 3.8, pct(S.oracle_test) + "%", "of test queries repeat an earlier question in other words", C.accent1, "stat repeats", 1.6);
stat(s, 8.9, 1.35, 3.8, "0.995", "similarity of two questions with opposite answers", C.accent2, "stat trap", 1.6);
card(s, 0.6, 3.2, 5.9, 3.55, "Problem and motivation", bullets([
  "A semantic cache returns a stored answer when a new prompt is similar enough to an old one",
  "The similarity threshold is a guess: low gives wrong answers, high saves nothing",
  "“Celsius to Fahrenheit” vs “Fahrenheit to Celsius”: same words, different answers",
]), "problem card");
card(s, 6.8, 3.2, 5.9, 3.55, "Objectives", bullets([
  "Build a semantic cache service and run all experiments on AWS",
  "Replace the fixed threshold with one calibrated to an error target",
  "Compare hit rate, wrong answers, latency and cost with the baselines",
  "Serve it with load balancing, Auto Scaling and monitoring",
]), "objectives card", true);
notes(s, "LLM apps pay per call and wait about a second. Users repeat questions in other words, so answers can be reused, but a wrong reuse is worse than no cache. The objective is a cache whose wrong-answer rate is chosen, not guessed.");

// ================================================================ 3 related work and gap
pres.addSection({ title: "3 Related work" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "3 Related work" });
s.addText("Related work and research gap", { placeholder: "title" });
s.addTable([
  [hdr("Work"), hdr("What it does"), hdr("What is missing for us")],
  ["vCache [1] (ICLR 2026)", "Learns a threshold per cached prompt with a user-set error bound", "Needs an online labelling signal at run time"],
  ["Gill et al. [2]", "Fine-tunes small embedding models for caching (incl. Quora)", "No hit rate, error and cost of a running cache"],
  ["Couturier et al. [3]", "Caches summaries for document QA", "Shows the right threshold changes per dataset"],
  ["Baral et al. [4]", "Operational study of semantic caching", "Offline-tuned thresholds lose accuracy when deployed"],
  ["Singh [5]", "Production cache for NL-to-code with real costs", "Private data, fixed design"],
], tableOpts({ x: 0.6, y: 1.35, w: 12.1, colW: [2.6, 4.9, 4.6], fontSize: 14, rowH: 0.55, objectName: "related work table" }));
box(s, 0.6, 5.0, 12.1, 1.75, C.text2, "gap card");
txt(s, [
  { text: "Gap we address: ", options: { bold: true } },
  { text: "most caches use one fixed threshold with no measured error guarantee. We keep one global threshold (no extra model, no online labels) but pick it on a validation stream with a 95% Wilson bound on the error among hits, add a number guard, and evaluate it end to end on AWS." },
], { x: 0.9, y: 5.15, w: 11.5, h: 1.45, fontSize: 17, color: C.background1, valign: "middle" });
notes(s, "We borrow the idea of an error bound from vCache but keep the static cache most deployments use: one threshold, picked once, no labels at run time. Full references on the last slide.");

// ================================================================ 4 dataset
pres.addSection({ title: "4 Dataset" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "4 Dataset" });
s.addText("Dataset: Quora Question Pairs", { placeholder: "title" });
s.addTable([
  [hdr("Item"), hdr("Value")],
  ["Source", "sentence-transformers/quora-duplicates, Hugging Face [6]"],
  ["Size", `${S.n_pairs.toLocaleString("en-US")} pairs, ${S.n_questions.toLocaleString("en-US")} distinct questions (~20 MB)`],
  ["Labels", "duplicate / not duplicate → grouped into duplicate clusters"],
  ["Streams", `validation ${S.n_val.toLocaleString("en-US")} · test ${S.n_test.toLocaleString("en-US")} queries, disjoint clusters`],
  ["Best possible hit rate", `${pct(S.oracle_test)}% of test queries (earlier duplicate seen)`],
  ["Stored in", "s3://…/raw, processed, embeddings, results"],
], tableOpts({ x: 0.6, y: 1.35, w: 7.0, colW: [2.1, 4.9], fontSize: 14, rowH: 0.62, objectName: "dataset table" }));
const prep = [
  ["Download", "parquet from Hugging Face, on EC2"],
  ["Deduplicate", "one id per distinct question text"],
  ["Cluster", "union-find over duplicate pairs = ground truth"],
  ["Split", "clusters hashed to validation or test"],
  ["Stream", "40% duplicate pairs + similar-but-different traps"],
  ["Embed", "MiniLM [7] and bge-small [8], 384-d vectors"],
];
prep.forEach(([h, d], i) => {
  const y = 1.4 + i * 0.88;
  circle(s, 8.0, y, String(i + 1), i === 2 ? C.accent3 : C.accent1, `prep step ${i + 1}`, 0.5);
  txt(s, [{ text: h, options: { bold: true, breakLine: true } }, { text: d, options: { fontSize: 13, color: C.accent4 } }],
    { x: 8.65, y: y - 0.1, w: 4.1, h: 0.85, fontSize: 15, objectName: `prep text ${i + 1}` });
});
txt(s, "A cache hit is correct when the stored question is in the same duplicate cluster. Seed 42; the EC2 run gave byte-identical streams (same MD5) to a local run.",
  { x: 0.6, y: 6.0, w: 7.0, h: 0.8, fontSize: 13, color: C.accent4, objectName: "dataset note" });
notes(s, "Quora is short questions with human duplicate labels. Clusters matter: if A=B and B=C then A, B and C are one cluster. Validation and test never share a cluster, so the threshold is chosen without seeing test questions.");

// ================================================================ 5 methodology
pres.addSection({ title: "5 Methodology" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "5 Methodology" });
s.addText("Methodology: baseline vs. proposed", { placeholder: "title" });
card(s, 0.6, 1.35, 5.8, 3.95, "Baseline: static threshold", bullets([
  "Hit if cosine similarity ≥ 0.85 (a common default)",
  "Same number for every model and dataset",
  "Also compared: no cache, exact-match cache",
  "Swept 0.50 → 0.98 to draw the trade-off",
]), "baseline card", false, 16);
card(s, 6.9, 1.35, 5.8, 3.95, "Proposed: calibrated threshold", bullets([
  "Replay the validation stream for each threshold τ",
  "Keep the lowest τ whose 95% Wilson upper bound on error among hits ≤ target ε",
  "Number guard: no hit if the questions contain different numbers",
  "τ* is fixed, then used unchanged on the test stream",
]), "proposed card", true, 16);
box(s, 0.6, 5.5, 12.1, 1.25, C.background2, "formula");
txt(s, [
  { text: "τ* = min { τ : hits(τ) ≥ 30  and  WilsonUpper(errors(τ), hits(τ)) ≤ ε }", options: { bold: true, breakLine: true, fontFace: "Cambria" } },
  { text: "Lowest threshold = most hits that still respect the error budget. No extra model, no labels at run time.", options: { fontSize: 14, color: C.accent4 } },
], { x: 0.9, y: 5.6, w: 11.5, h: 1.05, fontSize: 18, valign: "middle" });
notes(s, "The Wilson bound is an upper confidence limit for a proportion, so with few hits it stays cautious. Grid: 0.60 to 0.998. Target used in the main result: 15%.");

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "5 Methodology" });
s.addText("Implementation details", { placeholder: "title" });
s.addImage({ path: path.join(ROOT, "cache-project", "docs", "architecture.png"), x: 0.6, y: 1.3, w: 7.6, h: 4.12, objectName: "service diagram", altText: "Service: client, FastAPI on EC2 with embedder, FAISS cache and LLM backend; S3 bucket" });
const flow = [
  ["1", "Embed the query", "MiniLM or bge-small on CPU"],
  ["2", "Search the cache", "FAISS exact inner-product index"],
  ["3", "Hit: answer now", "no LLM call, milliseconds"],
  ["4", "Miss: call the LLM", "store the answer for next time"],
];
flow.forEach(([n, h, d], i) => {
  const y = 1.4 + i * 1.02;
  circle(s, 8.6, y, n, i === 3 ? C.accent3 : C.accent1, `flow step ${n}`);
  txt(s, [{ text: h, options: { bold: true, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.accent4 } }],
    { x: 9.3, y: y - 0.08, w: 3.5, h: 0.9, fontSize: 16, objectName: `flow text ${n}` });
});
box(s, 0.6, 5.65, 12.1, 1.15, C.background2, "tech stack");
txt(s, [
  { text: "Stack: ", options: { bold: true } },
  { text: "Python 3.12 · FastAPI + uvicorn · FAISS · sentence-transformers (CPU PyTorch) · boto3 · pytest (38 tests pass on EC2). " },
  { text: "Endpoints: ", options: { bold: true } },
  { text: "/ask /stats /strategy /reset /warm /health. Code: github.com/AbdallahSamir1/cs489-semantic-cache" },
], { x: 0.9, y: 5.72, w: 11.5, h: 1.0, fontSize: 15, valign: "middle" });
notes(s, "One engine with a lock, four strategies behind one interface (none, exact, static, proposed); /strategy switches live without a restart. The LLM backend runs in replay mode: simulated ~900 ms latency and assumed token prices; Anthropic/OpenAI backends exist behind a hard spend cap but were not called.");

// ================================================================ 6 cloud services
pres.addSection({ title: "6 Cloud services" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "6 Cloud services" });
s.addText("Cloud platform (AWS, us-east-1) and services used", { placeholder: "title" });
s.addTable([
  [hdr("Service"), hdr("Model"), hdr("Used for"), hdr("Why this, not the alternative")],
  ["Amazon EC2", "IaaS", "cache service, pipeline, experiments", "vs Lambda: model + FAISS index stay in memory; jobs run > 15 min"],
  ["Amazon S3", "Storage (managed)", "raw, processed, embeddings, results, logs", "vs EBS / RDS: plain files, no schema, cheap, versioned, shared"],
  ["Amazon VPC + SGs", "IaaS (network)", "default VPC; custom VPC for the stack", "private subnets keep instances off the internet"],
  ["Elastic Load Balancing (ALB)", "Managed (PaaS)", "one URL, spreads /ask over instances", "vs NLB: HTTP health checks on /health (layer 7)"],
  ["EC2 Auto Scaling", "IaaS feature", "2–3 instances in 2 AZs", "vs one fixed instance: follows load, replaces failures"],
  ["Amazon CloudWatch", "Managed (SaaS)", "logs, metrics, dashboard, alarms", "vs Prometheus/Grafana: nothing to host"],
  ["AWS CloudFormation", "IaC (managed)", "creates the whole stack from one file", "vs Terraform: native to AWS, no state file to keep"],
  ["Lambda + EventBridge", "Serverless", "stop the idle instance every 15 min", "vs cron on a server: no server, costs cents"],
  ["AWS IAM", "Security service", "user per student, instance roles", "no access keys on machines or in code"],
  ["No RDS / DynamoDB", "–", "cache is an in-memory vector index", "a database adds a network hop to every lookup"],
], tableOpts({ x: 0.6, y: 1.25, w: 12.1, colW: [2.45, 1.75, 3.6, 4.3], fontSize: 12, rowH: 0.5, objectName: "services table" }));
notes(s, "Service models: EC2, VPC and Auto Scaling are IaaS; S3, the load balancer, CloudWatch and CloudFormation are managed services we only configure; Lambda and EventBridge are serverless. EC2 over Lambda: loading the embedding model and keeping the FAISS index in memory needs a long-running process, and the pipeline runs longer than Lambda's 15-minute limit. No database: the cache must answer in milliseconds; S3 is only for data and results.");

// ================================================================ 7 architecture
pres.addSection({ title: "7 Architecture" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "7 Architecture" });
s.addText("Architecture 1: experiment deployment", { placeholder: "title" });
s.addImage({ path: path.join(HERE, "aws_architecture.png"), x: 1.75, y: 1.2, w: 9.83, h: 5.72, objectName: "aws architecture diagram",
  altText: "AWS architecture: region us-east-1, default VPC, AZ us-east-1b, public subnet, security group, EC2 semcache-main with EBS, internet gateway, S3 bucket, IAM role and users, Billing" });
notes(s, "Follow the numbers: (1) the instance downloads Quora from Hugging Face, (2)(3) boto3 writes raw, processed, embeddings and results to S3, (4) we call /ask and /stats on 8000, (5) the instance gets temporary credentials from its role. Official AWS icons, drawn in draw.io.");

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "7 Architecture" });
s.addText("Architecture 2: scalable stack (CloudFormation)", { placeholder: "title" });
s.addImage({ path: path.join(HERE, "aws_architecture_stack.png"), x: 1.75, y: 1.2, w: 9.83, h: 5.72, objectName: "scalable stack diagram",
  altText: "CloudFormation stack: custom VPC 10.20.0.0/16 with public and private subnets in two AZs, internet gateway, NAT gateway, Application Load Balancer, Auto Scaling group, CloudWatch, SNS, EventBridge and Lambda" });
notes(s, "Clients reach the ALB on port 80 (1); it forwards to healthy instances on 8000 (2); private instances go out only through the NAT gateway (3); the CloudWatch agent ships logs and memory (4); target tracking adds an instance above 600 requests per instance per minute (5); EventBridge runs the Lambda that stops the idle experiment instance (6).");

// ================================================================ 8 deployment and live demo
pres.addSection({ title: "8 Deployment" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "8 Deployment" });
s.addText("Deployment and live demo", { placeholder: "title" });
card(s, 0.6, 1.3, 6.4, 1.75, "Experiment instance: scripted deploy", bullets([
  "deploy_ec2.ps1 copies the code; remote_start.sh starts uvicorn",
  "run_pipeline.sh runs every step and uploads outputs to S3",
], { fontSize: 14 }), "deploy manual");
card(s, 0.6, 3.2, 6.4, 1.75, "Scalable stack: Infrastructure as Code", bullets([
  "aws cloudformation deploy … one command from CloudShell, ~6 min",
  "instances install the service from GitHub at boot; delete-stack after use",
], { fontSize: 14 }), "deploy iac", true);
box(s, 0.6, 5.1, 6.4, 1.7, C.background2, "demo steps");
txt(s, [
  { text: "Live demo", options: { bold: true, fontSize: 17, color: C.text2, breakLine: true } },
  { text: "URLs: http://<EC2-IP>:8000/docs and http://<ServiceUrl>/stats", options: { breakLine: true, fontFace: "Courier New", fontSize: 13 } },
  { text: "New question (miss, ~900 ms) → same again (hit, ms) → paraphrase at 0.94: hit with static, miss with proposed → /stats", options: { fontSize: 14 } },
], { x: 0.85, y: 5.18, w: 5.9, h: 1.55 });
shot(s, "16_service_swagger_docs.jpg", 7.35, 1.3, 5.35, "The running service on EC2: FastAPI docs page (/docs) with all endpoints", "swagger screenshot");
notes(s, "Demo script: python scripts/demo.py --url http://<EC2-IP>:8000 --show-failure, then again with --strategy proposed --threshold 0.97. The stack URL is the ServiceUrl output of the CloudFormation stack; we recreate the stack on the day (it is deleted between uses to save cost). No CI/CD: the experiment instance is deployed by scripts, the scalable stack by IaC.");

// ================================================================ 9 security
pres.addSection({ title: "9 Security" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "9 Security" });
s.addText("Security", { placeholder: "title" });
const SW = 3.95, SH = 2.65;
card(s, 0.6, 1.3, SW, SH, "IAM, least privilege", bullets([
  "One IAM user per student, no root use",
  "EC2 role: list + get/put on our bucket only",
  "Stack role: SSM, own log group, metrics",
  "Lambda: StopInstances on one tagged instance",
], { fontSize: 13 }), "sec iam", false, 13);
card(s, 0.6 + SW + 0.2, 1.3, SW, SH, "Encryption", bullets([
  "At rest: S3 SSE-S3 + versioning; stack EBS volumes encrypted",
  "In transit: S3, Hugging Face and GitHub over HTTPS",
  "Demo API is plain HTTP (HTTPS needs a domain + ACM certificate)",
], { fontSize: 13 }), "sec enc", false, 13);
card(s, 0.6, 1.3 + SH + 0.2, SW, SH, "Network", bullets([
  "Experiment SG: SSH 22 from one team IP /32; 8000 open for the demo",
  "Stack: private subnets, no public IP, no SSH",
  "Port 8000 only from the ALB security group; outbound via NAT",
], { fontSize: 13 }), "sec net", false, 13);
card(s, 0.6 + SW + 0.2, 1.3 + SH + 0.2, SW, SH, "Secrets", bullets([
  "No access keys: instance role + IMDSv2 give temporary credentials",
  "LLM keys only from environment variables, with a spend cap (HTTP 503)",
  ".pem and credential files are git-ignored",
], { fontSize: 13 }), "sec secrets", true, 13);
let yb = shot(s, "05_ec2_iam_role_imdsv2.jpg", 9.0, 1.3, 3.7, "Instance role attached, IMDSv2 required", "iam screenshot");
shot(s, "06_security_group.jpg", 9.0, yb + 0.55, 3.7, "Security group semcache-sg", "sg screenshot");
notes(s, "Least privilege means each identity can do only its job: the experiment instance can only touch its bucket, the stack instances only write their own logs, and the Lambda can only stop one instance. Honest gap: the demo endpoint is HTTP, not HTTPS.");

// ================================================================ 10 scalability, reliability, monitoring
pres.addSection({ title: "10 Scalability" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "10 Scalability" });
s.addText("Scalability and reliability: Auto Scaling under load", { placeholder: "title" });
const scal = fs.readFileSync(path.join(ROOT, "cache-project", "results", "alb_scaling_test.csv"), "utf8").trim().split(/\r?\n/).slice(1)
  .map((l) => { const [t, r, e, p] = l.split(","); return { t: t.slice(0, 5), rps: +r, err: +e, p95: +p }; });
const total = Math.round(scal.reduce((a, r) => a + 30 * r.rps, 0)), errs = scal.reduce((a, r) => a + r.err, 0);
s.addChart(pres.charts.LINE, [
  { name: "Requests per second", labels: scal.map((r) => r.t), values: scal.map((r) => r.rps) },
], Object.assign({
  x: 0.6, y: 1.3, w: 8.0, h: 5.45, chartColors: [HEX.accent1], lineSize: 3, lineDataSymbolSize: 6,
  showTitle: true, title: "Load balancer throughput, 15-minute test from CloudShell (32 threads)", titleFontSize: 14, titleColor: HEX.dk2,
  catAxisTitle: "time (UTC), 30 s steps", showCatAxisTitle: true, valAxisTitle: "requests / s", showValAxisTitle: true, valAxisMinVal: 0,
  catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.dk1, valGridLine: { color: "D9E2EC", size: 0.5 }, catGridLine: { style: "none" },
  catAxisLabelFrequency: 4, showLegend: false, objectName: "scaling throughput chart",
}, chartText));
stat(s, 9.0, 1.3, 3.7, "2 → 3", "instances: target tracking at 600 requests per instance per minute", C.accent1, "stat instances", 1.7);
stat(s, 9.0, 3.15, 3.7, "185 → 270", `requests/s; ${total.toLocaleString("en-US")} requests, ${errs} failed`, C.accent4, "stat throughput", 1.7);
card(s, 9.0, 5.0, 3.7, 1.75, "Availability", "2 AZs · min 2 instances · the ALB health check replaces unhealthy instances", "availability card", false, 13);
notes(s, "Two instances took about 11,000 requests per minute, far above the 600 target, so the alarm fired after about 4 minutes and the group launched a third instance. Once it passed /health, throughput rose from about 185 to 270 requests per second and p95 fell from about 375 to 330 ms. Most requests were cache hits from a pool of 16 questions, so this tests the serving path, not the LLM.");

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "10 Scalability" });
s.addText("Monitoring and logging: CloudWatch (console evidence)", { placeholder: "title" });
shot(s, "21_cloudwatch_dashboard.jpg", 0.6, 1.25, 7.9, "CloudWatch dashboard during the test: requests, p95, instances 2 → 3, CPU, memory, 5xx, service log", "dashboard screenshot");
yb = shot(s, "20_asg_scale_out.jpg", 8.8, 1.25, 3.9, "Auto Scaling activity: alarm raised capacity 2 → 3", "asg screenshot");
shot(s, "22_target_group_3_healthy.jpg", 8.8, yb + 0.45, 3.9, "Target group: 3 healthy targets", "tg screenshot");
notes(s, "Logs: the CloudWatch agent ships the service log and setup log to /semcache/<stack>; metrics: ALB requests and p95, healthy hosts, CPU and memory. Alarms: CPU above 70% for 3 minutes, unhealthy hosts, and the two target-tracking alarms that drive scaling. Optional SNS e-mail.");

// ================================================================ 11 experiments and results
pres.addSection({ title: "11 Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "11 Results" });
s.addText("Experimental setup and evaluation metrics", { placeholder: "title" });
card(s, 0.6, 1.3, 4.6, 5.45, "Setup (all on EC2)", bullets([
  `${S.instance_type}, 2 vCPU, 4 GiB, ${S.az}`,
  `Test stream: ${S.n_test.toLocaleString("en-US")} queries in order, empty cache, a miss stores the query`,
  "Models: MiniLM and bge-small",
  "LLM simulated: ~900 ms log-normal, assumed token prices",
  "Seed 42, one run per setting",
]), "setup card", false, 15);
card(s, 5.45, 1.3, 3.5, 5.45, "Metrics", bullets([
  "Hit rate",
  "Error among hits (trust in a returned answer)",
  "False-hit rate (wrong answers per query)",
  "p50 / p95 latency",
  "LLM calls and cost saved",
]), "metrics card", true, 15);
stat(s, 9.2, 1.3, 3.5, `${S.single_query_ms[MINI].toFixed(1)} ms`, "to embed one query (MiniLM, CPU)", C.accent1, "stat embed", 1.7);
const L = S.load || [];
stat(s, 9.2, 3.175, 3.5, L.length ? `${Math.round(L[0].hit_p50_ms)} ms` : "~13 ms", "answer on a cache hit (p50)", C.accent1, "stat hit", 1.7);
stat(s, 9.2, 5.05, 3.5, L.length ? `${Math.round(L[0].miss_p50_ms)} ms` : "~914 ms", "answer on a miss (waits for the LLM)", C.accent3, "stat miss", 1.7);
notes(s, "Error targets tried: 5, 10, 15, 20 and 30%. Thresholds chosen on validation, measured on test. Embedding and lookup times are real measurements on the instance; only the LLM is simulated.");

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "11 Results" });
s.addText(`Results vs. baseline: ${Math.round(100 * (1 - M.prop.error_rate / M.static.error_rate))}% fewer wrong hits`, { placeholder: "title" });
stat(s, 0.6, 1.3, 3.8, `${pct(M.static.error_rate)}% → ${pct(M.prop.error_rate)}%`, "error among hits (MiniLM, static 0.85 → proposed)", C.accent1, "stat error", 1.75);
stat(s, 4.75, 1.3, 3.8, `${pct(M.static.false_hit_rate, 2)}% → ${pct(M.prop.false_hit_rate, 2)}%`, "of all users get a wrong answer", C.accent1, "stat false hits", 1.75);
stat(s, 8.9, 1.3, 3.8, `${pct(M.static.hit_rate)}% → ${pct(M.prop.hit_rate)}%`, "hit rate: the price of trust", C.accent3, "stat hit rate", 1.75);
const row = (name, r, thr) => [name, pct(r.hit_rate), r.hit_rate ? pct(r.error_rate) : "–", String(Math.round(r.p50_ms)), "$" + r.cost_usd.toFixed(2)];
s.addTable([
  [hdr("Method (test stream)"), hdr("Hit rate %"), hdr("Error among hits %"), hdr("p50 latency ms"), hdr("LLM cost")],
  row("No cache", M.none), row("Exact match", M.exact), row("Baseline: static 0.85", M.static),
  row(`Proposed τ* = ${M.prop.threshold.toFixed(2)} (MiniLM)`, M.prop),
  row("bge-small: static 0.85", B.static), row(`bge-small: proposed τ* = ${B.prop.threshold}`, B.prop),
], tableOpts({ x: 0.6, y: 3.3, w: 12.1, colW: [4.1, 1.8, 2.3, 2.0, 1.9], fontSize: 14, rowH: 0.48, objectName: "results table" }));
notes(s, `Test stream, ${S.n_test} queries, 15% target with the number guard. Lower p50 means more hits; the proposed method has fewer hits, so its median latency and LLM cost are higher than the static baseline: trust is paid in savings.`);

s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "11 Results" });
s.addText("The trade-off, and the error target holds on unseen data", { placeholder: "title" });
const sw = S.sweep[MINI];
s.addChart(pres.charts.LINE, [
  { name: "Hit rate (%)", labels: sw.map((r) => r.threshold.toFixed(2)), values: sw.map((r) => +(100 * r.hit_rate).toFixed(1)) },
  { name: "Error among hits (%)", labels: sw.map((r) => r.threshold.toFixed(2)), values: sw.map((r) => +(100 * r.error_rate).toFixed(1)) },
], Object.assign({
  x: 0.6, y: 1.3, w: 6.0, h: 4.6, chartColors: [HEX.accent1, HEX.accent3], lineSize: 3, lineDataSymbolSize: 6,
  showTitle: true, title: "Static threshold sweep (MiniLM, test)", titleFontSize: 14, titleColor: HEX.dk2,
  catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.dk1, valGridLine: { color: "D9E2EC", size: 0.5 }, catGridLine: { style: "none" },
  catAxisLabelFrequency: 4, showLegend: true, legendPos: "b", legendFontSize: 12, objectName: "threshold sweep chart",
}, chartText));
const pm = S.proposed[MINI], pb = S.proposed[BGE];
const lab = pm.map((r) => `MiniLM ${Math.round(100 * r.target)}%`).concat(pb.map((r) => `bge ${Math.round(100 * r.target)}%`));
s.addChart(pres.charts.BAR, [
  { name: "Target (%)", labels: lab, values: pm.concat(pb).map((r) => +(100 * r.target).toFixed(1)) },
  { name: "Measured on test (%)", labels: lab, values: pm.concat(pb).map((r) => +(100 * r.error_rate).toFixed(1)) },
], Object.assign({
  x: 6.8, y: 1.3, w: 5.9, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent5, HEX.accent1],
  showTitle: true, title: "Error target vs. measured error (test)", titleFontSize: 14, titleColor: HEX.dk2,
  catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 10, valAxisLabelColor: HEX.dk1, valGridLine: { color: "D9E2EC", size: 0.5 }, catGridLine: { style: "none" },
  showLegend: true, legendPos: "b", legendFontSize: 12, objectName: "target vs measured chart",
}, chartText));
const metM = S.met[MINI], metB = S.met[BGE];
box(s, 0.6, 6.05, 12.1, 0.75, C.background2, "tradeoff note");
txt(s, `Every threshold trades hits for errors. Calibration picks the point the target asks for, without test data: the test error stayed under the target in ${metM[0] + metB[0]} of ${metM[1] + metB[1]} settings.`,
  { x: 0.85, y: 6.1, w: 11.6, h: 0.65, fontSize: 15, valign: "middle" });
notes(s, "Left: lowering the threshold gives more hits but many are wrong; at 0.85, " + pct(M.static.error_rate) + "% of hits are wrong with MiniLM. Right: for each target the threshold was chosen on validation; bars show the error then measured on the disjoint test stream.");

// ================================================================ 12 discussion, limitations, future work
pres.addSection({ title: "12 Discussion" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "12 Discussion" });
s.addText("Discussion, limitations and future work", { placeholder: "title" });
card(s, 0.6, 1.3, 3.9, 5.45, "Discussion", bullets([
  "Calibration does not make embeddings smarter; it chooses where on the trade-off the cache runs",
  `The same 0.85 gives ${pct(M.static.error_rate)}% wrong hits with MiniLM and ${pct(B.static.error_rate)}% with bge-small`,
  "The number guard helps, but word-order traps (Celsius ↔ Fahrenheit) still pass",
]), "discussion card", false, 14);
card(s, 4.7, 1.3, 3.9, 5.45, "Limitations", bullets([
  "LLM latency and price are simulated",
  "Quora only; LMSYS-Chat-1M is gated and was not tested",
  "Correctness = Quora duplicate labels (noisy)",
  "One seed; experiments on one instance",
  "Demo endpoint is HTTP, not HTTPS",
]), "limitations card", false, 14);
card(s, 8.8, 1.3, 3.9, 5.45, "Future work", bullets([
  "A real LLM under a spend cap",
  "Test threshold transfer to chat prompts (LMSYS)",
  "Re-ranker or per-entry thresholds for word-order errors",
  "HTTPS with ACM, CI/CD for the stack",
  "Several seeds",
]), "future card", true, 14);
notes(s, "Be ready for: why not lower the threshold (more wrong answers), why Wilson (honest bound with few hits), why EC2 not Lambda (model and index in memory, long jobs), what it costs ($5.74 so far, stack about $0.27/h).");

// ================================================================ 13 team roles
pres.addSection({ title: "13 Team" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "13 Team" });
s.addText("Team roles and individual contributions", { placeholder: "title" });
const team = [
  ["Youssef Gamal", "Dataset", "Dataset preparation, embeddings, dataset table"],
  ["Ahmed Walid", "Cache core", "Baselines, cache core and service tests"],
  ["Lydia Wagdi", "AWS setup", "AWS setup: IAM, S3 bucket, EC2, security group, deployment"],
  ["Abdallah Samir", "Method and results", "Proposed calibrated method, experiments, graphs and report"],
];
team.forEach(([n, r, d], i) => {
  const x = 0.6 + i * 3.08;
  box(s, x, 1.4, 2.85, 3.9, i % 2 ? C.text2 : C.background2, `team card ${i + 1}`);
  circle(s, x + 1.05, 1.65, n.split(" ").map((w) => w[0]).join(""), C.accent1, `team badge ${i + 1}`, 0.75);
  txt(s, [{ text: n, options: { bold: true, fontSize: 19, breakLine: true } }, { text: r, options: { fontSize: 15, italic: true } }],
    { x: x + 0.15, y: 2.55, w: 2.55, h: 0.9, align: "center", color: i % 2 ? C.background1 : C.text2, fontFace: THEME.headFontFace, objectName: `team name ${i + 1}` });
  txt(s, d, { x: x + 0.2, y: 3.55, w: 2.45, h: 2.3, fontSize: 14, align: "center", color: i % 2 ? C.background1 : C.text1, objectName: `team text ${i + 1}` });
});
txt(s, "Every member can explain any part: data, method, AWS setup and results.", { x: 0.6, y: 5.6, w: 12.1, h: 0.5, fontSize: 15, color: C.accent4, align: "center" });
notes(s, "Each member presents their own part; all four attend and answer questions on any part.");

// ================================================================ 14 conclusion
pres.addSection({ title: "14 Conclusion" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "14 Conclusion" });
s.addText("Conclusion", { placeholder: "title" });
s.addText(bullets([
  `A calibrated threshold made the cache trustworthy: wrong answers among hits ${pct(M.static.error_rate)}% → ${pct(M.prop.error_rate)}% (MiniLM)`,
  `The price is a lower hit rate (${pct(M.static.hit_rate)}% → ${pct(M.prop.hit_rate)}%), chosen by an error target instead of a guess`,
  "Everything ran on AWS (EC2 + S3), and the service scales behind a load balancer from a CloudFormation stack",
  "Thank you. Questions?",
]), { placeholder: "body", paraSpaceAfter: 10 });
notes(s, "One-line summary: choose the threshold from data with a guarantee, and the cache stops silently returning wrong answers.");

// ================================================================ 15 references
pres.addSection({ title: "15 References" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "15 References" });
s.addText("References", { placeholder: "title" });
const refs = [
  "L. G. Schroeder et al., “vCache: Verified semantic prompt caching,” ICLR, 2026. arXiv:2502.03771",
  "W. Gill et al., “Advancing semantic caching for LLMs with domain-specific embeddings and synthetic data,” arXiv:2504.02268, 2025",
  "C. Couturier et al., “Semantic caching of contextual summaries for efficient question-answering with language models,” IEEE ICCCN, 2025",
  "A. Baral et al., “Closing the operational gap in semantic caching,” EMNLP Industry Track, 2026. arXiv:2606.19719",
  "H. Singh, “Semantic caching and intent-driven context optimization for multi-agent NL-to-code systems,” arXiv:2601.11687, 2026",
  "Quora Question Pairs (sentence-transformers/quora-duplicates), Hugging Face",
  "W. Wang et al., “MiniLM: Deep self-attention distillation …,” NeurIPS, 2020",
  "S. Xiao et al., “C-Pack: Packed resources for general Chinese embeddings,” SIGIR, 2024 (bge-small-en-v1.5)",
  "M. Douze et al., “The Faiss library,” arXiv:2401.08281, 2024",
  "E. B. Wilson, “Probable inference, the law of succession, and statistical inference,” JASA, vol. 22, 1927",
  "Amazon Web Services documentation: EC2, S3, Elastic Load Balancing, EC2 Auto Scaling, CloudFormation, CloudWatch, 2026",
];
txt(s, refs.map((r, i) => ({ text: `[${i + 1}]  ${r}`, options: { breakLine: i < refs.length - 1 } })),
  { x: 0.6, y: 1.25, w: 12.1, h: 5.6, fontSize: 13, paraSpaceAfter: 5, objectName: "reference list" });
notes(s, "Same references as the report.");

pres.writeFile({ fileName: path.join(HERE, "CS489_Phase2_Presentation.pptx") }).then(async (f) => {
  try {
    const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
    await applyTheme(f, THEME);
  } catch (e) { console.log("theme not applied:", e.message); }
  console.log("saved", f);
});
