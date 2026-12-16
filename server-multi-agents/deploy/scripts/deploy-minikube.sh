#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:${PATH}"

NAMESPACE="${K8S_NAMESPACE:-mlops}"
KUSTOMIZE_DIR="${KUSTOMIZE_DIR:-server-multi-agents/deploy/k8s}"
IMAGE_REF="${IMAGE_REF:?IMAGE_REF is required}"
FRONTEND_IMAGE_REF="${FRONTEND_IMAGE_REF:?FRONTEND_IMAGE_REF is required}"
MINIKUBE_PROFILE="${MINIKUBE_PROFILE:-minikube}"

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

ensure_minikube() {
  require_command minikube
  require_command kubectl

  local mk_status
  mk_status="$(minikube status --profile="$MINIKUBE_PROFILE" --format='{{.Host}}' 2>/dev/null || true)"
  if [ "$mk_status" != "Running" ]; then
    minikube start --profile="$MINIKUBE_PROFILE" --driver=docker --wait=apiserver,node_ready --wait-timeout=10m
  fi

  minikube update-context --profile="$MINIKUBE_PROFILE"
  kubectl config use-context "$MINIKUBE_PROFILE" >/dev/null
  kubectl get nodes
}

apply_secrets() {
  kubectl apply -f "${KUSTOMIZE_DIR}/namespace.yaml"

  if [ "${SKIP_GHCR_SECRET:-0}" != "1" ]; then
    : "${GHCR_USERNAME:?GHCR_USERNAME is required}"
    : "${GHCR_READ_TOKEN:?GHCR_READ_TOKEN is required}"
    kubectl -n "$NAMESPACE" create secret docker-registry ghcr-pull-secret \
      --docker-server=ghcr.io \
      "--docker-username=${GHCR_USERNAME}" \
      "--docker-password=${GHCR_READ_TOKEN}" \
      --dry-run=client -o yaml | kubectl apply -f -
  fi

  if [ "${SKIP_APP_SECRETS:-0}" != "1" ]; then
    for var in K8S_GROQ_API_KEY K8S_JWT_SECRET_KEY K8S_POSTGRES_PASSWORD K8S_MINIO_ACCESS_KEY K8S_MINIO_SECRET_KEY; do
      if [ -z "${!var:-}" ]; then
        echo "Missing required secret env var: ${var}" >&2
        exit 1
      fi
    done

    local encoded_pg_password database_url
    encoded_pg_password="$(python3 -c 'import os, urllib.parse; print(urllib.parse.quote(os.environ["K8S_POSTGRES_PASSWORD"], safe=""))')"
    database_url="postgresql://mlops:${encoded_pg_password}@postgres.${NAMESPACE}.svc.cluster.local:5432/mlops"

    kubectl -n "$NAMESPACE" create secret generic mlops-api-secrets \
      "--from-literal=GROQ_API_KEY=${K8S_GROQ_API_KEY}" \
      "--from-literal=JWT_SECRET_KEY=${K8S_JWT_SECRET_KEY}" \
      "--from-literal=POSTGRES_PASSWORD=${K8S_POSTGRES_PASSWORD}" \
      "--from-literal=DATABASE_URL=${database_url}" \
      "--from-literal=MINIO_ACCESS_KEY=${K8S_MINIO_ACCESS_KEY}" \
      "--from-literal=MINIO_SECRET_KEY=${K8S_MINIO_SECRET_KEY}" \
      --dry-run=client -o yaml | kubectl apply -f -
  fi
}

apply_manifests() {
  kubectl kustomize "$KUSTOMIZE_DIR" | IMAGE_REF="$IMAGE_REF" FRONTEND_IMAGE_REF="$FRONTEND_IMAGE_REF" python3 -c '
import os, re, sys
rendered = sys.stdin.read()
api_image = os.environ["IMAGE_REF"]
fe_image = os.environ["FRONTEND_IMAGE_REF"]

rendered, fe_count = re.subn(
    r"image:\s+ghcr\.io/\S+-frontend:\S+", f"image: {fe_image}", rendered
)
rendered, api_count = re.subn(
    r"image:\s+ghcr\.io/(?!\S+-frontend:)\S+", f"image: {api_image}", rendered
)
if api_count == 0 or api_image not in rendered:
    sys.exit("Could not substitute mlops-api image in rendered Kustomize manifests.")
if fe_count == 0 or fe_image not in rendered:
    sys.exit("Could not substitute mlops-frontend image in rendered Kustomize manifests.")
sys.stdout.write(rendered)
' | kubectl apply -f -
}

