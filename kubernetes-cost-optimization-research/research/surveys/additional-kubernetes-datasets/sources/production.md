# Additional public production traces

Historical source notes from the **Additional Kubernetes research datasets** search. Dataset observations and access caveats are retained here. The [current study](../../../../paper/draft.md) evaluates weekly and monthly CPU and memory forecasts with pod traffic and prior-report feedback.

## Which traces support longer resource and network-throughput evaluation?

### Takeaway

Bitbrains Rnd supplies three months of VM-level provisioned and measured CPU, memory and network throughput. It supports a genuine 30-day observation window with a later holdout and provides an independently measured comparison for resource and aggregate network demand.

### Cited Findings

- The GWA-T-12 release has two enterprise-VM traces. FastStorage covers 1,250 VMs for one month and Rnd covers 500 VMs for three months in three monthly directories. Each VM CSV reports provisioned CPU cores/MHz, CPU usage MHz/percent, provisioned and active memory KB, disk throughput, and network RX/TX KB/s. The paper specifies five-minute sampling. HTTP 206 checks from this workspace returned ZIP signatures and total sizes of 134,047,207 and 163,099,172 bytes, respectively. A remote range read of `rnd/2013-7/1.csv` confirmed the fields and nonzero network measurements. Its header and publisher website label the timestamp milliseconds, but the first two values were `1372629804` and `1372630104`. Those values are Unix seconds and differ by 300, agreeing with the paper's cadence. Verify timestamps per file instead of applying the declared unit without checking. The source requires acknowledgement to Bitbrains on published material and asks that users cite its CCGrid paper. The landing page does not name a permissive data redistribution license. [GWA-T-12 specification and attribution](https://atlarge-research.com/gwa-t-12/), [FastStorage ZIP](https://atlarge-research.com/gwa-traces/gwa_t_12_fastStorage.zip), [Rnd ZIP](https://atlarge-research.com/gwa-traces/gwa_t_12_rnd.zip), [Companion paper](https://atlarge-research.com/pdfs/2015-shen-statistical.pdf)
- Azure Public Dataset V1 offers 30 consecutive days in one geographic region for roughly two million VMs. It provides five-minute min/mean/max CPU utilization, VM capacity, and timestamps, but the memory field is provisioned size and the schema contains no network measurements. The full trace is 78.5 GB compressed across 128 files. I confirmed a public HTTP 206 response with the actual 1,255-byte schema CSV. The repository publishes the data under CC BY 4.0. [Dataset V1](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV1.md), [Download links](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV1Links.txt), [License](https://github.com/Azure/AzurePublicDataset/blob/master/LICENSE)
- Huawei's 2023 CC BY 4.0 private FaaS trace has 141 sampled days out of 235 for 200 functions, pooling availability zones. It includes function requests and delay at second/minute cadence, plus minute-level percent CPU/memory usage averaged across a function's pods, allocated resources, and replica counts. CPU allocation is normalized and memory allocation is in MB. The 2025 production release gives 31 days of regional time series and cold-start events. The explicitly documented per-request pod CPU/memory sample and pod ID apply to one published request day, and measurements average the entire pod over a request's execution. Published file links are through Google Drive. Archive contents and sizes were not independently verified. [Huawei license and index](https://github.com/sir-lab/data-release), [2023 schema and downloads](https://github.com/sir-lab/data-release/blob/main/README_data_release_2023.md), [2025 schema and downloads](https://github.com/sir-lab/data-release/blob/main/README_data_release_2025.md)

### Inferences

- Use Rnd for the 7-, 10-, and 30-day sensitivity exercise on provisioned versus observed usage with aligned future dates. Confirm per-VM continuity and identity across monthly files first. Replay measured RX/TX as a marginal workload feature, with assumptions about interval integration and applicability written down.
- Use Huawei 2023 or 2025 to exercise burst and cold-start handling. Confirm actual continuity before assigning a 30-day lookback. Group by function or regional series in accordance with the published granularity.
- Azure V1 is an independent CPU-only check against Borg. It leaves no later data for evaluation if a full 30-day lookback is used.

### Gaps

- Bitbrains network throughput has no remote endpoint, pod identity, billing class, or availability-zone mapping. No direct network savings can be validated on it. Huawei provides useful timing and resource signals, with no directed service bytes or per-node cloud bills in the release schemas.

## What does Alibaba 2018 add beyond Alibaba 2022?

### Takeaway

Alibaba 2018 provides a separate eight-day production trace with container CPU reservations, application groups, anonymous failure domains, and normalized network activity at machine and container levels.

### Cited Findings

- The release covers about 4,000 machines, running co-located online and batch workloads under Sigma and Fuxi, for eight days. Machine metadata has two failure-domain levels and core count. Container metadata has machine ID, application deployment group, CPU request/limit where 100 means one core, and normalized memory. Both usage tables include normalized network RX and TX values in a 0 to 100 scale. Usage timestamps are seconds relative to the beginning of the observation period. The publisher documents invalid sentinel values of -1 and 101 for some fields. Failure-domain labels cannot be assumed to mean cloud availability zones. [Release and checksums](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/trace_2018.md), [Schema](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)
- The publisher documents a direct fetch path as an alternative to its survey. Verified public HTTPS 206 responses with gzip magic for machine metadata (92,432 bytes), container metadata (2,491,220 bytes), machine usage (1,774,523,160 bytes), and container usage (29,208,338,602 bytes). The download script also pulls unrelated batch tables, so download only selected archives directly. I found no explicit redistribution terms in the owning public repository's metadata. [Publisher download script](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/fetchData.sh), [Direct container metadata](https://aliopentrace.oss-cn-beijing.aliyuncs.com/v2018Traces/container_meta.tar.gz)

### Inferences

- Use 7 days and a matched final-day holdout to compare reservation slack and failure-domain-aware placement logic. Keep the 10- and 30-day experiments on longer datasets. Download the two small metadata archives for join and constraint smoke tests before considering usage archives.

### Gaps

- Normalized network usage and memory cannot be converted into billable bytes or absolute memory without calibration. The trace does not include node costs, peer-level transfer measurements, service latency, cloud invoices, or Kubernetes manifests.
