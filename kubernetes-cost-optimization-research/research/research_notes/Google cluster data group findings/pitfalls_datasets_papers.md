# Google ClusterData2019: pitfalls, related datasets, and published uses for CPU rightsizing

Scope note: researched 2026-11-26. Sources are the google/cluster-data GitHub repository, the v3 trace format document (Google Drive PDF), threads in the googleclusterdata-discuss Google Group, and the primary papers. The Google Group web UI shows only recent threads (back to Oct 2024) without login. Older threads were reached through web search. Several key threads have no replies, so "maintainer resolution" is often absent. No BigQuery queries were run.

Key URLs used repeatedly:
- v3 format doc ("Google cluster-usage traces v3", J. Wilkes, versions 2020-04-01 to 2020-08-18): https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view
- ClusterData2019.md: https://github.com/google/cluster-data/blob/master/ClusterData2019.md
- Tirmazi et al., "Borg: the Next Generation", EuroSys 2020 (PDF): https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf
- Bashir et al., "Take it to the Limit", EuroSys 2021 (PDF): https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf

## (a) Pitfalls and surprises when analysing the 2019 trace, with maintainer resolutions

### Takeaway
Most CPU-rightsizing pitfalls are documented in the v3 format doc rather than in group threads. They include alloc-instance usage that already contains its child tasks' usage, CPU "limits" that are soft (usage may exceed them, and a zero request is legal), 5-minute windows with sub-1 Hz sampling, synthesized events (`missing_type`), the special timestamps 0 and 2^63-1 at the trace boundaries, and dedicated-machine omissions. The group threads mostly add access and cost advice: download the JSON from GCS instead of using BigQuery, use the `.json.gz` extension, and expect about 1 TB per cell. They also show that a simulation started mid-trace needs a state warm-up.

### Cited Findings

**Keys and joins**
- Tasks are identified by (collection_id, instance_index). "Tasks with the same job ID and task index can be (and frequently are) stopped and be restarted without assigning a new job ID or index", so a task key maps to several incarnations, which may be on different machines. machine_id is therefore part of a correct per-placement join. Machine IDs may be reused when a machine leaves and returns. "Very rarely" collection IDs are reused after a stop/reconfigure/restart. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- InstanceUsage fields: start_time, end_time, collection_id, instance_index, machine_id, alloc_collection_id (0 if not in an alloc), alloc_instance_index (undefined if not in an alloc), collection_type, average_usage, maximum_usage ("may be omitted or 0 in some cases"), random_sampled_usage (CPU only), assigned_memory, page_cache_memory, cycles_per_instruction, memory_accesses_per_instruction, sample_rate, cpu_usage_distribution (11 percentiles: 0, 10, ..., 100), and tail_cpu_usage_distribution (91 to 99th percentiles). — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Requests are not in instance_usage. They come from the `resource_request` of instance_events (or collection_events), and "represent the maximum amount of CPU or memory an instance is permitted to use (we call this its limit)". — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)