ensure_dependencies_ready() {
  kubectl -n "$NAMESPACE" rollout status deployment/postgres --timeout=300s
  kubectl -n "$NAMESPACE" rollout status deployment/minio --timeout=300s

  local postgres_pod db_exists
  postgres_pod="$(kubectl -n "$NAMESPACE" get pods -l app=postgres --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}')"
  if [ -z "$postgres_pod" ]; then
    echo "Could not find a Running PostgreSQL pod." >&2
    exit 1
  fi

  db_exists="$(kubectl -n "$NAMESPACE" exec "$postgres_pod" -- psql -U mlops -d template1 -tAc "SELECT 1 FROM pg_database WHERE datname = 'mlops'" | tr -d '[:space:]')"
  if [ "$db_exists" != "1" ]; then
    kubectl -n "$NAMESPACE" exec "$postgres_pod" -- psql -U mlops -d template1 -c "CREATE DATABASE mlops OWNER mlops"
  fi

  kubectl -n "$NAMESPACE" exec "$postgres_pod" -- sh -c 'grep -q 0.0.0.0/0 "$PGDATA/pg_hba.conf" || grep -qE "^host[[:space:]]+all[[:space:]]+all[[:space:]]+all" "$PGDATA/pg_hba.conf" || printf "host\tall\tall\t0.0.0.0/0\tscram-sha-256\n" >> "$PGDATA/pg_hba.conf"'
  kubectl -n "$NAMESPACE" exec "$postgres_pod" -- psql -U mlops -d template1 -c "SELECT pg_reload_conf();"
}

wait_api_rollout() {
  if ! kubectl -n "$NAMESPACE" rollout status deployment/mlops-api --timeout=600s; then
    echo "=== mlops-api rollout failed; collecting diagnostics ==="
    kubectl -n "$NAMESPACE" get pods -o wide || true
    kubectl -n "$NAMESPACE" describe pod -l app=mlops-api || true
    kubectl -n "$NAMESPACE" logs -l app=mlops-api --tail=50 --all-containers=true || true
    return 1
  fi
  if ! kubectl -n "$NAMESPACE" rollout status deployment/mlops-frontend --timeout=300s; then
    echo "=== mlops-frontend rollout failed; collecting diagnostics ==="
    kubectl -n "$NAMESPACE" get pods -o wide || true
    kubectl -n "$NAMESPACE" describe pod -l app=mlops-frontend || true
    kubectl -n "$NAMESPACE" logs -l app=mlops-frontend --tail=50 --all-containers=true || true
    return 1
  fi
}

write_report() {
  local rollout_status="$1"
  mkdir -p reports
  ROLLOUT_STATUS="$rollout_status" python3 -c '
import json, os
report = {
    "commit": os.environ.get("GITHUB_SHA", "local"),
    "image": os.environ["IMAGE_REF"],
    "frontend_image": os.environ["FRONTEND_IMAGE_REF"],
    "namespace": os.environ.get("K8S_NAMESPACE", "mlops"),
    "deployment": "mlops-api",
    "rollout": os.environ["ROLLOUT_STATUS"],
}
with open("reports/deployment-report.json", "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)
'
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    {
      echo "## Kubernetes deployment report"
      echo "- Commit: \`${GITHUB_SHA:-local}\`"
      echo "- Image: \`${IMAGE_REF}\`"
      echo "- Namespace: \`${NAMESPACE}\`"
      echo "- Rollout: \`${rollout_status}\`"
      echo '```'
      kubectl -n "$NAMESPACE" get deployment,service,pvc,pods -o wide 2>&1 || echo "Could not retrieve Kubernetes resource status."
      echo '```'
    } >> "$GITHUB_STEP_SUMMARY"
  fi
}

main() {
  ensure_minikube
  apply_secrets
  apply_manifests
  ensure_dependencies_ready

  local rollout_status="success"
  if ! wait_api_rollout; then
    rollout_status="failure"
    write_report "$rollout_status"
    exit 1
  fi
  write_report "$rollout_status"
}

main "$@"
