// Build the Phase 2 presentation from report/summary.json (written by build_report.py).
//   node report/build_slides.js        (needs pptxgenjs: npm install pptxgenjs)
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const HERE = __dirname;
const ROOT = path.join(HERE, "..");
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
pres.author = "CS489 Team";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 2.0, w: 11.9, h: 1.8, fontSize: 44, bold: true, color: C.background1, valign: "bottom" }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 4.0, w: 11.9, h: 2.6, fontSize: 18, color: C.background2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 34, bold: true, color: C.text2, valign: "middle" }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent4 },
});

const notes = (s, t) => s.addNotes(t);
const box = (s, x, y, w, h, fill, name) =>
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
const txt = (s, text, o) => s.addText(text, Object.assign({ isTextBox: true, fontSize: 16, color: C.text1, margin: 0.08, valign: "top" }, o));
function stat(s, x, y, w, big, label, color, name) {
  box(s, x, y, w, 1.9, C.background2, name);
  txt(s, big, { x: x + 0.2, y: y + 0.2, w: w - 0.4, h: 0.95, fontSize: big.length > 9 ? 30 : 44, bold: true, color, fontFace: THEME.headFontFace, valign: "middle", objectName: name + " value" });
  txt(s, label, { x: x + 0.2, y: y + 1.15, w: w - 0.4, h: 0.65, fontSize: 14, color: C.text1, objectName: name + " label" });
}
function circle(s, x, y, label, color, name) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.55, h: 0.55, fill: { color }, line: { color }, objectName: name });
  txt(s, label, { x, y, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0, objectName: name + " label" });
}
const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt" };

