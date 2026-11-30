# Memory extension of the weekly report protocol

**Status.** Pre-freeze change proposed on 2026-11-30, after the maintainer decided that the paper targets memory as well as CPU. The code changes below are implemented and pass offline fixture tests. No memory usage has been downloaded and no memory outcome has been computed. Every choice marked **Approve** needs the maintainer's sign-off before the pilot. Once approved, append the change entry in §7 to the [paper algorithm plan](paper-algorithm-plan.md).

## 1. What stays the same

The method is resource-agnostic, so memory reuses it unchanged:

- the F0 calendar-kernel forecaster and its recent-level shift;
- closed-report scoring of R, f, V and changes, with cost = R/s + γ × changes;
- selector E (n₀ = 2), the pooled policy P and the Q tracker;
- the pooled-refresh and matched-unrelated freshness controls;
- the cohort rules (alloc exclusion, left-censoring), the clock and cell split, the bootstrap, and the audit and freeze machinery.

The CPU protocol is untouched. Every CPU constant is bit-identical, and the existing CPU suite still passes.

## 2. Data

ClusterData2019 v3 `instance_usage` holds these memory fields. They were confirmed on 2026-11-30 from the schema of `clusterdata_2019_a/instance_usage-000000000000` and a 200,000-row sample.

| Field | Kept as | Notes |
|---|---|---|
| `maximum_usage.memory` | `max_mem` | Peak memory in the window. **The replayed observation.** Non-null in 99.8% of sampled rows. |
| `average_usage.memory` | `avg_mem` | Mean memory, used for population integrals and descriptive use. |
| `assigned_memory` | `assigned_memory` | Memory the instance was assigned. Peak exceeded it in 34% of sampled rows, so it is not a hard cap. Kept for the OOM-proxy analysis. |
| `page_cache_memory` | `page_cache_memory` | Kept for a sensitivity check that excludes page cache. |
| `random_sample_usage.memory` | dropped | Null in every sampled row. |

The memory request is `resource_request.memory`, which `fetch.sh` already keeps as `request_memory` in `instance_events`, including the recovered events.

Memory needs a new download, because cell a's existing 12,085 usage shards (25 GB) are CPU-only:

- `usage_provenance.py` now projects CPU and memory columns, and records mean and peak memory integrals in `usage_population/`.
- The incremental `--old-candidates` mode is withdrawn and refuses to run.
- Each cell is fetched fresh after its old `instance_usage/` directory is moved aside.

Time: the source is 340–446 GB per cell at about 5.6 MB/s, so about 20 hours per cell.

Disk: the projected copy grows by roughly a third over CPU-only, so expect about 30–35 GB for cell a. Eight cells will not fit in the 86 GB that is free.

**Approve the cell-by-cell plan:**
1. Download a cell.
2. Extract and audit it.
3. Delete that cell's processed usage, keeping the extraction.
4. Move on to the next cell.

Also approve deleting cell a's CPU-only shards once its new download passes audit.

## 3. Why memory needs different settings

Running short on CPU throttles a task. Running short on memory risks an OOM kill or eviction, which is a failure rather than a slowdown.

Lowering a running container's memory is also harder. Kubernetes in-place resize may need a restart for memory, so frequent memory changes are costly.

What the trace can and cannot show:

- **Visible:** peak memory per 5-minute window against the request.
- **Not visible:** an OOM caused by a lower request that was never issued.
- **Hence:** like CPU, the replay measures shortfall exposure, not failures. A terminal FAIL or KILL soon after high peak usage gives a descriptive OOM proxy only.

## 4. Memory policy grid and scoring

| Setting | CPU (registered) | Memory (proposed) |
|---|---|---|
| Observation per instance-hour | max of 5-minute mean CPU | max of 5-minute **peak** memory |
| Risk levels τ | 0.80, 0.90, 0.95, 0.99 | **0.95, 0.99, 0.995, 1.0** |
| Second axis | K ∈ {1, 2, 4} blocks per day | **headroom h ∈ {1.0, 1.1, 1.2}**, one block per week |
| Schedules | 12 | 12 |
| Shortfall target ε | 5% of instance-hours | **1%** |
| Change penalty γ | 0.005 | 0.005 (at most one change per week) |
| Q tracker range | [0.80, 0.99] | [0.95, 1.0] |
| Tie order | higher τ, then smaller K | higher τ, then smaller h |

