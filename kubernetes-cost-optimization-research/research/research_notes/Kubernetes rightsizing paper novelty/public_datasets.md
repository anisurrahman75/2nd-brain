# Public datasets and traces for evaluating a Kubernetes cost-optimization paper

Scope: datasets that could evaluate (1) time-varying per-container CPU-request planning to minimize node-hours, (2) traffic-normalized CPU efficiency, and (3) cross-zone traffic cost. Checked against primary READMEs and schema files in November 2026. The author's current catalog has CODEF (Zenodo 19005332), KubeWatch (Zenodo 20095271), microservice-demand (Zenodo 14245634) and a NetObserv flow sample (see `data/README.md` in the workspace).

## Q1. Candidate dataset table (fields, scale, access)

### Takeaway
No single public trace has all the fields. Per-container CPU usage, CPU request/limit, node assignment and node capacity appear together only in **Google ClusterData2019** (31 days, normalized units) and **Alibaba cluster-trace-v2018** (8 days). Per-container CPU aligned with per-container call rates and call graphs is available only in **Alibaba microservices v2021/v2022** (12 h / 13 days). Neither of those has requests/limits, node capacity or zones. The one notable new release, **Azure Pod 2026**, has AKS pod requests/limits but no usage and no node assignment.

### Summary table

Legend: Y = present, N = absent, ~ = partial or normalized. "Req/Lim" means CPU request/limit. Every cell is sourced in the per-dataset findings below.

