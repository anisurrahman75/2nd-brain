# Google ClusterData2019 (trace v3) schema semantics for replaying weekly per-workload CPU request recommendations

Source key (used below):
- **[v3doc]** "Google cluster-usage traces v3" schema document, linked from the repo (doc history: first published 2020-04-01, last listed revision 2020-08-18) — https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view
- **[proto]** `clusterdata_trace_format_v3.proto`, which the v3doc calls the "master definition of the fields" — https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto
- **[repo]** ClusterData2019.md — https://github.com/google/cluster-data/blob/master/ClusterData2019.md
- **[BorgNG]** Tirmazi et al., "Borg: the Next Generation", EuroSys 2020 — https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf
- Group threads are cited by URL.

Method note: Google Groups threads were fetched directly. The 2019-specific threads I could reach say little about field semantics. The maintainers (John Wilkes, Nan Deng) mostly point people to the v3doc ([An9ATNclkW8](https://groups.google.com/g/googleclusterdata-discuss/c/An9ATNclkW8), [XNNNggYJ2TU](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)). Most semantics therefore come from the v3doc and the proto, cross-checked against BorgNG. The fetch tool also truncated long threads, so some later replies may be missing.

## Time: origin, offset, wall-clock and local calendar, trace length, special timestamps

### Takeaway
The trace clock is microseconds since 600 s *before* the trace start. Trace start (t = 600 s = 600,000,000 µs) is 1 May 2019 00:00 PDT for all eight cells, even though each cell sits in its own local time zone. The trace covers 31 days. Timestamp 0 means "before the trace window" and 2^63−1 means "after the trace window."

### Cited Findings
- Exact definition: "Each record has a timestamp, which is in microseconds since 600 seconds before the beginning of the trace period, and recorded as a 64 bit integer (i.e., an event 20 seconds after the start of the trace would have a timestamp=620s)." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- The proto comments say only "Timestamp, in microseconds since the start of the trace" and do not mention the 600 s offset. The prose v3doc is more specific and should take precedence. — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto); [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Special values: "A time of 0 represents events that occurred before the beginning of the trace window" (e.g., machines existing at start, or things submitted or scheduled before the start). "A time of 2^63-1 (MAXINT) represents events that occur after the end of the trace window (e.g., if there is a data collection failure near the end of the trace window)." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Usage times are treated differently: "the maximum measurement length is 300 seconds. We apply the same start-time offset to these times as we do for events inside the trace window… a measurement interval may overlap the beginning or end of the trace." Usage precision is "to the nearest second" but reported in µs. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Clock drift: "Timestamps are approximate… small disagreements in timestamps may reflect clock drift between machines." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Per-cell table "Trace start (t=600s) / Timezone": a = 1 May 2019 00:00 PDT, America/New York; b = PDT, America/Chicago; c = PDT, America/New York; d = PDT, America/New York; e = PDT, Europe/Helsinki; f = PDT, America/Chicago; g = PDT, Asia/Singapore; h = PDT, Europe/Brussels. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- BorgNG confirms the convention of a shared PDT origin with local cells. It reports that "the load at midnight PDT was much higher in cell g in Singapore where it was 3pm, than in the others where it was 2 or 3am locally in the USA." Its Figure 6 uses "1:00 to 1:05pm in the local timezone, apart from cell g, for which we used 12 noon… because it is in Singapore, which does not observe daylight savings time." — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Trace length: the BorgNG summary table lists the 2019 trace as "May 2019", "31 days", 8 cells. The announcement says only "the month of May 2019." — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf); [announcement, J. Wilkes 2020-04-02](https://groups.google.com/g/googleclusterdata-discuss/c/XNNNggYJ2TU)
- Timestamps were changed from uint64 to int64 in an August 2020 data fix ("Changing all timestamps from uint64 to int64"). The same fix filled the collection_events `user` field, which "was left empty" because of a bug. — [Nan Deng, 2020-08-11](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)

### Inferences
- Wall-clock conversion: `utc = 2019-05-01T07:00:00Z + (time_us − 600e6) µs`. 00:00 PDT is UTC−7; all of May 2019 is in PDT, so no DST transition falls in the window. Then convert to the cell's IANA zone for local hour and day of week. 1 May 2019 was a Wednesday, so local calendar days start on Wednesday. For a/c/d in New York, trace start is 03:00 local; for g in Singapore it is 15:00 local; for e in Helsinki and h in Brussels it is 10:00 and 09:00 local (CEST/EEST).
- A 31-day trace contains 4 full Wed–Tue weeks plus 3 days. For weekly replay windows, either anchor weeks on local Monday (giving partial first and last weeks) or use 7×24 h blocks from trace start.
- Filter out events with `time == 0` or `time == 2^63−1` before computing durations, and treat `time == 0` SUBMIT/SCHEDULE as "already running at start."

### Gaps
- I found no maintainer post that explains *why* the time origin is PDT for non-US cells, or that confirms the exact end timestamp (31 × 86400 s + 600 s). The 31 days come from BorgNG, not the v3doc.
- I found no group thread on the 600 s offset or time zones. The v3doc table is the only official statement.

## instance_usage: windows, aggregates, percentiles, units, gaps

### Takeaway
Each row is one non-overlapping measurement window per instance, typically 300 s but shorter at start, stop or update. Usage is sampled at about 1 Hz. `average_usage.cpus` is CPU-seconds per second averaged over the window. `maximum_usage` is the maximum 1 s sample rate. The two distribution vectors give 11 coarse percentiles (0, 10, …, 100) plus 9 tail percentiles (91–99) of the per-sample CPU rate, interpolated. All values are in NCUs.

### Cited Findings
- "We report usage values from a series of non-overlapping measurement windows for each instance. The windows are typically 5 minutes (300s) long, although may be shorter if the instance starts, stops, or is updated within that time period. The measurements may extend for up to tens of seconds after an instance is terminated, or (rarely) for a few minutes." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- CPU aggregation: average = ∑(U_cpu)/T_window; maximum = max(U_cpu/T_sample); "We also compute percentiles for the window using the U_cpu values. All raw data is normalized to NCUs." Memory average = ∑(U_mem×T_sample)/T_window; memory max = max(U_mem). — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `average_usage` is "the average usage… across the portion of the window in which the instance is scheduled." `maximum_usage` is the "largest observed usage during the window; it may be omitted or 0 in some cases." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `random_sampled_usage` is "the observed usage during a randomly-selected 1s sample in the window; CPU data only… For long-running tasks, this data can be used to build a reasonably accurate stochastic model of CPU usage." The v3doc names the field `random_sampled_usage`, not `random_sample_usage`. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `assigned_memory` is "the average memory limit (upper bound) for this instance given to the OS kernel by the Borglet." `page_cache_memory` is "the average memory used for the instance's file page cache." `cycles_per_instruction` is "the mean CPI during the window." `memory_accesses_per_instruction` is the mean MAI (from last-level cache misses). CPI and MAI come from performance counters and "not all machines collect this data." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `sample_rate` is "the number of samples taken per second during the window. The nominal target is 1 Hz, but system load may cause this to be lower (… every 2s, the sample_rate would be 0.5)." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `cpu_usage_distribution` holds "11 coarsely-spaced percentiles…: 0%ile (minimum), 10%ile, 20%ile, … 90%ile, 100%ile (maximum)". `tail_cpu_usage_distribution` holds "9 finely-spaced percentiles…: 91%ile … 99%ile". — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Percentile definition: "the NCU usage for the 90%ile represents the CPU consumption that 90% of the CPU usage samples during the window would be equal to or smaller than (i.e., we are providing values from the cumulative distribution function, or CDF). Because these percentiles are interpolated values, there may be small discrepancies with other data." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- BorgNG describes the two vectors together as "a 21-element histogram of CPU utilization for each 5 minute sampling period, biased towards high percentiles." That is 11 + 9 = 20 values, so the "21" in BorgNG does not match the v3doc count of 20. — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf); [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Units: "CPU usage (also known as CPU rate) is measured in units of NCU seconds per second: if a task is using two GCUs all the time, it will be reflected as a usage of 2.0 GCU-s/s before normalization." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Gaps: "A few measurement records may be missing because of limitations in our reporting systems. Missing records do not necessarily indicate that a task was not running." Usage can legitimately be 0 while binaries are being copied, and "a task may be in state RUNNING with no process for an extended period of time." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Alloc nesting: "The resource usage reported for an alloc instance is the usage for all the tasks running within it." Usage rows carry `alloc_collection_id` (0 if not in an alloc), `alloc_instance_index` ("undefined if the instance is not running inside an alloc") and `collection_type` (job or alloc set). — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Dedicated machines: "there are no entries in the InstanceUsage table for instances running on dedicated machines." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- A Google engineer (Nan Deng) recommended the instance usage table for container-workload prediction research. — [gEpxlK__80g, 2020-08-21](https://groups.google.com/g/googleclusterdata-discuss/c/gEpxlK__80g)

### Inferences
- To avoid double counting, sum usage over job tasks (`collection_type = 0`) **or** over alloc instances, never both. Alloc-instance usage already includes the tasks nested inside it.
- For weekly recommendations, weight each window by `(end_time − start_time)` because short windows exist. A p95 or p99 over a week can be approximated from per-window tail percentiles, but it is not an exact weekly percentile because the vectors are per-window and interpolated.
- `maximum_usage.cpus` and the 100th percentile of `cpu_usage_distribution` should be roughly equal, but the interpolation note warns of small discrepancies. `maximum_usage` can be 0 or missing, so the percentile vector is a safer source of peaks.
- Because missing rows do not mean the task stopped, use instance_events (SCHEDULE to terminal event) to get running intervals rather than inferring them from gaps in usage rows.

### Gaps
- I found no maintainer thread on overlapping windows. The v3doc says windows are "non-overlapping" per instance, so any overlap observed in the data would be an anomaly the docs do not cover.
- The interpolation method for the percentiles (e.g., linear between order statistics) is not specified.
- Neither source explains how a window is split when a task is updated (UPDATE_RUNNING) mid-window, beyond saying the window "may be shorter."

## Requests, limits, vertical_scaling (Autopilot), normalization

### Takeaway
`resource_request` (on instance_events) is the per-instance CPU/RAM request *as of submit or last update*. Borg treats it as the instance's **limit**. CPU is work-conserving, so usage can exceed it. Request changes appear as UPDATE_PENDING or UPDATE_RUNNING events. `vertical_scaling` (collection_events) labels whether Autopilot set the requests: OFF = user-set, CONSTRAINED = autoscaled within user bounds, FULLY_AUTOMATED = autoscaled without bounds.

### Cited Findings
- `resource_request` is "the CPU and memory resources requested for the instance (a Resources structure)". Proto: "The resources requested when the instance was submitted or last updated." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view); [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- In the proto, `resource_request` is a field of the InstanceEvent message only (field 12). The CollectionEvent message has no request field. — [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- Request = limit: "The resource requests represent the maximum amount of CPU or memory an instance is permitted to use (we call this its limit). Tasks using more than their limit may be throttled (for resources like CPU) or killed (for resources like memory)." Also, "tasks are permitted to use free CPU capacity on the machine, so tasks with brief latency-insensitive CPU bursts might usefully run with a requested CPU allocation of 0." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- BorgNG: the limit "is configured based on the requested resources… For memory, the limit is generally a hard bound… but for CPU the system is typically configured to be work conserving, meaning the CPU usage can exceed the assigned limits if the machine's CPU is not overloaded." — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Update events: UPDATE_PENDING means "a thing's scheduling class, resource requirements, or constraints were updated while it was waiting to be scheduled". UPDATE_RUNNING is the same "while it was running (scheduled)." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `vertical_scaling`: "if enabled, the system determines how much CPU and RAM to request for the collection rather than requiring the user to specify them manually." Values: UNKNOWN (0, "rare"), OFF (1, "disabled, e.g., in the collection creation request"), CONSTRAINED (2, "enabled, with user-supplied lower and/or upper bounds for GCU and/or RAM"), FULLY_AUTOMATED (3, "enabled, with no user-provided bounds"). — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view); [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- BorgNG on Autopilot: it "automatically predicts a job's resource usage, and adjusts its resource limits dynamically. The trace indicates which jobs were subject to this autoscaling." Autopilot "makes use of historical data from previous runs of the same or similar jobs in order to configure the initial resource request, and then continually adjusts the resource limits as the job executes." — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- BorgNG metric to reuse: "peak NCU slack = max(0, allocated NCU − max NCU) / allocated NCU", computed "for every sampled (5 minute) data point for every task". Result: "unconstrained autoscaling is the clear winner, reducing the peak NCU slack by more than 25% for the vast majority of jobs." — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)
- Autopilot co-author Krzysztof Rządca (2022) said the Autopilot paper used internal data, not the public trace. The trace lacks "the information about the kind of the algorithm" driving each autoscaler and spans only a month. He pointed to BorgNG Fig. 14 (CPU) as the figure that is reproducible from the 2019 trace. He said memory was the paper's focus because under-prediction leads to an "out-of-memory error", which is harder to handle than CPU throttling. — [xDMFIQaADaY](https://groups.google.com/g/googleclusterdata-discuss/c/xDMFIQaADaY)
- Normalization: CPU is in GCUs ("One GCU represents one CPU-core's worth of compute on a nominal base machine… set for each machine type so that 1 GCU delivers about the same amount of useful computation"). Values are divided by "the largest GCU capacity of the machines in the traces" to give NCUs in [0,1]. "All of the traces are normalized using the same scaling factors." Memory is divided by the max machine memory across all traces. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Rounding: rescaled values are rounded to "max(1.0/2^10, max_value/2^20)" granularity, "using the same rescaling factors across all of the v3 traces." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)

### Inferences
- Replay baseline: build a per-instance request time series by taking the `resource_request.cpus` of the latest instance event at or before each usage window. For `vertical_scaling = OFF` this is the user-set baseline. For CONSTRAINED and FULLY_AUTOMATED, the request series *is* Autopilot's recommendation, so these collections are a ready-made comparison against a replayed recommender.
- Requests and usage share the same NCU scaling and both are machine-type-independent (GCU-based), so request vs. usage comparisons across machines in a cell and across cells are valid without per-platform correction.
- Since CPU "request" is a soft limit (work-conserving), usage > request in the trace is normal, not a data error.

### Gaps
- No source says how often Autopilot emits UPDATE_RUNNING events, or whether every Autopilot limit change becomes a trace event, or only some of them. No group thread addresses this.
- No source says whether `vertical_scaling` can change during a collection's life. It is a collection-event field, so it could appear differently on later events, but I found no statement either way.
- The trace has no separate "request vs. limit" fields. Any Kubernetes-style distinction has to be imposed by the analyst.

## Events, lifecycles, priorities, scheduling class, names and recurring jobs

### Takeaway
Event type codes are SUBMIT=0, QUEUE=1, ENABLE=2, SCHEDULE=3, EVICT=4, FAIL=5, FINISH=6, KILL=7, LOST=8, UPDATE_PENDING=9, UPDATE_RUNNING=10. Synthesized records carry a non-zero `missing_type`. Priority tiers are free ≤99, best-effort batch 100–115, mid 116–119, production 120–359, and monitoring ≥360. `collection_logical_name` is the field for grouping recurring runs of the same program.

### Cited Findings
- Event enum values and meanings are given in [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto). Further semantics: SCHEDULE "for collections… occurs the first time any of its instances is scheduled." EVICT covers preemption, overcommit, machine loss, or (rarely) data loss. KILL covers user or driver cancellation, parent exit, or a dependency ending, and uncertain terminations are also mapped to KILL. LOST means "a record indicating its termination was missing." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Restarts: "If a thing that has just been EVICTed or KILLed, or has FAILed, remains runnable, a SUBMIT event will appear immediately after the descheduling event." SUBMIT and SCHEDULE can share the same microsecond, and both at 0 means it was running before the trace. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `missing_type`: NONE=0, SNAPSHOT_BUT_NO_TRANSITION=1 (timestamp is the snapshot's), NO_SNAPSHOT_OR_TRANSITION=2 (termination time is "a pessimistic upper bound"), EXISTS_BUT_NO_CREATION=3 ("we may be missing metadata (job name, resource requests, etc.)… and we may have placed SCHEDULE or SUBMIT events later than they actually are"), TRANSITION_MISSING_STEP=4, TOO_MANY_EVENTS=5 (proto only; the v3doc does not describe it). — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view); [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- Instance identity: tasks are (collection_id, instance_index) and "can be (and frequently are) stopped and be restarted without assigning a new job ID or index." Collection IDs are never reused, and "Usually, restarting a job will generate a new job ID but keep the same job name and user name." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- `parent_collection_id`: "The collection will be killed if/when its parent terminates." A job has at most one parent, for example a MapReduce master and its workers. `start_after_collection_ids` lists jobs that must finish successfully first. It is under-represented because "most users who desire this functionality use systems outside Borg." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Priority tiers (v3doc, revised 2020-08-10): Free ≤99; Best-effort batch 100–115; Mid 116–119; Production 120–359; Monitoring ≥360. The v3doc notes BorgNG "mistakenly reported" best-effort batch as 110–115. Raw priorities range from 0 to 450. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view); [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf); Wilkes noted the priority doc update on [WuRDhbI8YzA](https://groups.google.com/g/googleclusterdata-discuss/c/WuRDhbI8YzA)
- `scheduling_class` runs from 0 to 3 (MOST_INSENSITIVE "best effort", INSENSITIVE "batch", SENSITIVE, MOST_SENSITIVE). It "is not a priority… the priority determines whether a thing is scheduled on a machine, while the scheduling class affects the machine-local policy." `scheduler`: 0 = default, 1 = batch. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view); [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- Names: user and collection names are keyed-hash base64 strings "that can be tested for equality." `collection_logical_name` is "a hash of the parts of the collection name that reflect its purpose, and excluding things like sequence numbers or UIDs". With it, "different executions of the same program will usually have the same logical name." "Production jobs run by the same username are likely to be part of the same external or internal service." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Within a job, "All the tasks… usually execute the same binary with the same options and resource request." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Collections running entirely on dedicated machines are omitted. Partly-dedicated ones use machine_id −1. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)

### Inferences
- Workload key for weekly replay: `(cell, user, collection_logical_name)` groups recurring runs across different `collection_id`s. Use `collection_id` for a single long-running service. Hashes are keyed consistently, but whether they are consistent *across cells* is not stated, so do not join across cells on them.
- Drop or flag rows with `missing_type ∈ {3}` when deriving requests, since their requests or metadata may be missing.

### Gaps
- No maintainer clarification on whether the hashes of `user` and `collection_logical_name` are comparable across the eight cells.
- No group thread was found on how reliable the logical-name heuristic is (false merges or splits).

## Machine attributes and cell differences relevant to CPU

### Takeaway
Machine `capacity.cpus` is in NCUs, normalized by the single largest GCU capacity across all traces, so capacities are comparable across cells. `platform_id` is an opaque microarchitecture-plus-chipset hash and does not determine clock or core count. The eight cells differ in time zone and size.

### Cited Findings
- MachineEvents: ADD=1, REMOVE=2, UPDATE=3. Capacity is what the machine "supplies to programs that run on it; typically smaller than the physical machine's raw capacity." "Each dimension (CPU cores, RAM size) is normalized independently," and the Borglet reserves part of it. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view); [proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)
- platform_id: "Two machines with the same platform ID may have substantially different clock rates, memory speeds, core counts, etc." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Machine attributes are hashed names. Values are either hashed strings or ordered integers, with the sorted observed values mapped to 1, 2, …. — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- "Workloads not managed by the scheduler… the task usage and machine capacity measurements do not account for these workloads." — [v3doc](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view)
- Per-cell compressed JSON sizes (gsutil, bytes) range from about 0.82 TB (e) to about 1.08 TB (c). — [Nan Deng, 2020-08-29](https://groups.google.com/g/googleclusterdata-discuss/c/gEpxlK__80g)
- BorgNG reports "considerable variation across the 2019 cells for both memory and CPU at all utilization levels (e.g., almost 30% utilization at the median)." — [BorgNG](https://www.cs.cmu.edu/~harchol/Papers/EuroSys20.pdf)

### Inferences
- Because GCU normalization already accounts for machine type, per-workload CPU recommendations need no platform_id correction. platform_id matters only for CPI-based performance analysis.

### Gaps
- I found no maintainer posts specifically about machine attributes or platform IDs for the 2019 trace. The 2011-era thread on CPU normalization ([GcILsbP7BLQ](https://groups.google.com/g/googleclusterdata-discuss/c/GcILsbP7BLQ)) is out of scope and was not used.
- Overall gap: the googleclusterdata-discuss archive did not surface threads in which John Wilkes or other Googlers answer detailed 2019 field-semantics questions (cpu_usage_distribution, vertical_scaling, UPDATE_RUNNING, time zones). Maintainers routinely point people to the v3doc instead. Group search through web search is weak, and the fetched threads were truncated, so such threads may exist without having been found.
