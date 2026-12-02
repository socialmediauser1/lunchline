# LunchLine runbook

Short and practical: how to ship a version, how to undo it, and what to look at first when
lunch orders stop working.

## Deploy a new version

Every merge to `main` produces `ghcr.io/socialmediauser1/lunchline:sha-<commit>` once CI is
green. Only deploy a tag whose CI run is green.

**AWS**

```bash
cd infra/aws
# set image = "ghcr.io/socialmediauser1/lunchline:sha-<commit>" in terraform.tfvars
terraform plan -out tf.plan      # expect: launch template updated in place, ASG refresh
terraform apply tf.plan
aws autoscaling describe-instance-refreshes --auto-scaling-group-name lunchline-demo-app \
  --query 'InstanceRefreshes[0].[Status,PercentageComplete]'
```

The new launch template version triggers a rolling instance refresh: one instance is
replaced at a time and at least 50% stay healthy behind the ALB.

**Kubernetes**

```bash
kubectl -n lunchline set image deployment/lunchline app=ghcr.io/socialmediauser1/lunchline:sha-<commit>
kubectl -n lunchline rollout status deployment/lunchline
```

`maxUnavailable: 0` means a new pod must be Ready before an old one is removed.

## Roll back

**AWS** — put the previous good tag back in `terraform.tfvars` and `terraform apply`
(another instance refresh). To stop a refresh that is going wrong:
`aws autoscaling cancel-instance-refresh --auto-scaling-group-name lunchline-demo-app`.

**Kubernetes**

```bash
kubectl -n lunchline rollout history deployment/lunchline
kubectl -n lunchline rollout undo deployment/lunchline            # previous revision
kubectl -n lunchline rollout undo deployment/lunchline --to-revision=<n>
```

## When it stops working: first three checks

1. **Are any backends healthy?**
   - AWS: `aws elbv2 describe-target-health --target-group-arn $(terraform output -raw target_group_arn)`.
     The ALB checks `/healthz`, which does not use the database, so `unhealthy` means the
     container itself is down or hung → check 3. All targets `healthy` but orders fail with
     503 → the app cannot reach the database → check 2.
   - Kubernetes: `kubectl -n lunchline get pods -o wide` and `kubectl -n lunchline get endpoints lunchline`.
     Pods `Running` but `0/1` ready = readiness failing (database); `CrashLoopBackOff` = check 3.
2. **Is the database up?** It is the single point of failure.
   - AWS: `aws ec2 describe-instance-status --instance-ids <db id>`; on the instance
     `docker ps` and `docker logs postgres`.
   - Kubernetes: `kubectl -n lunchline get pod postgres-0` and `kubectl -n lunchline logs postgres-0`.
3. **What does the app log say?**
   - Kubernetes: `kubectl -n lunchline logs -l app=lunchline --tail=100` (add `--previous` after a crash).
   - AWS: `docker logs lunchline` on an app instance (SSH via `admin_cidrs` + `ssh_key_name`).
   - Local: `docker compose logs app`.
   Typical causes: wrong `DB_PASSWORD` (Secret / tfvars changed), a bad image tag
   (`ImagePullBackOff`, or `Unable to find image` in `/var/log/cloud-init-output.log`).

## Failover drills (what the demo shows)

Open `/` in a browser: the live backend view shows every answer coloured by backend.
For numbers, run the probe (in Git Bash prefix with `MSYS_NO_PATHCONV=1`, or `--path`
gets rewritten into a Windows path):

```bash
python tools/failover_probe.py "$URL" --duration 120 --csv drill.csv
python tools/failover_chart.py drill.csv drill.svg --title "..." --event "HH:MM:SS=what I did"
```

- **AWS, unplanned:** `aws ec2 terminate-instances --instance-ids <app id>` — expect ~7 s
  of intermittent 502s while the ALB health check (5 s x 2) notices, then the other AZ
  carries everything; the ASG has a replacement serving in ~1.5 min.
- **AWS, planned:** `aws autoscaling terminate-instance-in-auto-scaling-group
  --instance-id <id> --no-should-decrement-desired-capacity` — deregisters first, 0 errors.
- **Kubernetes, planned:** probe from inside the cluster
  (`kubectl -n lunchline run probe --image=python:3.13-alpine ...`), then
  `kubectl drain lunchline-m02 --ignore-daemonsets --delete-emptydir-data`;
  afterwards `kubectl uncordon lunchline-m02` and `kubectl -n lunchline rollout restart
  deployment/lunchline` to spread the pods out again.
- **Kubernetes, crash:** `docker stop lunchline-m03` — about a third of requests time
  out for ~50 s until the node is marked NotReady. Bring it back with
  `minikube node delete m03 -p lunchline && minikube node add -p lunchline`.
