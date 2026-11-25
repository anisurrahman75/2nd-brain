#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")"
cluster=one-report-lab
state=../../.state/one-report-lab
mkdir -p "$state"
export KUBECONFIG="$state/kubeconfig"
export KIND_EXPERIMENTAL_PROVIDER=docker
case "${DOCKER_HOST:-$(docker context inspect --format '{{.Endpoints.docker.Host}}')}" in
  unix://*) ;;
  *) echo "Local Docker socket required" >&2; exit 1 ;;
esac
k() { kubectl --context "kind-$cluster" "$@"; }
case "${1:-}" in
  up)
    [[ ${WORKER_CPU:-1} =~ ^[0-9]+$ ]] || { echo "Choose one logical CPU" >&2; exit 2; }
    kind create cluster --name "$cluster" --config kind.yaml --kubeconfig "$KUBECONFIG" --wait 120s
    docker update --cpuset-cpus "${WORKER_CPU:-1}" "$cluster-worker"
    docker build -t one-report-lab:local .
    kind load docker-image one-report-lab:local --name "$cluster"
    k create namespace one-report-lab
    k -n one-report-lab apply -f stress.yaml -f service.yaml
    k -n one-report-lab rollout status deployment/stress --timeout=120s
    ;;
  down) kind delete cluster --name "$cluster" --kubeconfig "$KUBECONFIG" ;;
  *) echo "usage: $0 up|down" >&2; exit 2 ;;
esac
