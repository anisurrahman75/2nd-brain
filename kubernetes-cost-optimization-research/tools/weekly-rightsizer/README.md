# Weekly CPU rightsizer

This report-only CronJob recommends a shared **total CPU request per pod** for each Deployment and StatefulSet in its namespace. It publishes next week's UTC blocks on Wednesday at 00:00. An operator decides whether and how to distribute a recommended pod total among its containers.

## Run locally with the recorded fixtures

Use Python 3.10+ with the system IANA timezone database. From the project root:

```sh
cd tools/weekly-rightsizer
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
demo=$(mktemp -d)
PYTHONPATH=. python3 tests/replay.py "$demo"
cat "$demo/reports/1796774400/report.md"
```

The replay exercises the production query decoder, forecast, scoring, selector and PVC file format. Its transport serves checked-in synthetic Prometheus HTTP matrix bodies (gzip JSON). Week two shifts the timestamps by seven days and repeats the usage pattern. A fixture client supplies the Kubernetes list results. Use a fresh directory for each two-week replay.

## Run in a cluster

Use Kubernetes 1.27+ with CronJob time zone support, an accessible Prometheus query endpoint, kube-state-metrics, container CPU counters, and a storage class that can provision the claim in the base. Build from the **project root** so the image includes the two original experiment modules:

```sh
docker build -f tools/weekly-rightsizer/Dockerfile -t weekly-rightsizer:prototype .
kubectl kustomize tools/weekly-rightsizer/base
```

Make the image available to the cluster and set the CronJob image reference accordingly. Set `prometheus-url` in the settings ConfigMap to the internal HTTP(S) endpoint for your namespace's metrics. The included client assumes that endpoint accepts queries from the Job without additional credentials. Adjust the CPU bounds and policy settings before issuing reports. Install into the namespace whose applications will be measured, using an explicitly selected deployment context and namespace:

```sh
kubectl --context "$DEPLOY_CONTEXT" -n "$REPORT_NAMESPACE" apply -k tools/weekly-rightsizer/base
```

The ServiceAccount can list pods and ReplicaSets in that namespace. The Job reads its mounted service account token and CA for Kubernetes HTTPS. The current snapshot comes from running, non-terminating pods. Each run must start within an hour of the weekly boundary. The Markdown report appears in Job logs. Both report formats and optional Prometheus text exposition are in the PVC under `/state/reports/<issue-unix-seconds>/`. A scraper or textfile collector can pick up the latest completed `report.prom`; the Job itself exits.

## Measurement and selection

- The range queries cover 2,016 five-minute endpoints in the previous week. They use `rate(container_cpu_usage_seconds_total[5m])`, CPU requests from `kube_pod_container_resource_requests`, and controller identity from `kube_pod_owner`. Deployment ownership follows `kube_replicaset_owner`. The queries assume a single cluster and one consistent cAdvisor CPU representation per container. ReplicaSet joins use names in Prometheus and UIDs in the live API.
- Within a bin, all expected regular containers must have both a request sample and measured usage. Their rates sum to pod CPU. The maximum observed bin in each pod-hour feeds F0. Historical request samples establish container coverage; the live API provides the starting request. Heterogeneous pod requests or container sets, unknown requests, init containers, pod overhead and pod-level resources cause abstention. Owner samples define the coverage denominator, so missing owner telemetry can hide gaps. Historical controller labels identify workload names, which can span a same-name recreation within a lookback.
- The package imports the original `policies.py` and `trace.py` from `experiments/one-report-google2019`. The lookback must cover all seven days, have positive p95 CPU and cover at least 90% of observed owner time. F0 runs in UTC over replica-hour peaks. Each of its 12 candidates is rounded up to whole millicores, clamped to the configured per-pod bounds, and archived at issue time.
- At the next issue the old candidates are scored against the newly closed observations from their original starting request and scale. Gaps, owner UID replacements and insufficient coverage skip that close. The state retains a score vector per eligible week and controller UID. Selection recomputes cost with the configured change penalty. It averages weeks within each other workload, then gives every such workload one vote in the namespace prior. This is a rolling fleet prior for deployment; the paper evaluation uses a fixed development cohort.
- P chooses the cheapest feasible candidate, with the paper's frequency, cost and grid-order fallback. E combines the prior with the sum of its own closed vectors, weighted by `prior_strength` and the number of own weeks. Without own reports E equals P. Without any fleet reports the bootstrap P is the first grid entry (0.99, one block/day). With own reports alone E uses their empirical scores. An empty E feasible set falls back to P. The JSON includes fallback flags and history counts.
- **Expected reserved CPU-hours saved** assumes today's replica count and request would otherwise stay constant for all 168 hours. Negative savings indicate additional reservation. **Estimated shortfall risk** is the selected policy's historical estimate of the fraction of observed pod-hours exceeding the recommendation. It is null before any evidence. **Changes** counts transitions from the actual current request through the blocks, counting equal adjacent values once only when entering the value.

## State and settings

The PVC stores `state.json` plus a lock. A replacement store can implement `transaction()` as a context manager yielding a mutable JSON document, serializing writers and committing on successful exit. The file store uses an advisory lock and same-directory atomic replacement. A retry at the same cutoff republishes the saved report. Use a filesystem with POSIX locking and atomic rename. State and weekly reports accumulate on the volume. Keep separate directories per cluster, namespace and bounds so score vectors describe comparable policies.

`shortfall_target` is a fraction in [0, 1], `prior_strength` is a nonnegative integer in workload-weeks, and `change_penalty` is nonnegative cost per request transition. `min_mcpu` and `max_mcpu` bound each pod recommendation in whole millicores. Remove `--metrics` from the Job arguments to omit the text exposition.
