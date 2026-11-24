# Public production and Kubernetes traces

Historical source notes from the **Public datasets for Kubernetes cost** search. Dataset observations and access caveats are retained here. The [current study](../../../../paper/draft.md) evaluates weekly and monthly CPU and memory forecasts with pod traffic and prior-report feedback.

## Which datasets support the evaluation windows?

### Takeaway

Alibaba v2022 is the best verified production source for workload demand and service dependencies across 7 and 10 days. Google Borg 2019 is a month-long production compute baseline. KubeWatch is the closest public Kubernetes testbed trace for the 7- and 10-day windows.

### Cited Findings

- Alibaba Microservices v2022 spans 13 days and includes 60-second normalized node and container CPU/memory metrics, service call rate and response time, and service dependency graphs. Node and service resource tables can be joined on node ID and time. The published schema has neither measured bytes nor zones, Kubernetes requests or provider bills. The publisher puts the full release at about 2 TB. I confirmed HTTP 200 responses for the first 372,653,302-byte container resource shard and 664,679,794-byte node shard in the official fetch script. Shards are 30 minutes for container resources and 12 hours for node metrics. I found no license in the release readme or Alibaba repository metadata and would verify redistribution terms before publishing any original data. [Publisher schema](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-microservices-v2022/README.md), [Publisher download script](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-microservices-v2022/fetchData.sh)
- KubeWatch provides 11 days of controlled Kubernetes testbed telemetry, with 9 normal days and 2 days of injected anomalies. The Apache 2.0 release documents node CPU, memory and network traffic and pod CPU, memory, state and restarts. Confirmed both endpoint archives support HTTP 206 and valid ZIP headers, with exact sizes of 95,759,335 bytes for node and 119,169,341 for pod. The prepared archives hold anomaly-oriented train/test NumPy arrays. The project workflow includes z-score normalization, so verify the released files' feature identities, units, timestamps and coverage before using them for rightsizing. The 14.5 GB raw archive holds original InfluxDB hourly exports, with decompressed CSVs each estimated at 800 MB to 1 GB. [KubeWatch release](https://zenodo.org/records/20095271), [KubeWatch code and feature scope](https://github.com/nixwl/KubeWatch), [Normalization workflow](https://github.com/nixwl/KubeWatch/tree/main/src/04-dataset-normal/tools/stage2-normal)
- Google Borg 2019 contains a 31-day trace of eight Borg cells, with resource requests, usage and five-minute CPU histograms. The data is CC BY 4.0. The repository describes BigQuery access and about 2.4 TiB compressed. The trace authors separately published Google Cloud Storage access. I confirmed that listing the public cell-a bucket returns instance usage shards, including a first compressed Parquet shard of 36,204,879 bytes. This is Borg scheduling evidence. It does not report Kubernetes pod flow attribution, zones or billing. [Trace documentation](https://github.com/google/cluster-data/blob/master/ClusterData2019.md), [Borg paper](https://john.e-wilkes.com/papers/2020-EuroSys-BorgTNG.pdf), [Author’s storage access update](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA/m/V72KTxEGBgAJ), [Verified bucket listing](https://storage.googleapis.com/clusterdata_2019_a?prefix=instance_usage&max-keys=2)
- Azure's 2019 VM trace is CC BY 4.0 and covers 30 consecutive days, with five-minute VM CPU utilization and VM size metadata. The publisher documents 156 GB compressed. It works as a compute-only VM sensitivity baseline. A 30-day training window leaves no independent future period in this dataset. [Azure dataset and public links](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePublicDatasetV2.md), [Azure license](https://github.com/Azure/AzurePublicDataset/blob/master/LICENSE)

### Inferences

- Alibaba allows up to three days of future evaluation after a 10-day observation window. Select a common cutoff, keep missing measurements missing, and restrict claims to normalized resource and call topology behavior. Normalized call rates cannot be treated as bytes, and service graph traffic estimates need to account for duplicate RPC records documented by Alibaba.
- KubeWatch offers a natural stress-test holdout. A shared cutoff after day 10 uses some injected anomalies in the 10-day training window, so specify what part of the test measures distribution shift. A clean 10-day training window is unavailable in this trace.
- If evaluating a 30-day model on Borg, first verify timestamp endpoints per cell. Even a full 31-day cell allows only a one-day holdout. Keep lab data to test longer held-out periods.

### Gaps

- No verified candidate supplies synchronized absolute node and pod usage, requests, directed per-workload flow bytes, source and destination zones, and billing data over 30 days. Model placement sensitivity with explicit rates and measure real directed traffic independently.

## What can we download immediately and use for a smoke test?

### Takeaway

Download CODEF first for a verified, 1.07 MB Kubernetes CPU and memory archive. Use the small Zenodo microservice CSV to exercise demand replay and reserve larger traces for targeted experiments.

### Cited Findings

- CODEF includes 250,432 worker-level CPU and memory samples over 280.23 aggregate hours across separate controlled Kubernetes experiments. CC BY 4.0. I fetched and read the archive, verified its publisher MD5 `d5c3fb5b1d1ad187f92e84dd82433e52`, and read a real CSV with `Time,Busy User` and percentage observations at 5-second intervals. The listing refers to both 30- and 5-second sampling. Check cadence from each file's timestamp deltas instead of imposing either cadence across the archive. [CODEF publication](https://zenodo.org/records/19005332), [Verified archive](https://zenodo.org/api/records/19005332/files/edge-cloud-infrastructure-codef.tgz/content)
- The 8,184,498-byte Kaggle-independent Zenodo CSV `dataset-replica-mcr-mt.csv` is derived from Alibaba logs, with microservice and container identifiers, replicas, timing and call rate at 30-second intervals. The API marks it CC BY 4.0 with MD5 `148f0b2c9fc14bf65a25ae8d7ef3786b`. I confirmed it serves actual headerless seven-field CSV rows using an HTTP range request. [Zenodo record](https://zenodo.org/records/14245634), [Verified CSV endpoint](https://zenodo.org/api/records/14245634/files/dataset-replica-mcr-mt.csv/content)
- Kaggle's GAMMA Microservices Bottleneck Localization dataset documents controlled bottleneck experiments on Kubernetes and includes application, VM and Kubernetes logs. Its canonical dataset page is indexed and the authors' paper documents the release, but the anonymous API request returned HTTP 404. Procurement and licensing were unverified. The Eadro authors publish their related Social Network and Train Ticket traces, metrics and logs on Zenodo in 78.8 MB and 48.9 MB ZIPs. [GAMMA paper](https://www3.cs.stonybrook.edu/~anshul/www24_gamma.pdf), [Kaggle dataset page](https://www.kaggle.com/datasets/gagansomashekar/microservices-bottleneck-detection-dataset), [Eadro dataset](https://zenodo.org/records/7615394)
- Aalto's published Kubernetes application PCAPs include packet captures, pod metadata and reproducible capture configs. The Zenodo API reports a 22.44 GB ZIP and CC BY 4.0. Useful for testing packet-byte accounting if a bounded sample is needed. [Aalto dataset description](https://research.aalto.fi/en/datasets/kubernetes-application-pcaps/), [Zenodo published archive](https://zenodo.org/records/14338911)

### Inferences

- Use CODEF to exercise parsing, cadence detection, missing-value rules, CPU/memory aggregation and confidence outputs. The aggregate hours across runs do not establish a contiguous 7- or 10-day observation window.
- Use Zenodo call rate and replica data to drive a controlled lab traffic generator. Measure both directed byte counts and actual payload sizes in the lab. Use declared billing rates to label the modeled cost and validate with actual billing only when a representative cloud deployment is approved and available.

### Gaps

- Kaggle download credentials, the archive contents and license were not verified. A public open Zenodo dataset is a practical starting point without that dependency.