// ---------------------------------------------------------------- 1 title
pres.addSection({ title: "Opening" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
s.addText("Calibrated-Threshold Semantic Caching on AWS", { placeholder: "title" });
s.addText([
  { text: "Cutting LLM cost and latency without returning wrong answers", options: { breakLine: true, italic: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Youssef Gamal · Ahmed Walid · Lydia Wagdi · Abdallah Samir", options: { breakLine: true } },
  { text: "CS489 Cloud Computing – Phase 2 · Supervised by Dr. Rabab Nabawy" },
], { placeholder: "body" });
notes(s, "Project 4 from the course list: semantic caching for cloud-hosted LLM applications. Phase 2 = working prototype on AWS, baseline vs proposed, genuine results.");

// ---------------------------------------------------------------- 2 problem
pres.addSection({ title: "Problem" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem" });
s.addText("Every repeated question costs a full LLM call", { placeholder: "title" });
stat(s, 0.6, 1.6, 3.8, "~900 ms", "latency of one LLM call (simulated median)", C.accent3, "stat latency");
stat(s, 4.75, 1.6, 3.8, pct(S.oracle_test) + "%", "of test queries repeat an earlier question in other words", C.accent1, "stat repeats");
stat(s, 8.9, 1.6, 3.8, "0.995", "cosine score between two questions with opposite answers", C.accent2, "stat trap");
box(s, 0.6, 3.9, 12.1, 2.7, C.background2, "trap card");
txt(s, "Why a fixed threshold is risky", { x: 0.9, y: 4.05, w: 11.5, h: 0.5, fontSize: 20, bold: true, color: C.text2, fontFace: THEME.headFontFace });
txt(s, [
  { text: "“How do I convert Celsius to Fahrenheit?”  vs  “How do I convert Fahrenheit to Celsius?”", options: { bullet: true, breakLine: true } },
  { text: "Almost the same words, different answers: a cache at 0.85 returns the wrong one", options: { bullet: true, breakLine: true } },
  { text: "Too low a threshold gives wrong answers; too high a threshold saves nothing", options: { bullet: true } },
], { x: 0.9, y: 4.6, w: 11.5, h: 1.9, fontSize: 17, paraSpaceAfter: 8 });
notes(s, "A semantic cache embeds each prompt and returns the stored answer of the nearest stored prompt if the cosine similarity passes a threshold. The threshold is the whole game.");

// ---------------------------------------------------------------- 3 architecture
pres.addSection({ title: "System" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "System" });
s.addText("What runs on AWS", { placeholder: "title" });
s.addImage({ path: path.join(ROOT, "cache-project", "docs", "architecture.png"), x: 0.6, y: 1.35, w: 8.3, h: 4.5, objectName: "architecture diagram", altText: "Architecture: client, EC2 with embedder, FAISS cache, LLM backend; S3 bucket; LLM API" });
const flow = [
  ["1", "Embed the query", "MiniLM or bge-small on CPU"],
  ["2", "Search the cache", "FAISS index, nearest stored question"],
  ["3", "Hit: answer now", "no LLM call, milliseconds"],
  ["4", "Miss: call the LLM", "store the answer for next time"],
];
flow.forEach(([n, h, d], i) => {
  const y = 1.45 + i * 1.12;
  circle(s, 9.2, y, n, i === 3 ? C.accent3 : C.accent1, `flow step ${n}`);
  txt(s, [{ text: h, options: { bold: true, breakLine: true } }, { text: d, options: { fontSize: 14, color: C.accent4 } }],
    { x: 9.9, y: y - 0.08, w: 2.9, h: 0.95, fontSize: 16, objectName: `flow text ${n}` });
});
txt(s, "Endpoints: /ask · /stats · /strategy · /reset · /warm · /health", { x: 0.6, y: 6.15, w: 12.1, h: 0.45, fontSize: 15, color: C.accent4, objectName: "endpoints" });
notes(s, "One EC2 instance runs the FastAPI service and the whole experiment pipeline; one S3 bucket holds raw data, processed streams, embeddings, results and logs. /strategy switches between none, exact, static and proposed live.");

// ---------------------------------------------------------------- 3b AWS architecture (draw.io, report/build_arch.py)
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "System" });
s.addText("AWS architecture: experiment deployment", { placeholder: "title" });
s.addImage({ path: path.join(HERE, "aws_architecture.png"), x: 1.75, y: 1.25, w: 9.83, h: 5.72, objectName: "aws architecture diagram",
  altText: "AWS architecture: region us-east-1, default VPC, AZ us-east-1b, public subnet, security group semcache-sg, EC2 semcache-main with EBS, internet gateway, S3 bucket, IAM role and users, Billing" });
notes(s, "Everything we deployed: region us-east-1, the default VPC with its internet gateway, one public subnet in us-east-1b, security group semcache-sg (22 and 8000), the EC2 instance with a 29 GB gp3 volume, the S3 bucket, the IAM role used by the instance and one IAM user per member. Follow the numbers: dataset in, S3 writes, API calls, role credentials.");

// ---------------------------------------------------------------- 3c scalable stack (report/build_arch_stack.py)
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "System" });
s.addText("AWS architecture: scalable stack (CloudFormation)", { placeholder: "title" });
s.addImage({ path: path.join(HERE, "aws_architecture_stack.png"), x: 1.75, y: 1.25, w: 9.83, h: 5.72, objectName: "scalable stack diagram",
  altText: "CloudFormation stack: custom VPC 10.20.0.0/16 with public and private subnets in us-east-1a and us-east-1b, internet gateway, NAT gateway, Application Load Balancer, Auto Scaling group of 2-3 EC2 instances, CloudWatch dashboard and alarms, SNS, EventBridge rule and Lambda idle stop" });
notes(s, "One command from CloudShell creates all of this from deploy/cloudformation/semcache-stack.yaml: a custom VPC with a public and a private subnet in two AZs, the ALB in the public subnets, the Auto Scaling group (2 to 3 instances) in the private subnets behind a NAT gateway, no SSH and port 8000 only from the ALB. CloudWatch gets the service log and memory from the agent, shows a dashboard and raises alarms; target tracking scales at 600 requests per instance per minute. EventBridge runs a Lambda every 15 minutes that stops the old experiment instance when it is idle.");

// ---------------------------------------------------------------- 4 AWS services
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "System" });
s.addText("Cloud services and configuration", { placeholder: "title" });
const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } });
s.addTable([
  [hdr("Service"), hdr("Role"), hdr("Configuration")],
  ["Amazon EC2", "Cache service + full pipeline", `${S.instance_type}, 2 vCPU, 4 GiB, Ubuntu 24.04, ${S.az}`],
  ["Amazon S3", "raw/ processed/ embeddings/ results/", "us-east-1, public access blocked, versioning on"],
  ["AWS IAM", "Instance role for S3, one user per student", "semcache-ec2-role, bucket-scoped policy"],
  ["Security group", "Network access", "SSH 22 from one team IP only; 8000 open for the demo"],
  ["VPC (stack)", "Network for the scalable service", "10.20.0.0/16, public + private subnet in 2 AZs, NAT gateway"],
  ["ALB + Auto Scaling", "Spread load, add instances", "HTTP 80 → 8000; 2–3 instances, 600 requests/instance/min"],
  ["CloudWatch", "Logs, metrics, alarms", "dashboard, service log, CPU > 70% and unhealthy-host alarms"],
  ["CloudFormation, Lambda", "Infrastructure as code, idle stop", "one stack; Lambda every 15 min stops the idle instance"],
  ["Billing", "Cost tracking", "$5.74 month-to-date (credits); stack ≈ $0.27/h, deleted after use"],
], { x: 0.6, y: 1.35, w: 12.1, colW: [2.6, 4.0, 5.5], fontSize: 14, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: HEX.accent5 }, rowH: 0.46, fill: { color: HEX.lt1 }, objectName: "services table" });
box(s, 0.6, 6.15, 12.1, 0.8, C.background2, "security note");
txt(s, [
  { text: "No access keys anywhere: ", options: { bold: true } },
  { text: "boto3 uses the instance role. Stack instances have no public IP and no SSH; 8000 only from the ALB." },
], { x: 0.9, y: 6.25, w: 11.5, h: 0.6, fontSize: 15, valign: "middle" });
notes(s, "Lydia set up the account: IAM users per student, the role semcache-ec2-role, the bucket and the instance.");

