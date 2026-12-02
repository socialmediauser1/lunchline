#!/usr/bin/env bash
# Start a 3-node minikube cluster and deploy LunchLine on it.
# Usage: k8s/up.sh [image]   e.g. k8s/up.sh ghcr.io/socialmediauser1/lunchline:sha-abc1234
set -euo pipefail
cd "$(dirname "$0")"

PROFILE=lunchline
IMAGE=${1:-}

if ! minikube status -p "$PROFILE" >/dev/null 2>&1; then
  minikube start -p "$PROFILE" --nodes 3 --cpus 2 --memory 2200 --driver docker
fi
minikube addons enable metrics-server -p "$PROFILE" >/dev/null
kubectl config use-context "$PROFILE" >/dev/null

kubectl apply -f 00-namespace.yaml
# Create the DB Secret once with a random password; keep it on re-runs.
if ! kubectl -n lunchline get secret lunchline-db >/dev/null 2>&1; then
  password=$(head -c 32 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24)
  kubectl -n lunchline create secret generic lunchline-db \
    --from-literal=DB_USER=lunchline \
    --from-literal=DB_PASSWORD="$password"
fi

# Substitute the image before applying, so a fresh cluster does one rollout, not two.
if [ -n "$IMAGE" ]; then
  kubectl kustomize . | sed "s#ghcr.io/socialmediauser1/lunchline:latest#${IMAGE}#" | kubectl apply -f -
else
  kubectl apply -k .
fi
kubectl -n lunchline rollout status statefulset/postgres --timeout=180s
kubectl -n lunchline rollout status deployment/lunchline --timeout=240s
kubectl -n lunchline get pods -o wide
echo "Service URL: minikube service lunchline -n lunchline -p $PROFILE --url"
