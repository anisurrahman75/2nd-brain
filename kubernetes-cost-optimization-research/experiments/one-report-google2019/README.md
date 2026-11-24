# One closed report on Google 2019

After one week, does a workload benefit more from its own forecast errors than from the errors of equally recent, similar workloads? The [plan](../../research/design/paper-algorithm-plan.md) separates fewer reserved CPU units from a material increase in shortfalls. All outputs here use normalized CPU. Only the trial with generated data has run.

## Quick start

From the project root, run the tests and regenerate the [illustrative report](results/synthetic/report.md). Python 3.9+ and an IANA timezone database are required.

```bash
make test-one-report
make one-report-synthetic
```

From the experiment directory, ./synthetic.py writes the input fixture as NDJSON. For an actual cell-a export, use the command below. Each line must be an unpacked row, and the cohort must fit in memory. The ledger records each issue. The summary includes the input hash, source hashes, seed and interval estimates. Feed fixture data via --synthetic to retain its label.

```bash
./run.py --phase pilot --input /path/to/cell-a.ndjson --out ../../.state/one-report/pilot
```

## Before BigQuery

- [ ] Read the [schema](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto). Confirm cell and region. Time zero is an initial state. Start time 600,000,000 microseconds belongs to day zero.
- [ ] Render the query locally. The next command, for an operator authorized to check it in BigQuery, estimates bytes without requesting rows. Repeat for each query. Only one cell is referenced. Projecting the CPU leaf avoids selecting the large histogram arrays. Inspect the actual partitions and clustering. A timestamp filter or join need not reduce the scan. Compare the collection-only baseline with the 3-table plans. Use an explicit maximum_bytes_billed against a reviewed estimate before anyone launches a data job.
- [ ] Confirm the event-only estimates use the paper’s denominator. Take duration from each first event to its final event, capped at the trace end for active jobs. The query uses first non-null scaling fields. Match 48 whole-trace jobs, 85.3% at ≤1000s, and 0.0/6.8/66.6/26.6% for unknown/off/user-constrained/fully automated. Record the scope of any mismatch. [Tables 3 and 4 and §4.2](https://arxiv.org/abs/2205.11582)
- [ ] Export complete data as NEWLINE_DELIMITED_JSON, keeping 64-bit keys and the count from the source query. Validate a rescheduled instance, exposure, and missingness in the cell-a export. The reports are illustrative until that audit finishes.

```bash
./render_sql.py eligibility_funnel a > /tmp/eligibility.sql
bq query --use_legacy_sql=false --dry_run < /tmp/eligibility.sql
```

| Input to render_sql.py | Output from one cell |
|---|---|
| [reproduce_van_loo](sql/reproduce_van_loo.sql) | cell, dimension, category, jobs, share. Uses jobs from the whole trace. |
| [eligibility_funnel](sql/eligibility_funnel.sql) | cell, metric, value. Covers allocs, elapsed days, observable exposure, eligible rightsizing targets, requests, families, donors and vertical-scaling mode. |
| [extract_cohort](sql/extract_cohort.sql) | cell, kind, collection_id, payload. See records below. |

The [shared extraction](sql/cohort.inc.sql) is independent of the feature model. The usage payload keeps start_time, end_time, instance_index, machine_id, sample_rate and cpu (the average_usage.cpus leaf). An instance event keeps time, type, missing_type, instance_index, machine_id and request_cpu. Collection rows include time, user, collection_logical_name, parent_collection_id, alloc_collection_id and vertical_scaling. Keep exact timing for duplicate checks. Forecasts and observations at close can only use measurements ending on or before their cutoff. A partly present frame receives weight equal to the fraction observed.

## Methods

Reports use day-14 and day-21 snapshots. No observation taken after the freeze can alter a recommendation. The first elapsed report and the next decision have the same nominal timestamp.

| History available at issue | Label(s) | Window or decision rule | Plan |
|---|---|---|---|
| Development | P | Choose cheapest feasible fixed value of (q, K) from development. All 12 values use the same forecasts. | §§2, 4, 6 |
| This collection | E, E-fixedK | Two pseudo-weeks of prior; set K free or held to P. | §6 |
| This collection | last-winner | Zero prior weight for the last closed report. | §6 |
| Same cell | refresh | Shrink the mean of their policy scores over all eligible reports, each with one vote. We estimate cost and shortfall separately. | §6 |
| Other families | matched, peer3 | Select one eligible outsider, or a maximum of three from different families. Same-cell completion by cutoff. | §6 |
| An earlier run of the job | related | A different ID with matching user and logical name. Its close is recent by construction. | §§6–7 |
| Last own score | Q-grid, Q-cont | Continuous update from prior issued shortfall; grid version uses rounding when issuing. | §6 |
| Last 168 hours | p95, p99, last-hour | Per-week hour-max percentile, or last week's same-hour median. Carry the previous request when this value is absent. | §§4, 6 |
| Last 168 hours | Autopilot-style | 12h decay, load-weighted serving p95, 15% margin. Use the highest result at the twelve five-minute cutoffs in the final hour. | §6 |
| Last 168 hours | VPA-style | 24h decay, time-weighted p90 and 15% margin. | §6 |
| Only after the last workload report closes | O | Select the best feasible fixed schedule rule over both outcomes, following its own start in each. | §§6–8 |

The two histogram baselines use normalized units and observed exposure. One instance contributes one vote per complete five-minute sample to VPA, and its CPU-weighted contribution to Autopilot.

For both, the final covered week produces a flat request rounded up to .0001. Five-minute means limit what can be done with bursty targets. We use one bin per observed value. The VPA input has one normalized observation per instance; we omit pod and container floors in millicores. Trace data has no conversion to a physical capacity.

The source choices are the conservative serving branch, the paper's one-hour hold, and its upper margin for small limits. For VPA, pinned sources use an upper bucket boundary in real cores.

[Autopilot §3.2.1](https://www.john.e-wilkes.com/papers/2020-EuroSys-Autopilot.pdf) · [VPA 1.4.0 target](https://github.com/kubernetes/autoscaler/blob/d0b0456/vertical-pod-autoscaler/pkg/recommender/logic/recommender.go) · [VPA interval decay](https://github.com/kubernetes/autoscaler/blob/d0b0456/vertical-pod-autoscaler/pkg/recommender/model/aggregations_config.go).
