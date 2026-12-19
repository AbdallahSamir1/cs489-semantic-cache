# Scalable serving stack (CloudFormation)

`deploy/cloudformation/semcache-stack.yaml` creates the serving side of the project in one stack:

| Part | What the template creates | Why |
|---|---|---|
| VPC | `10.20.0.0/16`, public subnets `10.20.0.0/24` (AZ a) and `10.20.1.0/24` (AZ b), private subnets `10.20.10.0/24` and `10.20.11.0/24` | The load balancer is the only public entry point. The instances have no public IP |
| Routing | Public route table `0.0.0.0/0 -> internet gateway`; private route table `0.0.0.0/0 -> NAT gateway` (in public subnet a) | Private instances can still install packages and download the model, but nobody can reach them from outside |
| Security groups | ALB: TCP 80 from `AllowedHttpCidr`. Instances: TCP 8000 **only from the ALB security group**. No port 22 | No SSH at all. Shell access, if needed, goes through Systems Manager Session Manager |
| Compute | Launch template (Ubuntu 24.04, `c7i-flex.large`, 20 GB encrypted gp3, IMDSv2 required, user data) and an Auto Scaling group across both private subnets (min 2, max 3) | One instance per AZ. The user data clones this repository, installs CPU torch and the requirements, and runs the service under systemd on :8000 |
| Load balancing | Internet-facing Application Load Balancer, listener on 80, target group on 8000 with health check `/health` | Unhealthy instances are replaced automatically |
| Scaling | Target tracking on `ALBRequestCountPerTarget` (default 600 requests per target per minute) | The group adds instances under load and removes them afterwards |
| IAM | Instance role: Session Manager, plus write access to this stack's log group only and `PutMetricData` limited to the `CWAgent` namespace | Least privilege. No access keys anywhere |
| CloudWatch | Log group `/semcache/<stack>` (service and setup logs, from the CloudWatch agent), a dashboard, an alarm on CPU above 70% and an alarm on unhealthy targets | Rubric B7 |
| Lambda | `<stack>-idle-stop`, run every 15 minutes by EventBridge: stops the experiment instance (`Name=semcache-main`) when its peak CPU stayed under 5% for 60 minutes. Own role (can stop only that tag), logs in `/aws/lambda/<stack>-idle-stop` | Rubric B2 "stop instances when idle", bonus C2 |

The experiment pipeline still runs on the original instance (`semcache-main`, default VPC) and
writes to S3; this stack serves the cache. Each instance keeps its own in-memory cache, so behind
the load balancer an identical question can miss once per instance. A shared cache (for example
ElastiCache) would fix that; it is listed as future work.

## Before you start (5 minutes)

0. **Permissions of the user who deploys.** The `cs489-team` group has only `AmazonEC2FullAccess` and
   `AmazonS3FullAccess`. The account owner attaches these AWS managed policies to the deploying user
   (remove them after the project): `AWSCloudFormationFullAccess`, `IAMFullAccess`, `CloudWatchLogsFullAccess`,
   `AWSLambda_FullAccess`, `AmazonEventBridgeFullAccess`, `AmazonSSMReadOnlyAccess` (reads the Ubuntu AMI id),
   `AWSCloudShellFullAccess`, and `AmazonSNSFullAccess` only if you set `AlarmEmail`. Load balancing,
   Auto Scaling and CloudWatch alarms and dashboards are already in `AmazonEC2FullAccess`.
1. **vCPU quota.** Service Quotas -> Amazon EC2 -> "Running On-Demand Standard (A, C, D, H, I, M, R, T, Z) instances".
   The stack uses up to 3 x 2 = 6 vCPUs, and `semcache-main` uses 2 more. If the quota is below 8, stop
   `semcache-main` first, or deploy with `MaxSize=2`.
2. **Cost while it runs** (about $0.27 per hour, covered by the account credits): 2 instances (~$0.17), NAT gateway
   ($0.045 plus data), load balancer (~$0.03), public IPv4 addresses (~$0.02). **Delete the stack after the discussion.**

## Deploy (AWS CloudShell, region us-east-1)

Open CloudShell from the console toolbar (it already has your credentials and the AWS CLI):

```bash
git clone https://github.com/AbdallahSamir1/cs489-semantic-cache.git
cd cs489-semantic-cache/cache-project

aws cloudformation deploy \
  --stack-name semcache \
  --template-file deploy/cloudformation/semcache-stack.yaml \
  --capabilities CAPABILITY_IAM \
  --parameter-overrides AlarmEmail=you@example.com      # optional; confirm the email AWS sends

aws cloudformation describe-stacks --stack-name semcache \
  --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" --output table
```

The stack takes about 5 minutes. The instances then need about 5-8 more minutes on first boot
(packages, CPU torch, model download) before the target group shows them healthy:

```bash
URL=$(aws cloudformation describe-stacks --stack-name semcache --query "Stacks[0].Outputs[?OutputKey=='ServiceUrl'].OutputValue" --output text)
curl $URL/health
curl -X POST $URL/ask -H "Content-Type: application/json" -d '{"query": "What is the capital of France?"}'
curl $URL/stats
```

If `/health` fails after 10 minutes, read the setup log in CloudWatch Logs (`/semcache/semcache`, stream
`<instance-id>/setup`).

## Show scaling under load (rubric B6)

```bash
python3 scripts/alb_load.py --url $URL --minutes 15 --workers 32
```

Then open the dashboard (stack output `DashboardUrl`) and the Auto Scaling group's **Activity** tab.
Within a few minutes requests per target pass the target, the group launches a third instance, and
after it passes `/health` the requests spread over three targets. After the load stops the group
scales back in (this takes about 15 minutes). **Take screenshots** of: the dashboard during the test,
the Activity history, the target group with 3 healthy targets, the VPC resource map, and the alarm list.

**Measured on 19 Dec 2026** (stack created in about 6 minutes, `/health` 200 about 3 minutes later):
207,639 requests in 15 minutes, 3 failed. Two instances served about 11,000 requests/min, the
target-tracking alarm fired after about 4 minutes and the group launched a third instance; once it
was in service, throughput rose from about 185 to 270 requests/s and client p95 fell from about 375
to 330 ms. The 30-second samples are in `results/alb_scaling_test.csv`.

## Idle-stop Lambda

It stops `semcache-main` after an hour without real CPU use. On the discussion day either start the
instance shortly before the demo, or redeploy with `--parameter-overrides EnableIdleStop=false` so the
Lambda only logs what it would do. To show it working: open the function's log group, or run it by hand:

```bash
aws lambda invoke --function-name semcache-idle-stop /dev/stdout
```

## Other rubric items (one command each)

```bash
# B3: turn on versioning for the data bucket
aws s3api put-bucket-versioning --bucket cs489-semcache-lydia-2026-use1 --versioning-configuration Status=Enabled

# B5: check that the original instance does not allow SSH from 0.0.0.0/0
aws ec2 describe-security-groups --group-ids sg-0a488fc009dfa3f90 \
  --query "SecurityGroups[0].IpPermissions[].{port:FromPort,cidrs:IpRanges[].CidrIp}"
```

## Delete

```bash
aws cloudformation delete-stack --stack-name semcache
aws cloudformation wait stack-delete-complete --stack-name semcache
```

This removes everything the stack created (instances, NAT gateway, load balancer, VPC, logs).
Stop or terminate `semcache-main` separately when you no longer need it.
