"""AWS architecture diagram of what was actually deployed (draw.io file + HTML viewer page).

Outputs (in report/):
  aws_architecture.drawio  - open/edit at https://app.diagrams.net
  aws_architecture.html    - renders the same XML with the diagrams.net viewer (used to export the PNG)
Facts come from the EC2/VPC console screenshots: default VPC, us-east-1b, private IP 172.31.89.86.
"""
import html
import json
from pathlib import Path

HERE = Path(__file__).parent
cells = []
_id = [10]


def nid():
    _id[0] += 1
    return f"c{_id[0]}"


def group(label, x, y, w, h, style):
    i = nid()
    cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{style}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    return i


def icon(label, x, y, shape, fill, size=60, extra=""):
    st = (f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={fill};strokeColor=none;"
          f"dashed=0;verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=12;fontStyle=0;"
          f"aspect=fixed;pointerEvents=1;shape={shape};{extra}")
    return group(label, x, y, size, size, st)


def text(label, x, y, w, h, extra=""):
    return group(label, x, y, w, h, f"text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;fontSize=12;"
                                    f"fontColor=#232F3E;{extra}")


def edge(src, dst, label="", dashed=False, color="#232F3E", extra=""):
    i = nid()
    st = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;strokeWidth=2;"
          f"strokeColor={color};fontSize=11;fontColor={color};labelBackgroundColor=#FFFFFF;"
          f"{'dashed=1;' if dashed else ''}{extra}")
    cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{st}" edge="1" parent="1" '
                 f'source="{src}" target="{dst}"><mxGeometry relative="1" as="geometry"/></mxCell>')


G = ("outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;fontSize=13;fontStyle=1;container=0;pointerEvents=0;"
     "collapsible=0;recursiveResize=0;shape=mxgraph.aws4.group;verticalAlign=top;align=left;spacingLeft=30;dashed=0;")
B = "<br>"

# ---- outside AWS
team = icon(f"Team (4 members){B}console + SSH", 60, 110, "mxgraph.aws4.users", "#232F3E")
laptop = icon(f"Team laptop /{B}demo browser", 60, 420, "mxgraph.aws4.client", "#232F3E")
hf = icon(f"Hugging Face Hub{B}Quora QQP dataset", 60, 650, "mxgraph.aws4.internet_alt2", "#232F3E")

# ---- AWS cloud, global services
group("AWS Cloud  (account: lydia's_cloudProject)", 240, 20, 1250, 830,
      G + "grIcon=mxgraph.aws4.group_aws_cloud_alt;strokeColor=#232F3E;fillColor=none;fontColor=#232F3E;")
iam_users = icon(f"IAM users x4{B}(one per member)", 330, 80, "mxgraph.aws4.users", "#DD344C", 54)
role = icon(f"IAM role semcache-ec2-role{B}instance profile, least privilege:{B}S3 access to this bucket only",
            600, 80, "mxgraph.aws4.role", "#DD344C", 70,
            "labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=8;")
bill = icon(f"Billing and Cost Management{B}$5.74 month-to-date (credits)", 960, 80,
            "mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.cost_explorer", "#7AA116", 54)

# ---- region / VPC / AZ / subnet / SG
group("Region: us-east-1 (N. Virginia)", 270, 210, 1200, 620,
      G + "grIcon=mxgraph.aws4.group_region;strokeColor=#00A4A6;fillColor=none;fontColor=#147EBA;dashed=1;")
group("Default VPC  vpc-0fbd9b27f31c57bc1  (172.31.0.0/16)", 320, 260, 780, 550,
      G + "grIcon=mxgraph.aws4.group_vpc2;strokeColor=#8C4FFF;fillColor=none;fontColor=#8C4FFF;")
igw = icon(f"Internet{B}gateway", 292, 470, "mxgraph.aws4.internet_gateway", "#8C4FFF", 56,
           "verticalLabelPosition=top;verticalAlign=bottom;labelBackgroundColor=#FFFFFF;")
group("Availability Zone us-east-1b", 400, 305, 670, 480,
      "fillColor=none;strokeColor=#147EBA;dashed=1;verticalAlign=top;fontStyle=1;fontColor=#147EBA;whiteSpace=wrap;"
      "html=1;fontSize=13;align=center;")