// ---------------------------------------------------------------- 5 pipeline
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "System" });
s.addText("The data pipeline runs on the instance", { placeholder: "title" });
const steps = [
  ["Download", `Quora: ${S.n_pairs.toLocaleString()} pairs`],
  ["Prepare", "duplicate clusters, disjoint val / test"],
  ["Embed", "2 models, 384-dim vectors"],
  ["Experiment", "baselines, sweep, calibration"],
  ["Store", "S3 + logs for every step"],
];
steps.forEach(([h, d], i) => {
  const x = 0.6 + i * 2.48;
  box(s, x, 1.7, 2.2, 2.2, i === 3 ? C.accent1 : C.background2, `pipeline step ${i + 1}`);
  txt(s, [{ text: h, options: { bold: true, fontSize: 20, breakLine: true } }, { text: d, options: { fontSize: 14 } }],
    { x: x + 0.12, y: 1.85, w: 1.96, h: 1.9, color: i === 3 ? C.background1 : C.text1, objectName: `pipeline text ${i + 1}` });
  if (i < 4) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.22, y: 2.6, w: 0.24, h: 0.4, fill: { color: HEX.accent4 }, line: { color: HEX.accent4 }, objectName: `arrow ${i + 1}` });
});
stat(s, 0.6, 4.4, 3.8, `${S.n_val.toLocaleString()} / ${S.n_test.toLocaleString()}`, "validation / test queries", C.accent1, "stat streams");
stat(s, 4.75, 4.4, 3.8, S.embed_s ? `${Math.round(S.embed_s / 60)} min` : "n/a", "to embed both streams with both models on 2 vCPU", C.accent4, "stat embed");
stat(s, 8.9, 4.4, 3.8, S.experiments_s ? `${Math.round(S.experiments_s / 60)} min` : "n/a", "for all experiments on the instance", C.accent4, "stat experiments");
notes(s, "Seed 42. The streams generated on EC2 were byte-identical to a local run (same MD5), so the preprocessing is reproducible. Ground truth: a hit is correct if the cached question is in the same duplicate cluster.");