**Alloc-set double counting**
- "The resource usage reported for an alloc instance is the usage for all the tasks running within it during each sampling period." Summing instance_usage rows across both alloc instances (collection_type = alloc set) and the tasks inside them therefore double counts. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Bashir et al. handle this by keeping "only the top level tasks (alloc collection id is 0)". — [Bashir et al. 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Allocs matter for production: only 2% of collections are alloc sets, but they hold 20% of CPU allocation and 18% of RAM. 15% of jobs run in an alloc set, 95% of them production tier. Jobs in allocs have higher average memory utilization (73% vs 41%). — [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)

**Requests: soft CPU limits, zero requests, missing requests**
- Usage can legitimately exceed the request: "tasks are permitted to use free CPU capacity on the machine, so tasks with brief latency-insensitive CPU bursts might usefully run with a requested CPU allocation of 0." — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- For memory the limit is generally a hard bound, but CPU usage "can exceed the assigned limits if the machine's CPU is not overloaded". — [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Missing requests: synthesized records with `missing_type = EXISTS_BUT_NO_CREATION` mean "we may be missing metadata (job name, resource requests, etc.)" and SUBMIT/SCHEDULE may be placed later than they actually happened. Other synthesized types: SNAPSHOT_BUT_NO_TRANSITION, NO_SNAPSHOT_OR_TRANSITION (termination time is a "pessimistic upper bound"), and TRANSITION_MISSING_STEP (mostly rescheduling onto another machine). — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Bashir et al. cap each task's usage at its limit "as if there is resource contention". This is a modelling choice that changes the usage-over-request statistics. — [Bashir et al. 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)

**Censoring at the trace boundaries, and simulating from mid-trace**
- Timestamps are microseconds since 600 s before the trace start. Time 0 means "occurred before the beginning of the trace window" (for example, already-running tasks), and 2^63-1 means after the end. Usage windows "may overlap the beginning or end of the trace". — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Group thread (Jun to Jul 2025): a user starting a CloudSim simulation on a random day crashed on a KILL event for a task submitted earlier. John Wilkes: "You'd need to calculate the set of active tasks (etc) by reading the part of the trace before your start window." He said the only sure way is to "simulate all the start/stop events up to that point", or to treat a kill for an unseen task as a task already running at the window start. He called the error "with your software, not the trace." — [thread zTtOxPd8yCY](https://groups.google.com/g/googleclusterdata-discuss/c/zTtOxPd8yCY)

**Sampling and the meaning of the usage fields**
- Windows are typically 300 s but are shorter if an instance starts, stops, or is updated within the window. Usage is sampled "roughly once per second". `sample_rate` is the samples per second, with a nominal 1 Hz that "system load may cause ... to be lower" (0.5 = every 2 s). Average CPU = ΣU_cpu/T_window. Maximum = max(U_cpu/T_sample). Percentiles are "interpolated values" and "may [have] small discrepancies with other data". — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Records may be missing, and "Missing records do not necessarily indicate that a task was not running". Usage can be 0 while binaries are copied, and a task may be RUNNING "with no process for an extended period". — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Machine-level peaks cannot be recovered by summing per-task maxima. Bashir et al. found that the sum of task-level peaks is "almost 50% higher than the machine-level peak usage" at the median. Validated against internal Borg machine peaks, they chose each task's 90th-percentile (from cpu_usage_distribution) as the peak proxy because it "is greater than the actual peak for more than 95% of the time". — [Bashir et al. 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)

**Units and anonymisation**
- CPU is in GCUs (one GCU is about one core of a nominal base machine, with a per-machine-type conversion) and then normalized to NCUs by dividing by the largest machine's GCU capacity. Memory is divided by the largest machine memory. All cells use the same scaling factors. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Free-text fields are hashed with a keyed cryptographic hash. User and collection names are opaque base64 strings that support equality tests only. `collection_logical_name` normalizes auto-generated names, so recurring runs of the same program (for example MapReduce) usually share one logical name. This is the usual key for "historical runs of the same job" in Autopilot-style recommenders. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Bug: the `user` field in collection_events was empty in the first release. It was fixed on 2020-08-11, when timestamps also changed from uint64 to int64 with values unchanged. Analyses run on BigQuery before August 2020 could not group by user. — [thread WuRDhbI8YzA (Nan Deng)](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)

**Omitted data**
- Dedicated machines are omitted from machine_events. Collections that run only on dedicated machines are omitted entirely. Partially dedicated collections use a special "some dedicated machine" machine_id, and there are no instance_usage rows for instances on dedicated machines. Workloads outside the scheduler are not counted in task usage or machine capacity. Soft constraints are not included. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- When generating the trace, Google found that internal invariants (for example, total instance usage on a machine below its capacity, or a submit before any termination) "were violated occasionally". — [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)

**Size, BigQuery cost, JSON**
- At launch (Apr 2020) the data was BigQuery-only. Wilkes: "Be careful about making queries across the entire dataset to avoid racking up too many Cloud charges", and the traces are "about 2.8TiB". — [thread XNNNggYJ2TU](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)
- On 2020-08-11, Nan Deng added gzipped newline-delimited JSON in GCS buckets `clusterdata_2019_${CELL}` with five tables (collection_events, instance_events, machine_events, machine_attributes, instance_usage) and schemas in `clusterdata_2019_schema`, because "querying BigQuery, although convenient, is expensive to many people." In the JSON, int64 fields appear as strings. — [thread WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- Doc error: the documented `.json.gzip` pattern matched nothing. The correct extension is `.json.gz`, confirmed by Nan Deng and fixed by Wilkes on 2020-08-19. — [thread WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- Size figures conflict:
  - 2.4 TiB compressed, per [ClusterData2019.md](https://github.com/google/cluster-data/blob/master/ClusterData2019.md).
  - 2.8 TiB, or an average of 350 GiB compressed per cell, per [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf).
  - Nan Deng: "The 2.4T number is estimated by BigQuery". In JSON form, `gsutil du` gives 0.82 to 1.08 TB per cell (a: 1,016,104,602,188 B to h: 928,295,684,735 B), summing to about 7.7 TB. — [thread gEpxlK__80g](https://groups.google.com/g/googleclusterdata-discuss/c/gEpxlK__80g)
- The BigQuery datasets are `google.com:google-cluster-data:clusterdata_2019_{a..h}`, and BigQuery use "will consume project" quota. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Parquet: no official Parquet release or Parquet-related thread was found. Formats are BigQuery and JSON (power traces: CSV). — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)

**Workload-shape surprises**
- Group thread (Aug 2025, unanswered): a user who parsed the raw files 00 to 56 into job-to-task CSVs found "most of the jobs contains less than 3 tasks", averages of 3 to 7 tasks per file, and about 5% of jobs with more than 100 tasks, and asked whether this was correct. No maintainer reply. — [thread coVE5udbrvQ](https://groups.google.com/g/googleclusterdata-discuss/c/coVE5udbrvQ)
- This is consistent with the heavy tail in Tirmazi et al.: the top 1% of jobs consume 99.2% of CPU (NCU-hours) and 99.1% of memory. Jobs with ≤1 NCU-hour number about 33.3k with a mean of 1.2 NCU-hours (figure as extracted). — [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Job and task duration (relevant to multi-week jobs): task runtime varies by cell. In cell c more than 98% of tasks are shorter than 24 h, while another cell has only 75% under 24 h. The cell letter is garbled in the PDF text; check Fig. 7(a). — [Bashir et al. 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Other workload facts:
  - The job submission rate is 3.7× higher than in 2011.
  - Free-tier work moved into best-effort batch, which is about 20% of capacity.
  - Large inter-cell variation, for example cell c allocates about 140% of memory capacity to best-effort batch alone.
  - Diurnal skew from time zones: cell g is in Singapore.
  — [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Time zones per cell: a, c, d America/New_York; b, f America/Chicago; e Europe/Helsinki; g Asia/Singapore; h Europe/Brussels. All start at 1 May 2019 00:00 PDT (t = 600 s). — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Hardware details are obfuscated. A group thread "Hardware Configuration Data in Google Cluster Traces" (Oct 2024) exists but was not read. Its title is listed at [group index](https://groups.google.com/g/googleclusterdata-discuss).

### Inferences
- For CPU slack on the 2019 trace, a defensible recipe is:
  1. Take requests from the latest instance_events `resource_request` before each usage window, matched by (collection_id, instance_index, machine_id and time).
  2. Drop alloc-instance rows or child-task rows to avoid double counting.
  3. Exclude or flag `missing_type ≠ 0` instances and zero-request tasks.
  4. Treat instances with timestamp 0 or 2^63-1 as censored.
  5. Report sample_rate-aware statistics.
- Ratios of usage over request greater than 1 for CPU are expected and are not errors.
- A "multi-week job" filter can only be applied to collections whose SUBMIT is at time 0 (left-censored) or that run past the end (right-censored). Within a 31-day trace, no job can be observed for more than about 4.4 weeks.

### Gaps
- No group thread was found that explicitly reports alloc double counting, BigQuery bill blow-ups with dollar figures, or counts of tasks with missing requests. Older threads (2020 to 2023) are not listable without login, so some may exist.
- No posted statistic was found for the number or share of jobs that last two or more weeks.
- The Aug 2025 task-count question and the Apr 2025 power-cell-location question have no answers.

## (b) Related datasets announced or discussed

### Takeaway
The main companion is the 2019 power trace (57 PDUs across 10 cells, 5-minute power utilization, CC-BY). It joins to ClusterData2019 through a machine-to-PDU mapping for cells a to h. Other related datasets are the 2011 trace (one cell, 29 days, about 41 GB, CC-BY) and a few small third-party extracts (Yildiz on GitHub under MIT, a Zenodo CSV under CC-BY 4.0, a figshare copy).

### Cited Findings
- **PowerData2019:** 57 power domains. Two are from cells with the new medium-voltage power plane (MVPP) design, and the rest belong to the eight ClusterData2019 cells. It ships with a colab that reproduces the figures. The licence is CC-BY. — [PowerData2019.md](https://github.com/google/cluster-data/blob/master/PowerData2019.md)
- **Power trace contents:**
  - Scope: one month from 2019-05-01 00:00 PT, 10 clusters, 57 PDUs.
  - Fields:
    - `time`: µs since 600 s before the trace start, in 5-minute intervals, "consistent with the Google borg usage traces".
    - `cell`, `pdu`
    - `measured_power_util`: [0,1], including cooling and other non-IT power.
    - `production_power_util`: estimated by interpolating CPU utilization and idle/busy machine power.
    - `bad_measurement_data`, `bad_production_power_data`: data-quality flags. The doc says "When false, indicates low-confidence", which appears to be inverted wording; verify before filtering.
  - Join: a `machine_to_pdu_mapping` table and CSV maps machines to PDU and cell for cells a to h.
  - Access: BigQuery `google.com:google-cluster-data:powerdata_2019.*` or CSV files in `gs://powerdata_2019/`.
  — [power trace doc](https://github.com/google/cluster-data/blob/master/power_trace_documentation.pdf)
- The power trace's background paper is Sakalkar et al., "Data Center Power Oversubscription with a Medium Voltage Power Plane and Priority-Aware Capping", ASPLOS 2020. — [PowerData2019.md](https://github.com/google/cluster-data/blob/master/PowerData2019.md)
- Group question (Apr 2025, unanswered): how to infer the geographic location of each power-trace cell. — [thread qqImhARalR4](https://groups.google.com/g/googleclusterdata-discuss/c/qqImhARalR4)
- **clusterdata-2011-2:**
  - 29 days from May 2011, one cell of about 12.5k machines (US Eastern), priorities 0 to 11, about 41 GB compressed in GCS bucket `clusterdata-2011-2`, CC-BY.
  - v2.1 added a random 1 s CPU sample per 5-minute usage record.
  - Known anomaly: disk-time-fraction data covers only about the first 14 days.
  — [ClusterData2011_2.md](https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md)
- Version 1 (2009, 7 hours, one cell) is deprecated. The repo also hosts ETA exploratory-testing traces. — [README](https://github.com/google/cluster-data)
- **2011 vs 2019 comparison:** 2019 has 8 cells and 96.4k machines (about 12.0k per cell) vs 12.6k machines in 2011. Priorities run 0 to 450 vs 0 to 11. Alloc sets and vertical scaling are new in 2019. Maintainers suggested the 2011 trace to users who cannot reach Google Cloud (for example, from China). — [Tirmazi et al. 2020](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf); [thread XNNNggYJ2TU](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)
- **Yildiz preprocessed v3 extract** (announced in the group, 2024-11-15):
  - "Preprocessed, cleaned version" of all 8 cells at [github.com/MertYILDIZ19/Google_cluster_usage_traces_v3_all_cells](https://github.com/MertYILDIZ19/Google_cluster_usage_traces_v3_all_cells).
  - Schema: Job_ID, Task_ID, Arrival_Time, CPU, Memory, aimed at dispatching and scheduling research.
  - GitHub API reports an MIT licence. The post says data access is by request.
  — [thread _T7JLpt4yZY](https://groups.google.com/g/googleclusterdata-discuss/c/_T7JLpt4yZY); [repo API](https://api.github.com/repos/MertYILDIZ19/Google_cluster_usage_traces_v3_all_cells)
- **Zenodo "DataCenter-Traces-Datasets"** (Univ. of Seville, v2 2024-12-28):
  - Includes `instance_usage_grouped_300_seconds_month.csv`: average CPU, memory, assigned memory and CPI aggregated to whole-datacenter 300 s bins.
  - About 607 kB, CC BY 4.0. Cells are not specified.
  — [Zenodo 14564935](https://zenodo.org/records/14564935)
- **figshare "Borg Traces dataset"** (26308690): a third-party copy surfaced by search. The page returned HTTP 403, so its contents and licence are unverified. — [figshare](https://figshare.com/articles/dataset/Borg_Traces_dataset/26308690)

### Inferences
- Because the power trace uses the same time base and a machine-to-PDU map, per-PDU CPU usage from instance_usage (after removing alloc double counting) can be lined up directly with `production_power_util` for energy-aware rightsizing claims.
- Third-party extracts drop requests, alloc structure and the usage distributions, so they are unsuitable for request-vs-usage slack studies.

### Gaps
- No Kaggle copy of ClusterData2019 was found.
- The figshare record could not be inspected.
- No other Borg trace release (beyond 2009, 2011 and 2019) was found.

## (c) Papers and open-source tools using the 2019 trace for requests, slack, rightsizing, vertical autoscaling and overcommit

### Takeaway
The canonical comparison points are:
- Tirmazi et al. 2020: all 8 cells. Production-tier CPU usage is about 30% of allocation. Fully autopiloted jobs have the lowest peak-NCU slack.
- Autopilot 2020: 23% slack vs 46% for manual jobs, on internal data rather than the public trace.
- Bashir et al. 2021: cell a, week 1, top-level tasks only, scheduling classes 2 and 3, 90th-percentile peak proxy, Apache-2.0 simulator.

The official bibliography lists few 2019-trace rightsizing papers. Its post-2020 v3 entries are mostly scheduling and dispatching work (Yildiz, Jajoo, Sliwko).

### Cited Findings

**Tirmazi et al., "Borg: the Next Generation", EuroSys 2020** (all 8 cells, full May 2019; most analyses in BigQuery)
- Allocation exceeds capacity: summed limits are "consistently allocated well above 100% of the deployed capacity". Memory over-allocation is now comparable to CPU. — [paper](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- "Compute usage at the production tier is only around 30% of the allocated level, while the memory usage is closer to 65%." For the mid tier, allocation and usage are closer together. Best-effort batch is about 20% of cell capacity. — [paper](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Metric definition: peak NCU slack = max(0, allocated NCU − max NCU) / allocated NCU, computed "for every sampled (5 minute) data point for every task".
- Fig. 14 compares fully autopiloted, constrained and other jobs. Both autoscaling modes beat manual configuration, and "unconstrained autoscaling is the clear winner, reducing the peak NCU slack by more than 25% for the vast majority of jobs". — [paper](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- The trace's `vertical_scaling` field takes the values UNKNOWN, OFF, CONSTRAINED and FULLY_AUTOMATED. — [v3 doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Machine utilization snapshot: day 15, 1:00 to 1:05 pm local time (cell g at 12:00 to 12:05). — [paper](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)

**Rzadca et al., "Autopilot: workload autoscaling at Google", EuroSys 2020**
- Autopilot uses ML on historical job data plus tuned heuristics. Autopiloted jobs have about 23% slack vs 46% for manual jobs, with a roughly 10× reduction in jobs severely hit by OOM. Autopilot-managed jobs account for over 48% of fleet resource usage. — [Google Research page](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/)

**Bashir et al., "Take it to the Limit: Peak Prediction-driven Resource Overcommitment in Datacenters", EuroSys 2021**
- Setup:
  - Trace: v3, "first week data from cell a", with other weeks and cells in §5.5.
  - Only top-level tasks (alloc_collection_id = 0), not filtered by priority.
  - Only latency-sensitive scheduling classes 2 and 3.
  - Each task's peak taken as its 90th percentile, usage capped at limit.
  - The trace's Borg placements are kept.
  — [paper](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Predictors:
  - borg-default: a fixed fraction of the limit.
  - N-sigma: n = 5, 2 h warm-up, 10 h history.
  - RC-like: 99th percentile.
  - max: the maximum of N-sigma and RC-like.
- Metrics: per-machine violation rate, violation severity, and savings ratio, all against a "peak oracle".
- Results: the sum of task peaks is about 50% above the machine peak at the median. A production deployment on about 12,000 machines gave 10 to 16% more usable CPU than no overcommit. The QoS analysis used 5 internal cells that are not in the public trace. — [paper](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Open-source simulator: [googleinterns/cluster-resource-forecast](https://github.com/googleinterns/cluster-resource-forecast). It reads the v3 trace and filters by time, priority, scheduling class and alloc. Apache-2.0, archived, last push 2021-04-28. — [repo API](https://api.github.com/repos/googleinterns/cluster-resource-forecast); [paper](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)

**Christofidi & Doudali, "Do Predictors for Resource Overcommitment Even Predict?", EuroMLSys 2024**
- Evaluates Borg-default (90% × U), percentile-sum (RC-like), N-sigma and the combined "TITTL" predictor.
- TITTL "has an average prediction error of 568%", and predictions exceed the limit 94% of the time.
- Usable savings are about 2% vs 61% with an accurate predictor. The poster gives about 59%.
- The slides do not state the trace version or cells. — [slides](https://www.cl.cam.ac.uk/research/srg/netos/euromlsys2024/slides/P_4_25.pdf); [poster](https://thaleia-dimitradoudali.github.io/docs/2024_EuroMLSys_Poster_Georgia.pdf); [researchr](https://researchr.org/publication/ChristofidiD24)

**Other 2019-trace users (not rightsizing)**
- Bappy et al. 2023 (arXiv 2308.02358, FiCloud) study failures and users. They find "specific users who control more than half of all collection events on a single cluster". — [arXiv](https://arxiv.org/abs/2308.02358)

**Citing papers in the overcommit / rightsizing space**
OpenAlex lists 492 works citing Tirmazi 2020. Those relevant here include:
- Coach (ASPLOS 2025)
- AUDIBLE (ASPLOS 2024)
- HAPPIES (CCGrid 2024): uses a Peak Oracle baseline; the abstract does not name the trace.
- Dynamic Idle Resource Leasing at Meta (SoCC 2024)
- Memory-harvesting VMs (ASPLOS 2022)
- "Divide (CPU Load) and Conquer" (CCGrid 2022)
- RobustScaler (ICDE 2022)
- "Right-Sizing Containers: CPU/Memory Requests, Cgroups V2..." (ICICV 2026)
- "Beyond the Limits" (arXiv 2608.09308, Aug 2026): soft SLO limits cut rescheduling by 49%; the abstract does not say which trace.

Whether each one uses the 2019 trace was not verified. — [OpenAlex citing works](https://api.openalex.org/works?filter=cites:W3021027963); [arXiv 2608.09308](https://arxiv.org/abs/2608.09308); [HAPPIES (AMiner)](https://aminer.org/pub/6705bea301d2a3fbfc259d69/happies-a-history-aware-efficient-cloud-resource-overcommitment-system)

**Official bibliography** ([bibliography.bib](https://github.com/google/cluster-data/blob/master/bibliography.bib), 67 entries, last updated 2026-08-07, [commit log](https://github.com/google/cluster-data/commits/master))
- Recommended citations for 2019: Wilkes2020 (blog announcement), Wilkes2020a (v3 tech report) and Tirmazi2020.
- Post-2020 trace-usage entries:
  - Yildiz 2024–2026: workload generation, dispatching (HPSR 2024, INFOCOM WKSHPS 2025, ITC-36 2025, MedComNet 2025, Performance Evaluation 2026 comparing Google v3 with Alibaba 2018).
  - Jajoo et al. SLearn (arXiv 2021, NSDI 2022, IEEE TCC 2023).
  - Tuns & Spătaru (SYNASC 2023): failure prediction.
  - Sliwko (IEEE Access 2024, IPDPSW 2025): constraint-aware allocation; the abstract mentions 12.5k nodes, i.e. the 2011 cell.
- Bashir et al. 2021 and Autopilot 2020 are not in the bibliography (grep found no entry), even though both use or describe the 2019 data.

### Inferences
- For a new rightsizing paper, the most directly comparable baselines are:
  - Tirmazi's peak-NCU-slack metric split by `vertical_scaling` (all cells).
  - Bashir's cell a, week 1, top-level, scheduling class 2/3 setup with the open simulator.
  Reusing those exact filters makes numbers comparable.
- The bibliography under-represents rightsizing and overcommit work. Contributing a bibtex entry by GitHub PR is the maintainers' preferred route. — [README](https://github.com/google/cluster-data)

### Gaps
- Full text of Autopilot (ACM PDF blocked) was not read, so its exact evaluation population is unverified. The public page does not mention the public trace.
- Whether Christofidi & Doudali used v3 or 2011, and which cells, is not stated in the slides.
- No post-2021 peer-reviewed paper was confirmed (full text read) that uses the 2019 trace specifically for per-task CPU request recommendation or vertical autoscaling. Candidates from the OpenAlex list need full-text checks.
