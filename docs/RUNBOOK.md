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
     All `unhealthy` with reason `Target.ResponseCodeMismatch` = `/readyz` returns 503 →
     the app cannot reach the database, go to check 2. `Target.Timeout` = the container
     is not running → check 3.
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

- **AWS:** `while true; do curl -s -o /dev/null -w "%{http_code} " -D - $URL/healthz | grep -i served-by; sleep 0.5; done`
  then terminate one app instance: `aws ec2 terminate-instances --instance-ids <id>`.
  Traffic shifts to the other AZ; the ASG launches a replacement within minutes.
- **Kubernetes:** run a request loop from inside the cluster, then
  `kubectl drain lunchline-m02 --ignore-daemonsets --delete-emptydir-data`; afterwards
  `kubectl uncordon lunchline-m02`.
