# Dataset catalog

For the main experiment, check for simultaneous pod RX/TX, CPU and memory, workload identity across restarts, replica counts and chronological coverage. Requests support underuse estimates. A 30-day lookback plus one weekly holdout needs 37 consecutive days, while a full calendar-month holdout needs 58–61 days with the same lookback. Testing feedback needs additional completed periods. Use partial releases only for the fields they actually measure. See the [evaluation design](../paper/draft.md).

Keep each release manifest in Git. Store the corresponding bytes under its ignored raw directory and generated tables under processed. Freeze local telemetry under local-lab/<snapshot-id>/payload and track the manifest alongside it.

- [Google ClusterData2019 trace v3](google-clusterdata-2019/v3/README.md) — Eight Borg cells, May 2019, from the public GCS buckets. `fetch.sh` streams MD5-verified parquet shards into projected local tables.
- [CODEF worker resource demand](codef/19005332/README.md) — Controlled Kubernetes worker CPU and memory runs. Measure cadence from each series. The backtest selects CPU CSVs with Time and Idle.
- [KubeWatch multi-level Kubernetes monitoring dataset](kubewatch/20095271/README.md) — Processed node and pod arrays contain timestamps, normalized features and anomaly labels. Confirm feature units before applying sizing rules.
- [A trace of microservice time, call rate, and number of replicas](microservice-demand/14245634/README.md) — Headerless seven-column Alibaba-derived trace. Service call rates can drive synthetic load. Converting calls to bytes requires a measured payload size.
- [NetObserv OpenShift flow sample](netobserv/e558447ab659/README.md) — Pod-pair identity and byte aggregation fixture.
