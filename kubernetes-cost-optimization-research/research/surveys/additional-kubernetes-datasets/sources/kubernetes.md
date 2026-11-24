# Additional public Kubernetes workload datasets

Historical source notes from the **Additional Kubernetes research datasets** search. Dataset observations and access caveats are retained here. The [current study](../../../../paper/draft.md) evaluates weekly and monthly CPU and memory forecasts with pod traffic and prior-report feedback.

## Which released datasets have actual usage and resource requests?

### Takeaway

Start with CERIT-SC to compare declared requests against observed per-pod usage. Its year-long production academic workload is especially useful for a first capacity study when the unit of analysis is a completed pod. The trace records pod-lifetime summaries.

### Cited Findings

- **CERIT-SC 2021–2022** covers July 2021 through June 2022 and contains 292,238 pods according to the release archive and ZIP header. Each row has a pod name and UUID, namespace, lifecycle timestamps, CPU and memory requests and limits, measured average/minimum/maximum CPU and memory over the pod lifetime, and GPU requests. The format lists no node column, network data, or usage timestamps within a pod lifetime. The paper describes a shorter 90-day snapshot with over 60,000 pods, so cite the release archive for the expanded trace. [JSSPP workload archive and schema](https://jsspp.org/workload/index.php?page=kubernetes), [Paper](https://jsspp.org/papers22/6.pdf)
- Verified direct access without credentials using an HTTP byte-range request. The server returned HTTP 206, 20,262,694 bytes total, and the decompressed sample began with a trace header declaring 292,238 pods. The archive documents decimal commas, missing lifecycle timestamps encoded as -1, and the e-Infrastruktura CZ acknowledgment and paper citation. An explicit redistribution license was not visible in the archive. [Direct ZIP](https://jsspp.org/workload/logs/2022/CERIT-SC-K8s-log.zip), [Archive and acknowledgment](https://jsspp.org/workload/index.php?page=kubernetes)
- **CERIT-SC 2025** is promising as a follow-up. The archive describes CPU traces for 2025, except March 30, with anonymized pod and namespace, node identifier, usage summaries, requests and limits, and start/end dates. The download link is labeled “to appear” and points to a directory. No usable release file was verified. [2025 archive schema](https://jsspp.org/workload/index.php?page=kubernetes25), [2026 paper listing](https://www.muni.cz/en/research/publications/2565602)

### Inferences

- Start with distribution and coverage checks such as the shares of completed pods with zero/absent requests and a time-weighted request-to-average or request-to-peak comparison in a chronological holdout. A conservative baseline may consume lifetime summaries from pods whose end timestamp falls before the recommendation cutoff. A timestamped per-pod peak occurring after that cutoff cannot be reconstructed from lifetime aggregates.
- Use pod UUID to track records and keep a fixed workload grouping rule documented before scoring. Report capacity waste or simulate packing with explicit assumed node constraints. The released trace cannot establish original placement, actual node-hours saved, or true per-pod resource time-series quantiles.

### Gaps

- No access to the 2025 archive was verified. The earlier archive can support chronological comparisons across groups of pods, with lifetime statistics and appropriate censoring. Replaying 7, 10, and 30 days of usage from the same continuously running pod requires a different dataset.

## Which released dataset has actual placement and node capacities?

### Takeaway

Use the Athena Research Center telco experiment to replay scheduling demand and node capacity on a real Kubernetes deployment when measured CPU/memory utilization is not required.

### Cited Findings

- **Resource Demands and Nodes Availability in Telco Datacenter** describes an operational AWS Kubernetes cluster running controlled stress-ng workloads with configured HPA demand patterns. It covers approximately 20 days (2023-10-13 through 2023-11-02) at 30-second granularity. Pod tables identify pod UID, serving node, requested CPU/memory/GPU and scenario. The node table contains allocatable resources and status. Demands are configured requests, so do not infer usage or rightsizing error from these rows. [Scientific Data paper and sample table](https://pmc.ncbi.nlm.nih.gov/articles/PMC11192893/), [Zenodo dataset DOI](https://doi.org/10.5281/zenodo.10245448)
- Zenodo returned HTTP 403 here, but the authors' GitHub repository provides directly accessible mirrors. I verified HTTP 206 and decompressed only the first 64 KiB of the 30,352,126-byte scenario A ZIP and 5,585,334-byte node ZIP. The CSV headers confirm pod UID-to-node and matching timestamps on both tables. GitHub's repository directory has seven pod scenario ZIPs totaling approximately 364 MB plus the node ZIP. DataCite metadata lists CC BY 4.0. [Authors' project repository](https://github.com/athenarc/arcadia-project/tree/master/resource-demand-open-data), [Scenario A mirror](https://raw.githubusercontent.com/athenarc/arcadia-project/master/resource-demand-open-data/data/pods_request_scenario_A.csv.zip), [Node mirror](https://raw.githubusercontent.com/athenarc/arcadia-project/master/resource-demand-open-data/data/nodes_allocatable.csv.zip), [DataCite license metadata](https://api.datacite.org/dois/10.5281/zenodo.10245448)

### Inferences

- Use the overlapping pod and node samples to reproduce demand-versus-capacity and test eligible capacity alternatives. Partition analysis by scenario and published experimental regime. Keep original placement separate from simulator-generated placements, and account for the node table's inactive state rather than treating every listed node as continuously ready.
- Baseline against the observed request and node state. A proposed alternative that reduces resource headroom can be labeled as simulated compute savings only after a feasibility model and pricing schedule. Pair it with live telemetry for rightsizing and measured network.

### Gaps

- The record spans multiple experimental phases, and a 30-day train window is impossible here. Verify that a single consistent phase or a deliberately defined multiregime evaluation supports each shorter lookback before comparing results. Traffic or billing outcomes are not fields in the verified sample.

## What is useful as a small public smoke-test source?

### Takeaway

Use the small production Prometheus CPU series for a quick chronological 7-versus-10-day forecasting or ingestion smoke test. Use node-level lab series for testing ingestion and rates at higher frequency.

### Cited Findings

- **Anonymized production Kubernetes CPU usage** from January 10–25, 2022 is a single aggregate computed as a five-minute rate over process CPU, summed across a namespace. The repository explicitly marks a January 17 outage. Verified the 162,035-byte JSON downloaded from GitHub, with one unnamed series and 4,435 samples. The repository has an MIT license file. [Provenance and PromQL](https://github.com/saibot94/cpu-dataset-prometheus), [Data file pinned by Git blob](https://api.github.com/repos/saibot94/cpu-dataset-prometheus/git/blobs/d2c8c1eb6d3b391ef07860d310740bde6bfa843f), [MIT license](https://github.com/saibot94/cpu-dataset-prometheus/blob/main/LICENSE)
- **CODEF Dynamic Cloud–Edge Resource Demand Dataset** describes controlled Kubernetes scaling and stress tests with Prometheus node-level CPU and memory at five-second intervals, collected across experimental runs. The Zenodo record advertises a 1.1 MB archive and DataCite declares CC BY 4.0. Direct Zenodo requests returned HTTP 403 in this environment, so the payload was not verified. [Zenodo record and methodology](https://zenodo.org/records/19005332), [DataCite license metadata](https://api.datacite.org/dois/10.5281/zenodo.19005332)

### Inferences

- Preserve the distinction among production aggregated CPU, completed pod lifetime measurements, and lab demand placement. They can validate distinct pipeline stages. Combined conclusions require overlapping identifiers and measurement intervals within one source.

### Gaps

- No verified candidate in this search combines production Kubernetes pod workload identity, node and zone assignment, requests, actual usage time series, directed byte traffic, and cloud bill attribution over 30 days. The public capacity benchmarks and controlled cross-zone lab therefore support complementary evaluations.