group("Public subnet (default)  172.31.80.0/20  |  route table: 0.0.0.0/0 to internet gateway", 425, 340, 620, 425,
      G + "grIcon=mxgraph.aws4.group_security_group;grStroke=0;strokeColor=#7AA116;fillColor=#F2F6E8;fontColor=#248814;")
group("Security group semcache-sg:  22/tcp SSH from team IP /32 only  +  8000/tcp API open for the demo", 450, 385, 570, 360,
      "fillColor=none;strokeColor=#DD3522;verticalAlign=top;fontStyle=1;fontColor=#DD3522;whiteSpace=wrap;html=1;"
      "fontSize=12;align=left;spacingLeft=10;")
ec2 = icon(f"<b>EC2 semcache-main</b>{B}c7i-flex.large, Ubuntu 24.04{B}172.31.89.86, IMDSv2",
           510, 440, "mxgraph.aws4.instance2", "#ED7100", 64)
runs = text("<b>Runs on the instance</b><br>"
     "1. prepare_data.py: download, split streams<br>"
     "2. embed.py: MiniLM + bge-small (384-d)<br>"
     "3. run_experiments.py: 4 strategies<br>"
     "4. make_graphs.py, demo, load test<br>"
     "5. FastAPI + uvicorn :8000 (tmux)<br>"
     "&nbsp;&nbsp;&nbsp;/ask /stats /reset /strategy<br>"
     "&nbsp;&nbsp;&nbsp;FAISS cache in memory",
     700, 425, 300, 170,
     "fillColor=#FFFFFF;strokeColor=#ED7100;spacing=8;rounded=1;arcSize=4;")
ebs = icon(f"EBS root volume{B}29 GB gp3", 516, 630, "mxgraph.aws4.volume", "#7AA116", 52)

s3 = icon(f"<b>S3 bucket</b>{B}cs489-semcache-lydia-2026-use1{B}raw/ · processed/ · embeddings/ · results/{B}"
          f"Block Public Access on, SSE-S3, versioning on", 1240, 420, "mxgraph.aws4.bucket_with_objects", "#7AA116", 64)

text("<b>Data flow</b><br>"
     "① EC2 downloads Quora QQP from Hugging Face (HTTPS via the internet gateway)<br>"
     "② scripts/s3_sync.py (boto3) writes raw/ and processed/ to S3<br>"
     "③ pipeline outputs, embeddings/ and results/ (with logs), go to S3<br>"
     "④ Team calls /ask and /stats on port 8000; SSH on port 22 for setup<br>"
     "⑤ Role credentials come from the instance profile (no access keys)",
     1120, 640, 340, 150,
     "fillColor=#FFFFFF;strokeColor=#AAB7B8;spacing=8;rounded=1;arcSize=4;fontSize=11;")

# ---- edges
edge(hf, igw, "① dataset (HTTPS)", color="#147EBA", extra="exitX=1;exitY=0.5;entryX=0.5;entryY=1;")
edge(laptop, igw, "④ /ask :8000 · SSH :22", color="#ED7100", extra="exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
edge(igw, ec2, "", color="#232F3E", extra="exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
edge(runs, s3, "②③ boto3 (HTTPS)", color="#7AA116", extra="exitX=1;exitY=0.35;entryX=0;entryY=0.5;")
edge(role, ec2, "⑤ temporary credentials", dashed=True, color="#DD344C", extra="exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
edge(team, iam_users, "console sign-in", dashed=True, color="#DD344C", extra="exitX=1;exitY=0.5;entryX=0;entryY=0.5;")

xml = ('<mxfile host="build_arch.py"><diagram name="AWS architecture" id="arch"><mxGraphModel dx="1500" dy="880" '
       'grid="0" gridSize="10" guides="1" page="1" pageScale="1" pageWidth="1520" pageHeight="880" math="0" shadow="0">'
       '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) + '</root></mxGraphModel></diagram></mxfile>')
(HERE / "aws_architecture.drawio").write_text(xml, encoding="utf-8")

cfg = json.dumps({"xml": xml, "lightbox": False, "nav": False, "toolbar": "", "highlight": "none", "resize": False})
(HERE / "aws_architecture.html").write_text(
    "<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{margin:0;background:#fff}</style></head><body>"
    f"<div class='mxgraph' style='max-width:100%' data-mxgraph='{html.escape(cfg, quote=True)}'></div>"
    "<script src='https://viewer.diagrams.net/js/viewer-static.min.js'></script></body></html>", encoding="utf-8")
print("wrote aws_architecture.drawio / .html")