// ---------------------------------------------------------------- 6 methods
pres.addSection({ title: "Method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
s.addText("Baseline vs. proposed", { placeholder: "title" });
box(s, 0.6, 1.5, 5.8, 5.0, C.background2, "baseline card");
txt(s, "Baseline: static threshold", { x: 0.9, y: 1.7, w: 5.2, h: 0.5, fontSize: 22, bold: true, color: C.text2, fontFace: THEME.headFontFace });
txt(s, [
  { text: "Hit if cosine ≥ 0.85 (a common default)", options: { bullet: true, breakLine: true } },
  { text: "Same number for every model and dataset", options: { bullet: true, breakLine: true } },
  { text: "Also: no cache, exact-match cache", options: { bullet: true, breakLine: true } },
  { text: "Swept 0.50 → 0.98 to see the trade-off", options: { bullet: true } },
], { x: 0.9, y: 2.35, w: 5.2, h: 3.8, fontSize: 17, paraSpaceAfter: 10 });
box(s, 6.9, 1.5, 5.8, 5.0, C.text2, "proposed card");
txt(s, "Proposed: calibrated threshold", { x: 7.2, y: 1.7, w: 5.2, h: 0.5, fontSize: 22, bold: true, color: C.background1, fontFace: THEME.headFontFace });
txt(s, [
  { text: "Replay the validation stream for each threshold", options: { bullet: true, breakLine: true } },
  { text: "Keep the lowest threshold whose 95% Wilson upper bound on error-among-hits ≤ target", options: { bullet: true, breakLine: true } },
  { text: "Number guard: no hit if the questions contain different numbers", options: { bullet: true, breakLine: true } },
  { text: "Fixed, then used unchanged on the test stream", options: { bullet: true } },
], { x: 7.2, y: 2.35, w: 5.2, h: 3.8, fontSize: 17, paraSpaceAfter: 10, color: C.background1 });
notes(s, "tau* = min { tau : hits(tau) >= 30 and WilsonUpper(errors, hits) <= target }. Lowest = most hits that still respect the error budget. No extra model, no online labels.");

// ---------------------------------------------------------------- 7 main result
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText(`Calibration cuts wrong answers among hits by ${Math.round(100 * (1 - M.prop.error_rate / M.static.error_rate))}%`, { placeholder: "title" });
stat(s, 0.6, 1.5, 3.8, `${pct(M.static.error_rate)}% → ${pct(M.prop.error_rate)}%`, "error among hits (MiniLM, static 0.85 → proposed)", C.accent1, "stat error");
stat(s, 4.75, 1.5, 3.8, `${pct(M.static.false_hit_rate, 2)}% → ${pct(M.prop.false_hit_rate, 2)}%`, "of all users get a wrong answer", C.accent1, "stat false hits");
stat(s, 8.9, 1.5, 3.8, `${pct(M.static.hit_rate)}% → ${pct(M.prop.hit_rate)}%`, "hit rate: the price of trust", C.accent3, "stat hit rate");
s.addChart(pres.charts.BAR, [
  { name: "Hit rate (%)", labels: ["Static 0.85", `Proposed τ*=${M.prop.threshold.toFixed(2)}`], values: [M.static.hit_rate, M.prop.hit_rate].map((x) => +(100 * x).toFixed(1)) },
  { name: "Error among hits (%)", labels: ["Static 0.85", `Proposed τ*=${M.prop.threshold.toFixed(2)}`], values: [M.static.error_rate, M.prop.error_rate].map((x) => +(100 * x).toFixed(1)) },
], Object.assign({
  x: 0.6, y: 3.7, w: 12.1, h: 3.1, barDir: "bar", barGrouping: "clustered", chartColors: [HEX.accent1, HEX.accent3],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelFormatCode: "0.0", catAxisLabelFontSize: 14, valAxisHidden: true,
  valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: true, legendPos: "r", legendFontSize: 13,
  catAxisLabelColor: HEX.dk1, objectName: "main comparison chart",
}, chartText));
notes(s, `Test stream, ${S.n_test} queries, MiniLM, 15% target with guard. bge-small: error ${pct(B.static.error_rate)}% -> ${pct(B.prop.error_rate)}%, hit rate ${pct(B.static.hit_rate)}% -> ${pct(B.prop.hit_rate)}%. Exact match almost never hits on Quora.`);

// ---------------------------------------------------------------- 8 trade-off
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Every threshold is a trade-off", { placeholder: "title" });
const sw = S.sweep[MINI];
s.addChart(pres.charts.LINE, [
  { name: "Hit rate (%)", labels: sw.map((r) => r.threshold.toFixed(2)), values: sw.map((r) => +(100 * r.hit_rate).toFixed(1)) },
  { name: "Error among hits (%)", labels: sw.map((r) => r.threshold.toFixed(2)), values: sw.map((r) => +(100 * r.error_rate).toFixed(1)) },
], Object.assign({
  x: 0.6, y: 1.4, w: 8.0, h: 5.3, chartColors: [HEX.accent1, HEX.accent3], lineSize: 3, lineDataSymbolSize: 7,
  showTitle: true, title: "Static threshold sweep, MiniLM, test stream", titleFontSize: 14, titleColor: HEX.dk2,
  catAxisTitle: "threshold", showCatAxisTitle: true, valAxisTitle: "%", showValAxisTitle: true,
  catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.dk1, valGridLine: { color: "D9E2EC", size: 0.5 }, catGridLine: { style: "none" },
  showLegend: true, legendPos: "b", legendFontSize: 13, objectName: "threshold sweep chart",
}, chartText));
box(s, 9.0, 1.4, 3.7, 5.3, C.background2, "tradeoff takeaways");
txt(s, [
  { text: "Reading the curve", options: { bold: true, fontSize: 20, breakLine: true, color: C.text2 } },
  { text: "Lower threshold: more hits, many wrong", options: { bullet: true, breakLine: true } },
  { text: `At 0.85: ${pct(M.static.error_rate)}% of hits are wrong`, options: { bullet: true, breakLine: true } },
  { text: `Calibration picks τ* = ${M.prop.threshold.toFixed(2)} from validation data for a 15% target`, options: { bullet: true, breakLine: true } },
  { text: "Same 0.85 gives very different errors on another model", options: { bullet: true } },
], { x: 9.2, y: 1.6, w: 3.3, h: 4.9, fontSize: 16, paraSpaceAfter: 10 });
notes(s, "The method doesn't move the curve; it picks the point that meets the error target, without looking at test data.");

// ---------------------------------------------------------------- 9 calibration holds
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("The error target holds on unseen data", { placeholder: "title" });
const pm = S.proposed[MINI], pb = S.proposed[BGE];
const mk = (arr, tag) => arr.map((r) => `${tag} ${Math.round(100 * r.target)}%`);
const labels = mk(pm, "MiniLM").concat(mk(pb, "bge"));
s.addChart(pres.charts.BAR, [
  { name: "Target (%)", labels, values: pm.concat(pb).map((r) => +(100 * r.target).toFixed(1)) },
  { name: "Measured on test (%)", labels, values: pm.concat(pb).map((r) => +(100 * r.error_rate).toFixed(1)) },
], Object.assign({
  x: 0.6, y: 1.4, w: 8.0, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent5, HEX.accent1],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11, dataLabelFormatCode: "0.0", catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12,
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontSize: 13,
  objectName: "target vs measured chart",
}, chartText));
const metM = S.met[MINI], metB = S.met[BGE];
stat(s, 9.0, 1.4, 3.7, `${metM[0] + metB[0]} / ${metM[1] + metB[1]}`, "settings where test error stayed under the target", C.accent1, "stat held");
box(s, 9.0, 3.6, 3.7, 3.1, C.background2, "calibration notes");
txt(s, [
  { text: "Targets of 1–2% were not reachable: too few hits are that clean", options: { bullet: true, breakLine: true } },
  { text: "Strict targets mean high thresholds and few hits", options: { bullet: true } },
], { x: 9.2, y: 3.8, w: 3.3, h: 2.8, fontSize: 16, paraSpaceAfter: 10 });
notes(s, "Thresholds chosen on the validation stream, error measured on the disjoint test stream.");

// ---------------------------------------------------------------- 10 cloud performance
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Measured on the EC2 instance", { placeholder: "title" });
const L = S.load || [];
const hit = L.length ? L[0].hit_p50_ms : null, miss = L.length ? L[0].miss_p50_ms : null;
stat(s, 0.6, 1.5, 3.8, `${S.single_query_ms[MINI].toFixed(1)} ms`, "to embed one query (MiniLM, CPU)", C.accent1, "stat embed ms");
stat(s, 4.75, 1.5, 3.8, hit ? `${Math.round(hit)} ms` : "~14 ms", "answer on a cache hit (p50, in the service)", C.accent1, "stat hit ms");
stat(s, 8.9, 1.5, 3.8, miss ? `${Math.round(miss)} ms` : "~917 ms", "answer on a miss (waits for the LLM)", C.accent3, "stat miss ms");
if (L.length) {
  const rows = [[hdr("Strategy"), hdr("Clients"), hdr("Req/s"), hdr("p50 (ms)"), hdr("p95 (ms)"), hdr("Hit rate")]];
  L.forEach((r) => rows.push([r.strategy + (r.threshold ? ` ${r.threshold}` : ""), String(r.workers), r.throughput_rps.toFixed(2), String(Math.round(r.client_p50_ms)), String(Math.round(r.client_p95_ms)), pct(r.hit_rate) + "%"]));
  s.addTable(rows, { x: 0.6, y: 3.75, w: 12.1, fontSize: 15, color: HEX.dk1, border: { type: "solid", pt: 0.75, color: HEX.accent5 }, rowH: 0.5, fill: { color: HEX.lt1 }, objectName: "load test table" });
  txt(s, `Load test on the instance: ${L[0].n} test queries from repeating clusters (best possible hit rate ${pct(L[0].oracle_hit_rate, 0)}%)`, { x: 0.6, y: 6.55, w: 12.1, h: 0.4, fontSize: 12, color: C.accent4 });
}
notes(s, "LLM latency inside the service is the replay backend (simulated ~900 ms). Throughput grows with concurrent clients because misses mostly wait.");

// ---------------------------------------------------------------- 10b auto scaling test (cache-project/results/alb_scaling_test.csv)
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Auto Scaling under load: 2 → 3 instances", { placeholder: "title" });
const scal = fs.readFileSync(path.join(ROOT, "cache-project", "results", "alb_scaling_test.csv"), "utf8").trim().split(/\r?\n/).slice(1)
  .map((l) => { const [t, r, e, p] = l.split(","); return { t: t.slice(0, 5), rps: +r, err: +e, p95: +p }; });
const total = Math.round(scal.reduce((a, r) => a + 30 * r.rps, 0)), errs = scal.reduce((a, r) => a + r.err, 0);
s.addChart(pres.charts.LINE, [
  { name: "Requests per second", labels: scal.map((r) => r.t), values: scal.map((r) => r.rps) },
], Object.assign({
  x: 0.6, y: 1.4, w: 8.0, h: 5.3, chartColors: [HEX.accent1], lineSize: 3, lineDataSymbolSize: 6,
  showTitle: true, title: "Load balancer throughput, 15-minute test from CloudShell (32 threads)", titleFontSize: 14, titleColor: HEX.dk2,
  catAxisTitle: "time (UTC), 30 s steps", showCatAxisTitle: true, valAxisTitle: "requests / s", showValAxisTitle: true, valAxisMinVal: 0,
  catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.dk1, valGridLine: { color: "D9E2EC", size: 0.5 }, catGridLine: { style: "none" },
  catAxisLabelFrequency: 4, showLegend: false, objectName: "scaling throughput chart",
}, chartText));
stat(s, 9.0, 1.4, 3.7, "185 → 270", "requests/s before and after the 3rd instance joined", C.accent1, "stat throughput");
stat(s, 9.0, 3.5, 3.7, total.toLocaleString("en-US"), `requests, ${errs} failed (${(100 * errs / total).toFixed(3)}%)`, C.accent4, "stat requests");
box(s, 9.0, 5.6, 3.7, 1.1, C.background2, "scaling note");
txt(s, "Alarm fired after ~4 min; p95 fell from ~375 to ~330 ms", { x: 9.2, y: 5.7, w: 3.3, h: 0.9, fontSize: 14, valign: "middle" });
notes(s, "Two instances took about 11,000 requests per minute, far above the 600-per-instance target, so the target-tracking alarm fired and the Auto Scaling group launched a third instance. Once it passed the /health check (about 11:27) throughput rose from about 185 to 270 requests per second. Most requests were cache hits from a pool of 16 questions, so this tests the serving path and the load balancer, not the LLM. Console evidence: activity history, target group with 3 healthy targets, CloudWatch dashboard.");

// ---------------------------------------------------------------- 11 demo
pres.addSection({ title: "Demo" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Demo" });
s.addText("Live demo on the EC2 instance", { placeholder: "title" });
const demo = [
  ["1", "New question", "miss → LLM call, ~900 ms"],
  ["2", "Same question again", "hit, score 1.00, milliseconds"],
  ["3", "“Which city is the capital of France?”", "score 0.94: hit with static, miss with proposed 0.97"],
  ["4", "“What is the capital of Germany?”", "miss, score 0.66 (correct with both)"],
  ["5", "Fahrenheit ↔ Celsius", "0.995: wrong hit with both methods"],
];
demo.forEach(([n, q, r], i) => {
  const y = 1.45 + i * 0.95;
  circle(s, 0.6, y, n, i === 4 ? C.accent3 : C.accent1, `demo step ${n}`);
  txt(s, [{ text: q, options: { bold: true, breakLine: true } }, { text: r, options: { fontSize: 14, color: C.accent4 } }], { x: 1.3, y: y - 0.08, w: 5.5, h: 0.9, fontSize: 16, objectName: `demo text ${n}` });
});
box(s, 7.2, 1.45, 5.5, 4.7, C.text2, "demo commands");
txt(s, [
  { text: "python scripts/demo.py --url http://<EC2-IP>:8000 --show-failure", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "python scripts/demo.py --url http://<EC2-IP>:8000 --strategy proposed --threshold 0.97 --show-failure", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Browser: http://<EC2-IP>:8000/docs  and  /stats", options: { breakLine: true } },
  { text: " ", options: { breakLine: true } },
  { text: "Scalable stack: http://<ServiceUrl>/stats (CloudFormation output)" },
], { x: 7.45, y: 1.65, w: 5.0, h: 4.3, fontSize: 13, color: C.background1, fontFace: "Courier New" });
notes(s, "Run 1: static 0.85 (baseline). Run 2: proposed. Show /stats after each: hit rate, p50 hit vs miss. Be honest: the Celsius/Fahrenheit pair still hits with the proposed threshold; the method reduces errors on the whole stream, it does not fix every pair.");

// ---------------------------------------------------------------- 12 close
pres.addSection({ title: "Close" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Close" });
s.addText("Limitations and next steps", { placeholder: "title" });
s.addText([
  { text: "LLM latency and price are simulated; no real LLM was called yet", options: { bullet: true, breakLine: true } },
  { text: "Quora only: LMSYS-Chat-1M is gated and was not tested", options: { bullet: true, breakLine: true } },
  { text: "Correctness = Quora duplicate labels; one seed; experiments on one instance", options: { bullet: true, breakLine: true } },
  { text: "Next: a real LLM under a spend cap, LMSYS transfer test, a re-ranker for word-order errors", options: { bullet: true } },
], { placeholder: "body", paraSpaceAfter: 8 });
notes(s, "Conclusion: calibrated threshold makes the cache trustworthy (error 29% -> 10% among hits), the cost is a lower hit rate. Thank you - questions.");

pres.writeFile({ fileName: path.join(HERE, "CS489_Phase2_Presentation.pptx") }).then(async (f) => {
  try {
    const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
    await applyTheme(f, THEME);
  } catch (e) { console.log("theme not applied:", e.message); }
  console.log("saved", f);
});