The weekly block keeps every memory policy to at most one change per week, at issue. The headroom multiplies the unrounded block maximum before rounding up to 0.0001.

The production references are labelled adaptations, computed from window peaks:

- **Autopilot-style:** the largest lookback peak × 1.15.
- **VPA-style:** the decayed 90th percentile of 24-hour peaks × 1.15, with a 24-hour half-life.
- **Same-hour-last-week:** kept as a descriptive hourly reference. It is the one schedule that changes within the week.

**Approve** the τ grid, the headroom set, ε = 1%, and the weekly block.

## 5. Success criteria and order of tests

Memory has its own gates, computed exactly like CPU's:

- capacity reduction of at least 5%, with an interval that excludes zero;
- extra shortfall frequency of at most **0.2 percentage points**, against CPU's 1;
- V_E ≤ 1.10 V_P;
- at most 1 extra change per collection-week.

The proposed order of tests leaves the CPU claim's error rate unchanged:

1. CPU, E vs P: unchanged.
2. Memory, E vs P: tested only if step 1 passes.
3. Personalization, E vs pooled-refresh then E vs matched-other, for each resource that passed. CPU is tested before memory, and testing stops at the first failure.

**Approve** this order, or the alternative: CPU and memory as co-primary claims at 97.5% each. The alternative changes the registered CPU intervals.

**Combined cost (descriptive).** Total cost = CPU capacity + ρ × memory capacity, where ρ is the price of one normalized memory unit-hour relative to one normalized CPU unit-hour. Borg units are normalized to the largest machine, so ρ cannot be read off a price list. Report ρ ∈ {0.25, 0.5, 1, 2}, with 0.5 as the headline (VERIFY against a public cloud price ratio and the trace's machine shapes). The combined figure is never a gate. **Approve** the ρ set and the headline value.

## 6. Implementation and tests (done, 2026-11-30)

- `experiments/one-report-google2019/resources.py` defines a CPU and a memory profile: columns, grid, ε, γ and gates. `ONE_REPORT_RESOURCE=memory` selects memory for one process, and the default is CPU.
- `policies.py` takes its grid, ε, γ, tracker range and block rule from the profile, and adds `memory_targets` for the two references.
- `stats.py` takes the gates and report text from the profile, and every summary records the resource.
- `sql/duckdb/extract.py` projects the profile's request and usage columns into the shared `request_cpus`/`cpu` columns. `snapshot.json` records the resource, and the extraction hash includes `resources.py`.
- `run.py` refuses an extraction made for another resource. The protocol's extraction hash includes `resources.py`, and the freeze already hashes every experiment script.
- `data/google-clusterdata-2019/v3/usage_provenance.py` and its README project memory and drop the incremental mode.
- **Tests:** `test_memory.py` (7 tests) and updated `test_usage_download.py` and `test_protocol.py`. The full suite passes: 72 tests.

**Still to do before the pilot:**
1. Run `protocol.py` audit, pilot and freeze once per resource, and bind both resources' pilots into one freeze record.
2. Add memory columns to the funnel diagnostics, such as memory exposure and eligible counts.
3. Add the OOM-proxy and page-cache sensitivity analyses.
4. Report the combined ρ cost.
5. Map memory to the Kubernetes replay, using its resize policy and OOM counting.

## 7. Change entry for the plan (append when approved)

> Pre-freeze change, 2026-11-30: memory becomes a confirmatory resource beside CPU. The CPU protocol is unchanged. Memory replays peak memory against `resource_request.memory` with τ ∈ {0.95, 0.99, 0.995, 1.0}, headroom h ∈ {1.0, 1.1, 1.2}, a single block per week, ε = 1%, and harm limits of 0.2 points, 1.10 V and 1 change. Memory is tested after the CPU primary in the fixed sequence of §8. The details are in [memory-extension.md](memory-extension.md).

The title must then name both resources. Options:
- *History-Aware CPU and Memory Cost Optimization for Cloud Workloads*
- *History-Aware Resource Cost Optimization for Cloud Workloads*