| Dataset | Provider / year | Duration | Granularity | Scale | CPU usage | Mem | Req/Lim | Node assignment | Node capacity | Request rate / RPC / net bytes | Call graph | Zone | License / access |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ClusterData2019 (Borg v3) | Google, 2019 | May 2019 (1 month) | 300 s windows with CPU percentile histograms | 8 cells | Y (avg, max, random sample, percentiles; NCU) | Y (normalized) | Y (`resource_request`; memory limit as `assigned_memory`) | Y (`machine_id`) | Y (`capacity`, NCU) | N | N (parent/child jobs only) | N (cell only) | CC-BY 4.0; BigQuery; ~2.4 TiB |
| ClusterData2011 (v2) | Google, 2011 | May 2011 | (see gaps) | 1 cell, ~12.5k machines | Y | Y | Y | Y | Y | N | N | N | CC-BY 4.0 |
| cluster-trace-v2018 | Alibaba, 2018 | ~8 days | (interval not stated; see gaps) | ~4,000 machines; online containers + batch | Y (`cpu_util_percent`) | Y (normalized) | Y (`cpu_request`, `cpu_limit`, 100 = 1 core) | Y (`machine_id`) | Y (`cpu_num`; mem normalized) | ~ (`net_in`/`net_out` normalized 0–100) | N | ~ (`failure_domain_1/2`) | No license stated; survey optional; 48 GB compressed / ~280 GB raw |
| cluster-trace-v2017 | Alibaba, 2017 | 12 h | — | ~1,300 machines | (not checked) | | | | | | | | |
| cluster-trace-microservices-v2021 | Alibaba, 2021 | 12 h | node 30 s; MS 60 s | 1,300+ nodes; 1,300+ MS / 90,000+ containers (resource); 20,000+ MS (call graph) | Y (`cpu_utilization` per container) | Y | N | Y (`nodeid`) | N | Y (per-container MCR by type: RPC/HTTP/MQ) | Y (0.5 % sampled, 20M+ graphs) | N | No license stated; ~61 GiB |
| cluster-trace-microservices-v2022 | Alibaba, 2022 | 13 days | 60 s | 470,000+ containers; 28,000+ MS; "over 10k" vs "40,000+" nodes (README inconsistent) | Y (normalized) | Y | N | Y (`nodeid`) | N | Y (per-container MCR + RT for RPC, HTTP, MQ, MC, DB; normalized) | Y (with instance IDs, 20M+ graphs) | N | No license stated; ~2 TB total |
| GPU traces v2020/v2023/v2025/v2026, v2026-MaaS, GenAI | Alibaba, 2020–2026 | 2–6 months for some | — | up to 155,410 GPUs | GPU/AI focus | | | | | | | | |
| Azure VM Traces V2 | Microsoft, 2019 | 30 days | 5 min (min/avg/max CPU) | 2,695,548 VMs | Y (VM level) | N (bucket only) | ~ (core-count bucket) | N | N | N | N | N | CC-BY 4.0 (repo); 156 GB compressed |
| Azure VM Traces V1 | Microsoft, 2017 | — | — | ~2M VMs | Y (VM level) | | | | | | | | CC-BY 4.0 (repo) |
| Azure Pod Dataset 2026 | Microsoft (AKS), 2026 | 7 days | ms timestamps; 672 shards of 15 min | 85,570,448 pod records | **N** | N | Y (aggregate millicores, rounded to powers of 2) | N | N | N | N | N | CC-BY 4.0; 1.64 GiB |
| Azure Functions 2019 / 2021 | Microsoft | 2 weeks | per-minute invocations (2019); per-invocation (2021) | — | N | memory per app (2019) | N | N | N | Y (invocations) | N | N | CC-BY 4.0 |
| Huawei Private 2023 (FaaS) | Huawei Cloud, 2023 | 141 days of data within 235 days | per minute (requests also per second) | 200 functions | Y (per function, averaged over pods) | Y | Y (CPU limit) | N | N | Y (requests) | N | N (all AZs combined) | CC BY 4.0 |
| Huawei Public 2023 (FaaS) | Huawei Cloud, 2023 | 26 days | per minute | 5,093 functions, 1 AZ | N | N | N | N | N | Y (requests only) | N | 1 AZ | CC BY 4.0 |
| Huawei cold-start 2025 (FaaS) | Huawei Cloud, 2025 | 31 days | raw requests + aggregated series | 5 regions; 85B requests | per-request CPU (millicores) per EuroSys'25 | Y | (unclear) | N | N | Y | N | regions | CC BY 4.0 |
| RCAEval (RE1/RE2/RE3) | RMIT, 2024 | short failure-injection cases | — | Online Boutique (12), Sock Shop (15), Train Ticket (64 services) | Y | Y | (unclear) | (unclear) | N | traces (RE2/RE3) | Y (from traces) | N | MIT (RE1 per a citing paper) |
| Bitbrains GWA-T-12 / Materna GWA-T-13 | TU Delft GWA | (could not verify) | | | VM CPU | VM mem | (CPU provisioned) | N | N | VM net rx/tx KB/s | N | N | GWA site unreachable |
| CODEF (author's) | Zenodo 19005332, 2026 | short controlled runs | 5 s | 1–100 pod batches | node-level only | node | N | — | — | N | N | N | Zenodo |

### Cited Findings

**Google ClusterData2019**
- Covers eight Borg cells for May 2019; the data and documentation are CC-BY 4.0. Users must join a Google Group and give a reason — [google/cluster-data README](https://github.com/google/cluster-data)
- Data is ~2.4 TiB compressed and accessible only through BigQuery. CPU usage is a histogram for each 5-minute period — [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)
- `MachineEvent.capacity` is in "Normalized GCUs (NCUs)" and normalized RAM bytes, and "may be smaller than the physical machine's raw capacity" — [clusterdata_trace_format_v3.proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- `InstanceEvent` has `machine_id` (0 = NO_MACHINE, -1 = DEDICATED_MACHINE), `resource_request` (normalized), `priority`, `scheduling_class` and `alloc_collection_id`. `CollectionEvent` has `vertical_scaling` (UNKNOWN/OFF/CONSTRAINED/FULLY_AUTOMATED) — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- `InstanceUsage` has `average_usage`, `maximum_usage` (may be missing), `random_sample_usage` (CPU only), `assigned_memory` (memory limit), `sample_rate`, `cpu_usage_distribution` (10 percentiles) and `tail_cpu_usage_distribution` (91st–99th). Windows are "typically 300s" — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- The trace includes alloc sets and job parent/child relationships. It has no end-user data — [Google Research blog](https://research.google/blog/yet-more-google-compute-cluster-trace-data/)
- Reference paper: Tirmazi et al., "Borg: the Next Generation", EuroSys 2020, which analyses 8 Borg clusters for May 2019 — [Google Research pubs](https://research.google/pubs/borg-the-next-generation/)
- PowerData2019 (57 power domains, May 2019) is designed to pair with ClusterData2019 — [google/cluster-data README](https://github.com/google/cluster-data)
- ClusterData2011 covers one cell of ~12.5k machines in May 2011 — [google/cluster-data README](https://github.com/google/cluster-data)

**Alibaba cluster-trace-v2018**
- About 8 days and about 4,000 machines. Some values (memory, disk) are normalized to [0,100] "for confidential reason", and invalid values are -1 or 101. The archive is ~48 GB compressed and ~280 GB extracted (`container_usage` 28 GB) — [trace_2018.md](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/trace_2018.md)
- `container_meta`: `container_id`, `machine_id`, `time_stamp`, `app_du` (application group), `status`, `cpu_request` and `cpu_limit` (100 = 1 core), `mem_size` (normalized) — [schema.txt](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)
- `machine_meta`: `cpu_num`, normalized `mem_size`, `failure_domain_1/2` and `status`. `container_usage`: `cpu_util_percent`, `mem_util_percent`, `cpi`, `mem_gps`, `mpki`, `net_in`/`net_out` (normalized [0,100]) and `disk_io_percent` — [schema.txt](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)
- No license is stated in the README. A survey is optional, and there are separate China and overseas download links — [trace_2018.md](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/trace_2018.md)

**Alibaba cluster-trace-microservices-v2021**
- 12 hours (timestamps 0–43,200,000 ms). Node metrics every 30 s and microservice metrics every 60 s. Over 1,300 nodes, over 1,300 microservices in 90,000+ containers, and 20M+ call graphs sampled at 0.5 % — [v2021 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)
- Tables: node (`cpu_utilization`, `memory_utilization`); MS metrics (`msname`, `msinstanceid`, `nodeid`, `cpu_utilization`, `memory_utilization`); MCR/RT (`consumerRPC`, `providerRPC`, `HTTP`, `providerMQ`, `consumerMQ`, each with `_MCR` calls/s and `_RT` ms); CallGraph (`traceid`, `rpcid`, `um`, `rpctype`, `interface`, `dm`, `rt`) — [v2021 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)
- Paper: Luo et al., "Characterizing Microservice Dependency and Performance: Alibaba Trace Analysis", SoCC '21, pp. 412–426 — [v2021 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)

**Alibaba cluster-trace-microservices-v2022**
- 13 days in 2022 at 60 s for Node, MSResource and MSRTMCR. Over 470,000 containers and over 28,000 microservices (17,000+ in the call graph). The README gives node counts as both "over ten thousand" and "40000+". Utilization and MCR are normalized (MCR max–min to 0–1). About 2 TB for 13 days — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- MSRTMCR is keyed by `msname`, `msinstanceid` and `nodeid`, with RT/MCR pairs for `providerrpc`, `consumerrpc`, `writemc`, `readmc`, `writedb`, `readdb`, `consumermq`, `providermq` and `http`. MSCallGraph includes `uminstanceid`/`dminstanceid` — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- The README describes no request/limit, zone or license fields — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- Paper: Luo et al., "The Power of Prediction: Microservice Auto Scaling via Workload Learning", SoCC 2022 — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)

**Other Alibaba traces (repo root)**
- The repo lists v2017 (12 h, ~1,300 machines), gpu-v2020 (2 months, ~1,800 machines, NSDI'22), microarchitecture-v2022 (ICPP'22), gpu-v2023 (~1,200 machines, ATC'23), gpu-v2025 (DLRM inference, NSDI'25), gpu-v2026 (6 months, 37,707 GPU servers, OSDI'26), v2026-GenAI, v2026-maas (6 months of LLM inference, ATC'26) and v2026-spot-gpu (undocumented) — [alibaba/clusterdata](https://github.com/alibaba/clusterdata)

**Azure Public Dataset**
- VM Traces V2: 30 consecutive days, 2,695,548 VMs and 104,371,713 VM-hours. Per-VM CPU min/avg/max every 5 minutes, plus core-count and memory buckets and encrypted deployment ID. No memory or network time series. 156 GB compressed — [AzurePublicDatasetV2.md](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md)
- The repo licenses data CC-BY-4.0 and code MIT. Other datasets: V1 2017 (~2M VMs), Packing 2020, Functions 2019 (2 weeks, per-minute invocations), Functions 2021, LLM inference 2023/2024, LMM 2025, VM Noise 2024 and GitHub Copilot agent 2026 — [AzurePublicDataset README](https://github.com/Azure/AzurePublicDataset)
- **Azure Pod 2026** (AKS): 7 days and 85,570,448 pod records in 672 15-minute CSV shards. Fields: `requested_cpu`/`limit_cpu` (millicores), memory request/limit (MiB), `num_containers` and pseudonymous namespace and image-bundle IDs. Values are aggregates rounded down to powers of two, "not measured usage". No node assignment or usage. Sampling fraction unspecified. CC-BY 4.0. Paper: Yu et al., "Unipool", SIGOPS ATC 2026 — [AzurePodDataset2026.md](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePodDataset2026.md)

**Huawei Cloud (sir-lab/data-release)**
- Huawei Private 2023: 200 functions, 141 days of data collected over 235 days. Per-minute CPU usage, memory usage, CPU limit, memory limit and instances (pod count), plus requests and delays per second and per minute. Values are averaged or summed over pods (no per-pod data) — [README_data_release_2023.md](https://github.com/sir-lab/data-release/blob/main/README_data_release_2023.md)
- Huawei Public 2023: 5,093 functions, 26 days, one AZ, per-minute requests only — [README_data_release_2023.md](https://github.com/sir-lab/data-release/blob/main/README_data_release_2023.md)
- Cold-start 2025: 31 days, 5 regions, 85 billion requests, 19 metrics per function. CC BY 4.0. Papers: SoCC 2023 "How Does It Function?" and EuroSys 2025 "Serverless Cold Starts and Where to Find Them" — [sir-lab/data-release](https://github.com/sir-lab/data-release)
- The EuroSys 2025 paper's per-request schema records CPU usage in millicores — [arXiv 2410.06145 (via search)](https://arxiv.org/html/2410.06145v1)
- The repo has no Huawei VM, container or microservice traces — [sir-lab/data-release](https://github.com/sir-lab/data-release)

**Benchmark-generated microservice telemetry**
- RCAEval: 735 failure cases from Online Boutique (12 services), Sock Shop (15) and Train Ticket (64), across 11 fault types. RE1 is metrics only (375 cases). RE2 (270) and RE3 (90) add logs and traces — [Zenodo 14504480](https://zenodo.org/record/14504480); [arXiv 2412.17015](https://arxiv.org/html/2412.17015v1)
- RE1 column schemas differ by system and fault type — [arXiv 2609.27069](https://arxiv.org/pdf/2609.27069)

**Other 2023–2026 Kubernetes-specific public data**
- Search found CODEF (Zenodo 19005332, node-level CPU and memory at 5 s from controlled 1–100 pod runs), a Mendeley 2024 HPA dataset (CPU load, packet rates, pod counts) and an IEEE DataPort 50-run CPU-limit benchmark. None is a production per-container trace with requests — [Zenodo 19005332](https://zenodo.org/records/19005332); [Mendeley ks9vbv5pb2](https://data.mendeley.com/datasets/ks9vbv5pb2/1); [IEEE DataPort](https://ieee-dataport.org/documents/kubernetes-cpu-limits-and-inference-benchmark-throughput-50-run-records)

### Inferences
- Alibaba v2018 is the closest match for use (1) in real units. It has container `cpu_request`/`cpu_limit` in cores, `machine_id`, machine `cpu_num`, and per-container CPU utilization. Its online containers are long-running services (`app_du` groups), which fits the Kubernetes Deployment mental model.
- Google 2019 is the only per-instance trace with requests, placement and capacity that spans about a month, but all CPU values are in NCU. It also has `vertical_scaling` labels (Autopilot), which are directly relevant baselines for a rightsizing paper.
- The Alibaba microservice traces are the only production source that aligns per-container CPU with per-container call rates by protocol. For use (2) they are clearly better than the author's microservice-demand (Zenodo 14245634), which per the catalog README is a seven-column Alibaba-derived subset with no CPU.
- None of the four datasets in the author's catalog has production-scale per-container requests and usage together. Google 2019 and Alibaba v2018 fill that gap.

### Gaps
- Exact sampling interval of Alibaba v2018 `container_usage` was not stated in the README or schema fetched (commonly cited as ~10 s in secondary literature, unverified here).
- Total machine count for Google 2019 (all 8 cells) was not confirmed: the Tirmazi PDF returned HTTP 403 and the Drive-hosted v3 doc needs sign-in.
- Bitbrains GWA-T-12 and Materna GWA-T-13 could not be verified. The GWA site (gwa.ewi.tudelft.nl) did not resolve, and the TU Delft report PDF was not parseable. A citing paper lists Bitbrains fields as CPU usage %, memory usage and provisioned (KB), and network rx/tx throughput (KB/s) ([arXiv 2212.03547](https://arxiv.org/pdf/2212.03547)). Its VM count and duration are unverified.
- The DeathStarBench and TrainTicket standalone datasets beyond RCAEval were not surveyed in depth.
- Licenses for the Alibaba traces are not stated in the READMEs checked.

## Q2. Exact durations, sampling, request+usage co-presence, call-rate alignment

### Takeaway
CPU request and CPU usage coexist per container only in Google 2019/2011 and Alibaba v2018, plus the Huawei Private 2023 data at function level (limit, not request). Call rate aligned per container with CPU at the same 60 s cadence and the same `msinstanceid` key is available only in Alibaba microservices v2021/v2022.

### Cited Findings
- Google 2019: May 2019 with 300 s usage windows. Request (`resource_request`) is on InstanceEvent and usage is on InstanceUsage, joinable by instance. No request-rate field — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto); [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)
- Alibaba v2018: 8 days. `container_meta.cpu_request` and `cpu_limit` with `container_usage.cpu_util_percent` per `container_id`/`machine_id`. Network is normalized `net_in`/`net_out`, with no RPC rate — [schema.txt](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)
- Alibaba v2021: 12 h at 60 s, with MS metrics and MCR keyed by `msinstanceid`. No request/limit fields — [v2021 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)
- Alibaba v2022: 13 days at 60 s. MSResource and MSRTMCR share `msinstanceid` and `nodeid`. Both CPU and MCR are normalized. No request/limit fields — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- Azure V2: 30 days at 5 min, VM CPU only. Azure Pod 2026: 7 days of requests/limits with no usage — [V2 doc](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md); [Pod 2026 doc](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePodDataset2026.md)
- Huawei Private 2023: per-minute requests aligned with per-minute CPU usage, CPU limit and instance count per function — [README 2023](https://github.com/sir-lab/data-release/blob/main/README_data_release_2023.md)

### Inferences
- For traffic-normalized CPU (CPU per request), the Alibaba v2022 MSRTMCR + MSResource join on `msinstanceid` gives container-level alignment. Normalization makes absolute CPU-per-call meaningless, but ratios over time within one container still work.
- Huawei Private 2023 gives the longest aligned requests-vs-CPU series (141 days, per function) with a limit field, though it is FaaS rather than Kubernetes Deployments.

### Gaps
- Whether Alibaba v2022 normalization is per microservice or global (which affects cross-service comparison) is not stated in the README.

## Q3. Which dataset gives ≥30 days of per-container data?

### Takeaway
Only **Google ClusterData2019** (May 2019, one month, 300 s windows) offers about 30 days of per-container (instance) usage with requests, placement and capacity. A calendar-month holdout is not possible from it, because the author's catalog needs 37 days for a 30-day lookback plus a one-week holdout. **Huawei Private 2023** (141 days) is the longest series with requests aligned to CPU, but it is aggregated per function, not per container. Azure V2 (30 days) is per VM only. The longest Alibaba per-container trace is 13 days (v2022).

### Cited Findings
- Google 2019 covers "the month of May 2019" — [Google Research pubs](https://research.google/pubs/borg-the-next-generation/); [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md)
- Huawei Private: "141 days of data, collected over 235 days", per minute, aggregated over pods — [README 2023](https://github.com/sir-lab/data-release/blob/main/README_data_release_2023.md)
- Huawei 2025 cold-start: 31 days — [sir-lab/data-release](https://github.com/sir-lab/data-release)
- Azure V2: 30 consecutive days — [V2 doc](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md)
- Alibaba v2022: 13 days; v2018: ~8 days; v2021: 12 h — [v2022](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022); [v2018](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/trace_2018.md); [v2021](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)
- The author's catalog states that a 30-day lookback plus a weekly holdout needs 37 consecutive days, and a full calendar-month holdout needs 58–61 days — workspace `data/README.md`

### Inferences
- With Google 2019, use rolling weekly holdouts (for example, a 21-day lookback and 7-day test, rolled) instead of monthly holdouts.
- Monthly holdouts would require either Huawei Private (function level, 141 days) or the author's own long-running collection lab.
- Many Borg instances are short-lived batch tasks. Filtering to long-lived, high-priority (production-tier) collections that persist for the whole month is needed. How many survive the full 31 days was not determined.

### Gaps
- No public per-container Kubernetes trace with ≥37 continuous days was found.
- The count of Google 2019 instances spanning the full month is unknown.

## Q4. Ranking per use

### Takeaway
(1) Request planning / node-hours: Google 2019 > Alibaba v2018 > Alibaba v2022 > Azure V2 (VM proxy) > CODEF. (2) Traffic-normalized CPU: Alibaba v2022 > Alibaba v2021 > Huawei Private 2023 > Alibaba v2018 (normalized net bytes) > microservice-demand. (3) Cross-zone traffic: no public dataset has zone labels on call graphs. Alibaba v2022 or v2021 call graphs with a synthetic zone assignment are the best available, followed by RCAEval/DeathStarBench-style traces for small topologies.

### Cited Findings
- Use (1) needs usage, requests, node and capacity. Google 2019 has all four (normalized), and Alibaba v2018 has all four (CPU in cores, memory normalized) — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto); [schema.txt](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)
- Alibaba v2022 has `nodeid` per container but no node capacity or requests. Node utilization only — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- Use (2): Alibaba v2022/v2021 per-container MCR by protocol — [v2022](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022); [v2021](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)
- Use (3): the call graphs give `um`→`dm` with instance IDs (v2022) and RT, but the README describes no zone field and no payload bytes — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- Azure Pod 2026 has no usage or placement, so it can only provide a realistic request-size distribution prior — [Pod 2026 doc](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePodDataset2026.md)

### Inferences
- Recommended combination: Google 2019 as the primary trace for use (1) (production scale, about a month, includes Autopilot `vertical_scaling` labels as a baseline), with Alibaba v2018 as a second, real-core cross-check. Use Alibaba v2022 for use (2) and as the call-graph source for use (3), with zone assignment simulated and bytes estimated from calls × an assumed or measured payload size. Keep NetObserv and the collection lab for real-byte validation.
- Azure Pod 2026 is useful for showing request over-provisioning patterns in AKS (power-of-two rounding notwithstanding), not for evaluation.

### Gaps
- No public trace was found that pairs per-edge network bytes with zone labels. Cross-zone cost evaluation will require simulation or the author's own lab.

## Q5. Practical gotchas

### Takeaway
Normalization (Google NCU; Alibaba memory/network/MCR), missing node capacity (Alibaba microservice traces), no requests (Alibaba microservice traces, Azure V2), no usage (Azure Pod 2026), function-level aggregation (Huawei), very large sizes (2–2.4 TB), and missing licenses (Alibaba) are the main issues.

### Cited Findings
- Google capacity is in NCU and may be below raw hardware. `maximum_usage` may be missing. Windows can be shorter than 300 s at instance start or end. Access is BigQuery-only (~2.4 TiB) and requires joining a Google Group — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto); [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md); [README](https://github.com/google/cluster-data)
- Alibaba v2018 normalizes memory, disk and network to [0,100], with -1/101 as invalid markers. There are separate China and overseas mirrors (issue #49) — [trace_2018.md](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/trace_2018.md); [schema.txt](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)
- Alibaba v2022 normalizes utilization and MCR. The full set is about 2 TB, with per-hour files (CallGraph ~4 GiB/h, MSRTMCR ~3 GiB/h). The README's node counts are inconsistent — [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- Alibaba v2021 call graphs are 0.5 % sampled, and RPC calls appear twice (once from each side) — [v2021 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021)
- Azure Pod 2026 rounds requests and limits down to powers of two, may be "unsuitable for direct use in a Kubernetes API request", has an unspecified sampling fraction, and a missing deletion time is not necessarily right-censoring — [Pod 2026 doc](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePodDataset2026.md)
- Huawei Private aggregates CPU, memory and limits over all pods of a function — [README 2023](https://github.com/sir-lab/data-release/blob/main/README_data_release_2023.md)
- Azure V2 IDs are encrypted, and memory is a bucket only — [V2 doc](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md)

### Inferences
- Node-hour savings computed on Google 2019 should be reported in normalized capacity units (machine-equivalents), not dollars, unless an explicit NCU-to-vCPU mapping is assumed and stated.
- For Alibaba v2018, `cpu_util_percent` per container must be converted to cores. Whether it is relative to the request, the limit or the host is not stated in the schema, so verify it empirically before computing slack.
- For Alibaba microservice traces, node capacity must be assumed (for example, homogeneous nodes) to compute node-hours.

### Gaps
- The reference base of `container_usage.cpu_util_percent` in Alibaba v2018 is unspecified in the schema.
- Whether Alibaba microservice-trace normalization preserves per-container CPU-per-call ratios is not documented.
