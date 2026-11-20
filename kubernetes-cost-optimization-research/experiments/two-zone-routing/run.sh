#!/usr/bin/env bash
set -euo pipefail
umask 077

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
state="$PWD/.state"
cluster=cost-research-routing
k() { kubectl --kubeconfig "$state/routing-kubeconfig" --context "kind-$cluster" "$@"; }
n() { k -n cost-research-routing "$@"; }

mkdir -p "$state"
exec 9>"$state/routing.lock"
flock -n 9 || exit 0
if [[ ! -s "$state/routing-kubeconfig" ]]; then
    kind create cluster --name "$cluster" --config experiments/two-zone-routing/kind.yaml --kubeconfig "$state/routing-kubeconfig"
fi
archive=$(mktemp "$state/busybox-XXXXXXXX.tar")
trap 'rm -f "$archive"' EXIT
docker pull --platform=linux/amd64 busybox:1.36 >/dev/null
docker save --platform=linux/amd64 busybox:1.36 -o "$archive"
kind load image-archive --name "$cluster" "$archive"
k label node "$cluster-control-plane" topology.kubernetes.io/zone=lab-a --overwrite
k label node "$cluster-worker" topology.kubernetes.io/zone=lab-b --overwrite
k create namespace cost-research-routing --dry-run=client -o yaml | k apply -f -

for zone in lab-a lab-b; do
    n apply -f - <<YAML
apiVersion: apps/v1
kind: Deployment
metadata:
  name: server-$zone
spec:
  replicas: 1
  selector:
    matchLabels:
      endpoint: $zone
  template:
    metadata:
      labels:
        app: routing-benchmark
        endpoint: $zone
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        topology.kubernetes.io/zone: $zone
      tolerations:
        - key: node-role.kubernetes.io/control-plane
          operator: Exists
          effect: NoSchedule
      containers:
        - name: http
          image: busybox:1.36
          command:
            - sh
            - -ec
            - |
              mkdir -p /www
              printf '%s\\n' '$zone' > /www/index.html
              dd if=/dev/zero bs=1024 count=32 >> /www/index.html
              exec httpd -f -p 8080 -h /www
          readinessProbe:
            httpGet:
              path: /
              port: 8080
YAML
done

n apply -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: client
spec:
  automountServiceAccountToken: false
  nodeSelector:
    topology.kubernetes.io/zone: lab-a
  tolerations:
    - key: node-role.kubernetes.io/control-plane
      operator: Exists
      effect: NoSchedule
  containers:
    - name: client
      image: busybox:1.36
      command: [sh, -c, 'exec sleep 86400']
---
apiVersion: v1
kind: Service
metadata:
  name: default-route
spec:
  selector:
    app: routing-benchmark
  ports:
    - port: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: prefer-zone
spec:
  trafficDistribution: PreferSameZone
  selector:
    app: routing-benchmark
  ports:
    - port: 8080
YAML

n rollout status deploy/server-lab-a --timeout=120s
n rollout status deploy/server-lab-b --timeout=120s
n wait --for=condition=Ready pod/client --timeout=120s

probe() {
    n exec client -- sh -ec '
        service="$1"
        label="$2"
        for _ in $(seq 1 100); do
            if wget -q -T 3 -O /tmp/response "http://$service:8080/"; then
                read -r zone < /tmp/response
                bytes=$(wc -c </tmp/response)
                printf "%s,%s,%s\n" "$label" "$zone" "$bytes"
            else
                printf "%s,error,0\n" "$label"
            fi
        done
    ' -- "$1" "$2"
}

# Wait for the endpoints and topology hints to reach kube-proxy.
for attempt in {1..30}; do
    if [[ "$(n exec client -- wget -q -T 1 -O - http://prefer-zone:8080/ | sed -n '1p')" == lab-a ]]; then
        break
    fi
    if [[ "$attempt" == 30 ]]; then exit 1; fi
    sleep 1
done

samples=$(mktemp "$state/routing-XXXXXXXX.csv")
probe default-route default >> "$samples"
probe prefer-zone prefer >> "$samples"
n scale deploy/server-lab-a --replicas=0
trap 'n scale deploy/server-lab-a --replicas=1 >/dev/null || true; rm -f "$archive"' EXIT
n wait --for=delete pod -l endpoint=lab-a --timeout=90s
for attempt in {1..30}; do
    if [[ "$(n exec client -- wget -q -T 1 -O - http://prefer-zone:8080/ | sed -n '1p')" == lab-b ]]; then
        break
    fi
    if [[ "$attempt" == 30 ]]; then exit 1; fi
    sleep 1
done
probe prefer-zone fallback >> "$samples"
n scale deploy/server-lab-a --replicas=1
trap 'rm -f "$archive"' EXIT

python3 - "$samples" "$state/routing-result.md" <<'PY'
import csv
from pathlib import Path
import sys

samples, report = map(Path, sys.argv[1:])
runs = {name: [] for name in ("default", "prefer", "fallback")}
with samples.open() as file:
    for name, zone, size in csv.reader(file):
        runs[name].append((zone, int(size)))

summary = [
    "# Two-zone routing experiment",
    "",
    "Local Kubernetes 1.36 kind cluster with two nodes labeled as logical zones.",
    "A client in lab-a made 100 requests per case. Successful responses carry a zone",
    "marker and a fixed 32 KiB payload. Counts are application response-body bytes.",
    "",
    "| Case | Requests | Errors | Remote responses | Remote response-body bytes |",
    "| --- | ---: | ---: | ---: | ---: |",
]
for name, rows in runs.items():
    errors = sum(zone == "error" for zone, _ in rows)
    remote = [size for zone, size in rows if zone == "lab-b"]
    assert len(rows) == 100 and errors == 0, (name, len(rows), errors)
    assert all(zone in ("lab-a", "lab-b") and size == 32774 for zone, size in rows), name
    if name == "default":
        assert 0 < len(remote) < 100, name
    elif name == "prefer":
        assert not remote, name
    else:
        assert len(remote) == 100, name
    summary.append(f"| {name} | {len(rows)} | {errors} | {len(remote)} | {sum(remote)} |")
summary += [
    "",
    "The fallback case scales the local endpoint to zero and waits for remote routing",
    "before sampling. The experiment measures healthy-path behavior and post-convergence",
    "fallback, with no estimate of failure transition time, provider-metered bytes,",
    "latency impact, or cloud bill savings.",
]
result = "\n".join(summary) + "\n"
temporary = report.with_suffix(".tmp")
temporary.write_text(result, encoding="utf-8")
temporary.replace(report)
print(result, end="")
PY
