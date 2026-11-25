# Kubernetes collector

Build with `make collector` from the project root. The in-cluster collector reads pod and node inventory from the API and resource measurements from kubelet summaries. The [project guide](../README.md) describes the service account, certificates and lab setup.

## Raw retention

Previously the collector stored one uncompressed raw JSON snapshot per scrape on its PVC and expired it after 35 days by default. The report runner streamed recent snapshots into the analyzer and kept the resulting summaries. Neither path preserved months of raw history automatically. Collection uses kubelet directly and is independent of Prometheus retention.

The collector now writes each successful scrape to both stores. The rolling store still serves `-export`. The archive defaults to `raw/` under `-data` (normally `/data/raw` on the PVC). Set `-raw-dir=/path/on/persistent/storage` to choose another directory. Use one directory per cluster on a filesystem supporting file and directory sync and exclusive advisory locks. The archive starts with the first new scrape. Existing rolling files can still be exported within their retention window.

Each UTC day has one `YYYY-MM-DD.ndjson.gz` file. Each scrape appends a complete gzip member containing one JSON line and syncs the file. Rotation syncs the directory entry. There is no automatic archive expiry. On restart the writer validates the latest day, removes an incomplete final member if present, and resumes after the last complete snapshot. A checksum or schema failure stops collection and preserves the file for inspection. Archive write errors also stop collection and surface in the process log.

## Reading the data

From the project root, validate a copy of the daily files or stream records in filename order. Both modes work offline.

```sh
./collector/collector -raw-check /backup/cluster-a/raw/*.ndjson.gz
./collector/collector -raw-read /backup/cluster-a/raw/2026-11-24.ndjson.gz
```

The validator checks member checksums, NDJSON framing, schema and collector versions (supported schema and nonempty collector version), filename date, increasing timestamps within each file, pod identity and Running replica counts. Use complete files for validation. For continuity, compare successive snapshot times with the configured scrape interval and check each metric's own time and availability before scoring exposure.

| Schema v1 field | Meaning |
|---|---|
| `schemaVersion`, `collectorVersion`, `time` | Format version, collector release, and UTC inventory timestamp for this scrape. |
| `pods[].cpu`, `memory`, `network` | Kubelet metric objects carry their own observation times. CPU is usage in nanocores, memory is working-set bytes, and RX/TX are cumulative byte counters. Keep missing fields unknown and preserve measured zeros. Traffic rates require two observations of the same pod UID with increasing metric times and no counter reset. Host-network traffic is omitted. |
| `pods[].spec.containers[].resources` | Requests and limits for each regular container in API quantity strings. The snapshot also preserves init containers and their restart policies, pod-level resource settings, and pod overhead when present. Per-container kubelet measurements are under `pods[].containers[]` and join by container name. |
| `pods[].metadata`, `status.phase`, `runningReplicas` | Group within a namespace by the immediate controller's kind, name and UID in `ownerReferences` (`controller: true`). Standalone pods use their own name and UID. Each pod carries its group's count of listed pods in Running phase, including peers lacking metrics. Count the value once per group per snapshot. A Deployment rollout can produce multiple ReplicaSet identities. Desired replicas and scaled-to-zero workloads are outside this pod inventory. |
| `nodes[]` | Node inventory, allocatable resources and observed kubelet data provide placement and scrape coverage context. |

## Capacity and backup

At a 60-second interval, budget 1,440 scrapes/day. The three-pod fixture in `TestCollectArchive` produces about 490 compressed bytes/scrape, or **0.23 MiB per listed pod per day** including shared node and record overhead. It has one populated pod, one host-network pod and one pending pod. A planning scenario of 500 compressed bytes per pod per scrape gives **0.69 MiB/pod/day**, about **6.0 GiB for 100 pods over 90 days**. Both figures scale inversely with the interval. Measure actual daily file bytes divided by average listed pods on representative complete days. Container count, names, metric coverage and shared compression affect the result. Budget separately for the rolling store, free space and backup copies. The sample manifest requests a 2 GiB PVC.

Copy completed days to independent storage after a newer daily file appears. For example, with a mounted archive and an existing backup directory, run the following from the project root, replacing the date and paths. Keep cluster directories separate and retain the digest alongside the copy.

```sh
day=2026-11-24.ndjson.gz
(cd /mnt/collector/raw && sha256sum "$day") > "/backup/cluster-a/raw/$day.sha256"
cp "/mnt/collector/raw/$day" "/backup/cluster-a/raw/$day"
(cd /backup/cluster-a/raw && sha256sum -c "$day.sha256")
./collector/collector -raw-check "/backup/cluster-a/raw/$day"
```

For the active day, stop the writer or take a consistent volume snapshot before copying. Validate restored files with their original filenames. An intact archive can still contain gaps from missed scrapes or unavailable kubelets.
