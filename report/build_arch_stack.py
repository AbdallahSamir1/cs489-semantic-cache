"""AWS diagram of the scalable serving stack created by CloudFormation (draw.io file + HTML viewer page).

Outputs (in report/):
  aws_architecture_stack.drawio  - open/edit at https://app.diagrams.net
  aws_architecture_stack.html    - renders the XML with the diagrams.net viewer (used to export the PNG)
Facts come from cache-project/deploy/cloudformation/semcache-stack.yaml and the console after the
deploy on 19 Dec 2026 (VPC resource map, target group with 3 healthy targets, scale-out 2 -> 3).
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
          f"aspect=fixed;pointerEvents=1;shape={shape};labelBackgroundColor=#FFFFFF;{extra}")
    return group(label, x, y, size, size, st)


def res(name):
    return f"mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{name}"


def text(label, x, y, w, h, extra=""):
    return group(label, x, y, w, h, f"text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;fontSize=12;"
                                    f"fontColor=#232F3E;{extra}")


def edge(src, dst, label="", dashed=False, color="#232F3E", extra="", pos=0):
    """pos moves the label along the edge: -1 at the source, 0 in the middle, 1 at the target."""
    i = nid()
    st = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;strokeWidth=2;"
          f"strokeColor={color};fontSize=11;fontColor={color};labelBackgroundColor=#FFFFFF;"
          f"{'dashed=1;' if dashed else ''}{extra}")
    cells.append(f'<mxCell id="{i}" value="{html.escape(label)}" style="{st}" edge="1" parent="1" '
                 f'source="{src}" target="{dst}"><mxGeometry x="{pos}" relative="1" as="geometry"/></mxCell>')


G = ("outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;fontSize=13;fontStyle=1;container=0;pointerEvents=0;"
     "collapsible=0;recursiveResize=0;shape=mxgraph.aws4.group;verticalAlign=top;align=left;spacingLeft=30;dashed=0;")
PUB = G + "grIcon=mxgraph.aws4.group_security_group;grStroke=0;strokeColor=#7AA116;fillColor=#F2F6E8;fontColor=#248814;"
PRIV = G + "grIcon=mxgraph.aws4.group_security_group;grStroke=0;strokeColor=#00A4A6;fillColor=#E6F6F7;fontColor=#147EBA;"
AZ = ("fillColor=none;strokeColor=#147EBA;dashed=1;verticalAlign=top;fontStyle=1;fontColor=#147EBA;whiteSpace=wrap;"
      "html=1;fontSize=13;align=center;")
B = "<br>"

# ---- outside AWS
client = icon(f"Users / demo browser{B}+ CloudShell load test{B}(alb_load.py, 32 threads)", 70, 300,
              "mxgraph.aws4.client", "#232F3E")
text("<b>Flow</b><br>"
     "① Clients call the load balancer on port 80<br>"
     "② ALB forwards to healthy instances on 8000 (/health every 15 s)<br>"
     "③ Private instances reach the internet only through the NAT gateway (git, pip, models)<br>"
     "④ CloudWatch agent ships the service log and memory; ALB and ASG send metrics<br>"
     "⑤ Target tracking adds an instance above 600 requests per target per minute (2 → 3 in the load test)<br>"
     "⑥ EventBridge runs the Lambda every 15 min; it stops semcache-main when it is idle",
     15, 470, 215, 330, "fillColor=#FFFFFF;strokeColor=#AAB7B8;spacing=8;rounded=1;arcSize=4;fontSize=11;")

# ---- AWS cloud, regional services above the VPC
group("AWS Cloud", 240, 20, 1250, 830,
      G + "grIcon=mxgraph.aws4.group_aws_cloud_alt;strokeColor=#232F3E;fillColor=none;fontColor=#232F3E;")
cfn = icon(f"<b>CloudFormation stack “semcache”</b>{B}semcache-stack.yaml creates{B}everything in this diagram",
           300, 70, res("cloudformation"), "#E7157B", 54)
RIGHT = "labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=8;"
role = icon(f"Instance role (least privilege):{B}SSM core, own log group,{B}CWAgent metrics only",
            680, 70, "mxgraph.aws4.role", "#DD344C", 64, RIGHT)
cw = icon(f"<b>CloudWatch</b>{B}dashboard, service logs, alarms:{B}CPU &gt; 70 %, unhealthy hosts, scaling",
          1053, 70, res("cloudwatch_2"), "#E7157B", 54, RIGHT)
sns = icon(f"SNS topic{B}alarm e-mail (optional)", 1390, 70, res("sns"), "#E7157B", 54)

# ---- region / custom VPC / two AZs
group("Region: us-east-1 (N. Virginia)", 270, 205, 1200, 625,
      G + "grIcon=mxgraph.aws4.group_region;strokeColor=#00A4A6;fillColor=none;fontColor=#147EBA;dashed=1;")
group("Custom VPC semcache-vpc  10.20.0.0/16", 330, 245, 830, 565,
      G + "grIcon=mxgraph.aws4.group_vpc2;strokeColor=#8C4FFF;fillColor=none;fontColor=#8C4FFF;")
igw = icon(f"Internet{B}gateway", 302, 352, "mxgraph.aws4.internet_gateway", "#8C4FFF", 56,
           "verticalLabelPosition=top;verticalAlign=bottom;")
group("Availability Zone us-east-1a", 380, 285, 365, 510, AZ)
group("Availability Zone us-east-1b", 775, 285, 365, 510, AZ)
group("Public subnet A  10.20.0.0/24", 395, 318, 335, 150, PUB)
group("Public subnet B  10.20.1.0/24", 790, 318, 335, 150, PUB)
group("Private subnet A  10.20.10.0/24", 395, 495, 335, 285, PRIV)
group("Private subnet B  10.20.11.0/24", 790, 495, 335, 285, PRIV)

nat = icon(f"NAT gateway{B}+ Elastic IP", 610, 392, "mxgraph.aws4.nat_gateway", "#8C4FFF", 44,
           "labelPosition=left;verticalLabelPosition=middle;align=right;verticalAlign=top;spacingRight=6;")
alb = icon(f"<b>Application Load Balancer</b>{B}internet-facing, HTTP :80{B}SG: 80 from anywhere", 728, 352,
           res("elastic_load_balancing"), "#8C4FFF", 54, RIGHT)

asg = group("Auto Scaling group: min 2 · max 3 · target 600 requests/target/min · ELB health checks", 410, 540, 700, 225,
            "points=[[0,0],[0.25,0],[0.5,0],[0.75,0],[1,0],[1,0.25],[1,0.5],[1,0.75],[1,1],[0.75,1],[0.5,1],[0.25,1],"
            "[0,1],[0,0.75],[0,0.5],[0,0.25]];outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;fontSize=12;"
            "fontStyle=1;container=0;pointerEvents=0;collapsible=0;recursiveResize=0;shape=mxgraph.aws4.groupCenter;"
            "grIcon=mxgraph.aws4.group_auto_scaling_group;grStroke=1;strokeColor=#ED7100;fillColor=none;"
            "verticalAlign=top;align=center;fontColor=#ED7100;dashed=1;spacingTop=25;")
icon(f"EC2 #1{B}c7i-flex.large", 450, 615, "mxgraph.aws4.instance2", "#ED7100", 52)
icon(f"EC2 #3{B}added by{B}scale-out", 590, 615, "mxgraph.aws4.instance2", "#ED7100", 52)
icon(f"EC2 #2{B}c7i-flex.large", 830, 615, "mxgraph.aws4.instance2", "#ED7100", 52)
text("Each instance: Ubuntu 24.04, IMDSv2, encrypted gp3; user data clones the repo, installs the cache, "
     "runs systemd unit <i>semcache</i> on :8000 (from the ALB SG only) and the CloudWatch agent. No SSH.",
     920, 590, 180, 150, "fontSize=11;")

# ---- right column: idle stop for the experiment instance
evb = icon(f"EventBridge rule{B}rate(15 minutes)", 1200, 290, res("eventbridge"), "#E7157B", 50, RIGHT)
lam = icon(f"Lambda{B}semcache-idle-stop{B}python3.12", 1200, 420, res("lambda"), "#ED7100", 50, RIGHT)
group("Default VPC<br>(first deployment)", 1180, 590, 270, 210,
      G + "grIcon=mxgraph.aws4.group_vpc2;strokeColor=#8C4FFF;fillColor=none;fontColor=#8C4FFF;fontSize=12;"
      "align=right;spacingRight=10;")
main = icon(f"EC2 semcache-main{B}experiments + S3 data{B}(see the first diagram)", 1199, 660,
            "mxgraph.aws4.instance2", "#ED7100", 52, RIGHT)

# ---- edges
edge(client, igw, "① HTTP :80", color="#ED7100", extra="exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
edge(igw, alb, "", color="#ED7100", extra="exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
edge(alb, asg, "② :8000", color="#ED7100", extra="exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
edge(asg, nat, "③ outbound", dashed=True, color="#8C4FFF", extra="exitX=0.317;exitY=0;entryX=0.5;entryY=1;")
edge(nat, igw, "", dashed=True, color="#8C4FFF", extra="exitX=0;exitY=1;entryX=0.5;entryY=1;")
edge(asg, cw, "④ logs, metrics<br>⑤ scale out / in", dashed=True, color="#E7157B",
     extra="startArrow=block;startFill=1;exitX=0.957;exitY=0;entryX=0.5;entryY=1;", pos=-0.55)
edge(cw, sns, "", dashed=True, color="#E7157B", extra="exitX=0.5;exitY=0;entryX=0.5;entryY=0;")
edge(role, asg, "", dashed=True, color="#DD344C", extra="exitX=0.5;exitY=1;entryX=0.431;entryY=0;")
edge(evb, lam, "⑥", color="#E7157B", extra="exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
edge(lam, main, "StopInstances if<br>CPU &lt; 5 % for 60 min", color="#ED7100",
     extra="exitX=0.5;exitY=1;entryX=0.5;entryY=0;")

xml = ('<mxfile host="build_arch_stack.py"><diagram name="Scalable stack" id="stack"><mxGraphModel dx="1500" dy="880" '
       'grid="0" gridSize="10" guides="1" page="1" pageScale="1" pageWidth="1520" pageHeight="880" math="0" shadow="0">'
       '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) + '</root></mxGraphModel></diagram></mxfile>')
(HERE / "aws_architecture_stack.drawio").write_text(xml, encoding="utf-8")

cfg = json.dumps({"xml": xml, "lightbox": False, "nav": False, "toolbar": "", "highlight": "none", "resize": False})
(HERE / "aws_architecture_stack.html").write_text(
    "<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{margin:0;background:#fff}</style></head><body>"
    f"<div class='mxgraph' style='max-width:100%' data-mxgraph='{html.escape(cfg, quote=True)}'></div>"
    "<script src='https://viewer.diagrams.net/js/viewer-static.min.js'></script></body></html>", encoding="utf-8")
print("wrote aws_architecture_stack.drawio / .html")
