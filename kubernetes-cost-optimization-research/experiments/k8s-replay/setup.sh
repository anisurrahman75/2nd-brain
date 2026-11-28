#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
name=weekly-cpu-replay
state=../../.state/k8s-replay
: "${WORKER_CPU:?set WORKER_CPU to one available logical CPU index}"
[[ $WORKER_CPU =~ ^[0-9]+$ ]]
umask 077
mkdir -p ../../.state
mkdir "$state" # exclusive, including after an interrupted setup
export KUBECONFIG="$PWD/$state/kubeconfig" KIND_EXPERIMENTAL_PROVIDER=docker
# Require preloaded images before creating any infrastructure.
docker image inspect kindest/node:v1.34.0 python:3.12.8-slim > "$state/images.json"
python3 render.py cluster > "$state/cluster.json"
kind create cluster --name "$name" --config "$state/cluster.json" --kubeconfig "$KUBECONFIG" --wait 180s
docker update --cpuset-cpus "$WORKER_CPU" "$name-worker"
docker inspect --format '{{.HostConfig.CpusetCpus}}' "$name-worker" > "$state/worker-cpu"
[[ $(cat "$state/worker-cpu") == "$WORKER_CPU" ]]
kind load docker-image python:3.12.8-slim --name "$name"
k=(kubectl --kubeconfig "$KUBECONFIG" --context "kind-$name")
"${k[@]}" create namespace weekly-replay
"${k[@]}" get namespace weekly-replay -o jsonpath='{.metadata.uid}' > "$state/namespace-uid"
