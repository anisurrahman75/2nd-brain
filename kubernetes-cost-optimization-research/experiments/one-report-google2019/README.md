# One closed report on Google 2019

After one week, does a workload benefit more from its own forecast errors than from the errors of equally recent, similar workloads? The [plan](../../research/design/paper-algorithm-plan.md) separates fewer reserved CPU units from a material increase in shortfalls. The replay selects normalized CPU or normalized memory per process. Policy comparisons have run only on generated data.

## Quick start

From the project root, run the tests and regenerate the [illustrative report](results/synthetic/report.md). Python 3.9+ and an IANA timezone database are required.

```bash
make test-one-report
make one-report-synthetic
```

From the experiment directory, `./synthetic.py` writes generated NDJSON. Use `run.py --fixture-input SHARD... --out DIR` to replay generated shards with synthetic labels.

## Full-cell audit, pilot and freeze

Run each command from this directory. The full audit requires the downloader’s `done instance_usage` line for the cell, an independent source listing, matching event manifests and verified usage receipts, reconciled join cardinality and exposure, and coverage at most 100% for every instance-day.

```bash
for resource in cpu memory; do
  ONE_REPORT_RESOURCE="$resource" python3 -B protocol.py full-audit a
  ONE_REPORT_RESOURCE="$resource" python3 -B protocol.py pilot a
done
python3 -B protocol.py freeze --approved-design-sha256 "$APPROVED_MEMORY_DESIGN_SHA256"
python3 -B protocol.py confirm
```

The audit publishes `results/<resource>/extraction-audit-a/` and retains its hashed replay snapshot under `../../.state/`. `proxy-check.csv` reconciles all four weekly running-time denominators against the regenerated funnel’s `candidate-exposure.csv`. `matured-check.csv` compares the scoring reader with accepted audit pieces for each instance-week. The pilot verifies the snapshot, trains on even IDs and evaluates odd IDs in a. It writes outcomes, paired dispersion and `precision.md` under `results/<resource>/pilot-a/`. The precision command prints the table again. Counts for d–h are event-based upper bounds on paired jobs. Collection dispersion from one pilot week cannot measure week-wide shocks.

Review both pilots, the memory design and the [first-cell checklist](first-cell-checklist.md) before invoking freeze. The primary cohort uses only usage with zero alloc ID, as the plan specifies; alloc members are a separate sensitivity stratum. The dated `results/protocol-freeze.json` includes the register, cohort text, SQL, source hashes, Git HEAD and dirty flag, pilot input manifest digest, and cell assignment. Publication is exclusive. The freeze revalidates the passed audit and the pilot’s generating plan, source files, ledger, journals, summary and precision artifacts. It recomputes dispersion from the bound ledger and pins the pilot manifest rows and downloader manifest prefix. Later cells can append rows. Run `full-audit CELL` for both resources after each b–h download completes. Confirmation verifies the freeze and each cell’s audit before scoring, uses b–c for development, and publishes `results/confirmation/`. The central decisions are in `results/confirmation/decisions.json`, bound to both resource summaries. Each workflow publishes to a fresh destination.

## Confirmation inputs, diagnostics and sensitivity runs

### Durable cell bundles

From this experiment directory, after both live full audits of a cell have passed, seal it into a fresh directory on durable storage. The pilot bundle also captures the validated event-only planning funnels for a–h and the downloader manifest prefix. Only cell a's usage is needed for that bundle. Keep d–h usage sealed until the approved freeze.

```bash
cell=a
archive=/path/to/durable/bundles
python3 -B cell_bundle.py seal "$cell" "$archive/$cell"
python3 -B cell_bundle.py verify-live "$cell" "$archive/$cell"
```

Retain the printed manifest SHA-256 separately. The manifest covers both snapshots (including split pieces), both audit receipts and population tables, the independent source inventory, original usage receipts, funnel bindings and memory-window evidence. Sealing checks the copied bytes against the live audited generation. The following commands verify the seal, restore it to a fresh directory and reanalyze it with the repository code and local DuckDB.

```bash
python3 -B cell_bundle.py verify "$cell" "$archive/$cell" --sha256 "$seal"
export ONE_REPORT_BUNDLES=/path/to/restored/bundles
python3 -B cell_bundle.py restore "$cell" "$archive/$cell" --sha256 "$seal" --out "$ONE_REPORT_BUNDLES/$cell"
python3 -B cell_bundle.py sensitivities "$cell" "$ONE_REPORT_BUNDLES/$cell" --sha256 "$seal" --out ../../.state/cache-oom-a.json
for resource in cpu memory; do
  ONE_REPORT_RESOURCE=$resource python3 -B protocol.py full-audit "$cell"
  ONE_REPORT_RESOURCE=$resource python3 -B protocol.py pilot a
done
```

Use a fresh results directory for a repeated pilot. With `ONE_REPORT_BUNDLES` set, full audit verifies the sealed evidence and recomputes the matured instance-week reconciliation and weekly running exposure. Pilot, precision, freeze and confirmation use the same commands and publication gates as the live workflow. Restore b–h under the same root as they become available. Unset the variable when performing a new live extraction. Restoring a bundle recovers the audited analysis inputs. The raw projections for noncandidate jobs cannot be reconstructed from a bundle.

Sensitivity analysis on d–h requires a verified protocol freeze. The analysis reads a private staged copy verified against the retained seal. Allow temporary space for that copy.

The cache analysis fits each registered memory grid schedule on the prior week, then scores the two common-case replays on eligible job-weeks at days 14 and 21. Its JSON includes measured and running duration, invalid or missing cache counts, matched job-weeks, unmatched job counts and grid totals in each arm. The episode analysis reports eligible, excluded and FAIL/KILL counts and fractions by assignment group. A conflicting ancillary value among copies makes that measurement unknown.

Manual eviction is a separate operator decision. First verify the seal against live inputs, restore an independent copy, check the offline audit and sensitivity outputs, and satisfy the review's cell-a CPU reconciliation requirement. The following manual command, from this directory, removes only the selected cell's usage and population projections. Retain the bundle, its independent digest, and the event and downloader evidence. Run it only for a completed cell after the downloader has released it.

```bash
case "$cell" in
  [a-h]) rm -rI -- "../../data/google-clusterdata-2019/v3/processed/$cell/instance_usage" \
                  "../../data/google-clusterdata-2019/v3/processed/$cell/usage_population" ;;
esac
```

Confirmation scores the seven audited local snapshots for b–h. Run `protocol.py confirm` after freeze. For an input-only check, pass the seven snapshot directories to `run.py --phase confirm --diagnostics-only --local-extraction DIR... --out DIR`. The reader verifies the per-cell replay counts from each audit. Tagged exports support input diagnostics with `--manifest counts.json --input SHARD...`. Their count manifest records collection, instance and usage rows before deduplication for every cell b–h.

Use `--diagnostics-only` in a fresh output directory for the pre-freeze funnel. It writes `diagnostics.json` with per-job and per-cell exposure and exclusions, schedule diversity at issue, donor counts among all eligible closures, update eligibility and paired job and CPU shares. Input CPU totals integrate accepted normalized CPU over observed instance-time. Each distinct instance-hour with any observation contributes one to the frequency denominator. The pilot shares use odd-ID evaluation jobs. For audited local inputs, `paired_cpu_share` divides accepted paired CPU-hours by the raw top-level job CPU-hours on days 21–27 across candidates and noncandidates. Raw totals count source windows with their multiplicities, before replay’s overlap and episode checks. `candidate_paired_cpu_share` uses accepted candidate exposure. Daily raw totals for child, zero and unknown alloc IDs are available in `usage-population.csv`.

During replay, `issues.ndjson` records the grid, its start, method choices, schedules and starts before the evaluator reads each target's outcome. Abstentions record the retained per-method requests, with null for an unknown initial request. `closes.ndjson` records the subsequent close and separate matured-outcome and retrospective O entries keyed by cell, collection and issue timestamp. Both journals flush each entry. Reusing an output directory creates a numbered journal pair. The summary names the journals for its run. The combined `ledger.ndjson` remains the input to service replay. Use a separate output directory for each sensitivity run.

Use `--pdt` for common Pacific calendar features, `--shorter` to include valid sub-five-minute measurements with their actual duration, or `--full-hours` to restrict the shortfall frequency denominator to fully measured instance-hours. All three use the original issue and close times. A zero frequency denominator cannot contribute a score. The summary identifies the switches, per-cell score denominators, integrated volumes and share of observed exposure. Family bootstrap draws resample entire connected components within cell. The second-nearest unrelated donor supplies the alternative-neighbor comparison. Donor age is time since the donor report closed at the update.

Each capacity contrast reports the observed ratios and independent harm estimates. A zero comparator denominator makes that ratio undefined. Any undefined draw makes the capacity interval and joint gate inconclusive. The summary counts such draws by cell, retains defined harm bounds and counts jobs contributing to the equal-collection estimate. The same rules apply after excluding the largest exposure decile. Q-grid versus E uses a common P reservation denominator and direct harm bounds in both directions. Volume comparisons preserve exact decimal CPU-microseconds through the inclusive margin test. Each fixed-sequence gate reports `passed`, `point_criterion_unmet`, `excess_harm`, `inconclusive` or `not_reached`. The intervals condition on the realized fits, controls, cells and week.

The input audit assigns usage to its arrival week by end time. It counts exact duplicates before classifying unique rows by nonpositive duration, overlap, unsupported duration, invalid CPU, episode or machine mismatch, or acceptance. The arrival-week audit splits accepted duration into the portion observed in that week and late microseconds belonging to the preceding week. Rows outside the four arrival partitions are reported separately, including time before the final cutoff in rows arriving after it. Close-time forecasts and feedback use only data available then. Matured outcomes use audited dispositions, retract earlier windows invalidated by a later overlap, and include accepted late pieces in the week they cover. The next week scores the remaining piece. In the ledger, `issued_scores` uses matured exposure, `scores` contains the frozen grid feedback, and `close_time_scores` gives the issued scores available at close. Each issue reports the signed change in exposure from close to maturation in `excluded_at_close_us`. Retractions can make it negative. The summary pairs primary and close-time method scores and reports close-time comparisons and excluded duration for the primary k=1 cohort. For conditional p95 excess, each source measurement contributes once per contiguous segment with a constant request. Reservation and shortfall volume always use each piece's duration.

## Local scale run

From this experiment directory, run the mixed-lifetime fixture through ingestion, forecasting, matching, scoring, the ledger and the default 10,000 paired bootstrap draws.

```bash
make benchmark COLLECTIONS=2048
```

To inspect the raw rows independently, use `./synthetic.py --large 2048` and redirect stdout to a local NDJSON file. The generator includes short jobs, daily bursts and continuous services across four weeks. Jobs can share an owner and logical name, run inside alloc sets, change machine after eviction, or have gaps in five-minute usage. Per-instance requests differ in some jobs. Most jobs have one to three replicas and one dense job has 24. The fixture exercises the protocol and has no empirical Google size distribution.

Unordered shards are indexed on disk by cell, collection, instance and window end. Replay reads usage for one instance-week at a time, accumulates a collection-week for forecasting or scoring, and releases its samples after writing the issue ledger. The ledger includes all 12 candidates, method starts, issued schedules and scores, with a separate disposition and empty scores for issues lost to attrition. Matching retains closed score vectors even for donors that later drop out. Input hashes depend on shard and row order.

Before the independent-review fixes, on Linux x86-64 with an AMD Ryzen 5 5500U and Python 3.12.3, GNU time measured **17.85 s wall time and 63,084 KiB peak RSS (61.6 MiB)** for the command above. It generated 598,544 rows (2,048 collections, 34,210 instance events and 562,286 usage windows), closed 126 paired day-28 reports, and wrote all three outputs. This is a single end-to-end synthetic measurement. Input SHA-256 was `67fd966bed77be929792d302532d952ae8bbb6e7276f5670445010e799e49526`. Replay source SHA-256 was `b27a7d0c2941039156c81efd34d5f60cc1055c93a0e2532a871b21f12185a20e` over the concatenated bytes of run.py, trace.py, spool.py, policies.py, stats.py and synthetic.py in that order.

Size the local scratch volume for the indexed input and output together. Peak RAM still depends on the largest collection-week, its event history, and the number of scored jobs retained for inference. Matching compares each eligible target against its cell's closed reports. Measure the largest real collection and paired cohort before extrapolating the benchmark to a full cell.

### Development configuration sweeps

From this directory, run `python3 -B tuning_stages.py search --resource cpu --local-extraction CPU_A --memory-extraction MEM_A --split even --draws 10000 --out ../../.state/cpu-search` for the five serial stages. Supply the memory companion to include joint trials, or use `--resource memory --local-extraction MEM_A` for the memory and cache variants. Each stage includes the registered policy and crosses the previous five eligible leaders (or the registered starting point if none qualify) with the next family. Use `--max-configs-per-stage N` for a deterministic cap including the registered policy, or `--stages N` for a shorter search. Rerunning the command reuses completed stages with matching settings, inputs and code. Run `python3 -B tuning_stages.py check --resource cpu --local-extraction CPU_A CPU_B CPU_C --memory-extraction MEM_A MEM_B MEM_C --out ../../.state/cpu-search` to check the finalists and registered comparator on odd IDs in a and all IDs in b and c. The driver writes all trials to `tuning-log.ndjson` and the decision to `check-summary.json`. It measures percentage gain against registered P on the fixed population, weighting memory by 0.5 in mixed sweeps. If any cell retains less than half the search gain of the best eligible check configuration, it prefers a simpler eligible candidate, favoring those that retain half and then the fewest overridden knobs (joint selection counts as one). For a dry run, replace extraction arguments with `--synthetic-large 64` on both commands. Synthetic check cells repeat the fixture and cache variants require audited inputs. Set `ONE_REPORT_DUCKDB_THREADS` and `ONE_REPORT_DUCKDB_MEMORY` to fit the job allocation, for example `2` and `4GB` for an 8 GB job.

Run `python3 -B run.py --synthetic-large 2048 --configs configs.json --split even --draws 10 --out ../../.state/tuning-demo`. For example, `[{}, {"taus":[0.75,0.95,0.99],"second":[1,3,6],"eps":0.03,"gamma":0.01,"n0":0.5,"eta":0.75}]` compares the registered CPU policy with one alternative. For memory, `second` sets headroom multipliers. Each entry in `tuning.json` records the effective settings, fitted P, paired count and E-versus-P comparison, including the capacity interval and harm bounds. The file also records the input and code hashes and draw count.

Use `--local-extraction DIR...` for audited development snapshots. With cell a present, all policies fit on its even IDs in the first development week. Cell-a evaluation defaults to even IDs for search and accepts `--split odd` for the check. Cells b and c evaluate all IDs. A b/c-only invocation fits the prior on the supplied cells' development weeks. Tuning rejects d–h and confirmation mode. Configurations share ingestion, reconstructed weeks, forecasts and schedule scores. Each keeps its own prior, issued requests and feedback.

The ranking uses a single registered peak replay per resource, fitted on the development cohort before scoring variants. Its day-21 collection-weeks with known original requests form the fixed population. A mixed or joint sweep uses their intersection across resources. Each trial's `fixed` report gives absolute reserved unit-hours for E, registered P and the original event-time requests on the same matured pieces. It also gives both percentage reductions, observed microseconds, fallback weeks, trial exposure lost and harm bounds. Cache-trained schedules are scored against full peak usage. An unscorable week is charged at registered P, on both resources for a joint trial. A CPU-only trial in a mixed sweep holds memory at registered P.

`ranking` lists zero-based configuration indices in ascending `reserved_objective` order after the upper bounds for frequency, excess volume and changes pass against registered P, refresh and matched on every resource. Every evaluation cell must be represented. Mixed sweeps use CPU + 0.5 × memory reserved unit-hours throughout. Exact ties use the settings digest. The trial-specific E/P and freshness comparisons remain available. The output records the fixed population digest, reference exclusions, partition counts, reference input digests and audited source receipts. Compare ranks within the same resource set, source and split.

Each entry is a JSON object. An empty object selects the registered policy for the process resource. Use `ONE_REPORT_RESOURCE=memory` for a memory-only sweep. The seven-day lookback and the statistical gates are fixed.

| Key | Registered value | Accepted values and use |
|---|---|---|
| `taus` | CPU `[0.8,0.9,0.95,0.99]`, memory `[0.95,0.99,0.995,1]` | Strictly increasing positive quantiles through 1. |
| `second` | CPU `[1,2,4]`, memory `[1,1.1,1.2]` | CPU block counts K must divide 24. K=24 issues the forecast quantile for each hour. Memory uses positive headroom multipliers before ceiling to the request grid. CPU ties prefer the smaller K. Memory ties follow the supplied order. |
| `memory_block_hours` | 168 | 168, 84 or 24, beginning at issue. Each change incurs the usual penalty. |
| `eps`, `gamma` | CPU 0.05 or memory 0.01, and 0.005 | Maximum shortfall fraction in [0,1] and nonnegative cost per change. |
| `n0`, `eta` | 2, 1 | Nonnegative prior pseudo-report count and Q tracker step. |
| `bandwidth`, `recent_shift` | 1, 1 | Positive divisor of the calendar kernel exponent, and fraction of the recent median residual added to the forecast (0, 0.5 or 1). JSON false/true select 0/1. |
| `per_instance` | false | true fits a curve to each instance index observed on all seven lookback days. Other instances, including arrivals, use the collection forecast. |
| `prior_pool`, `min_collections` | `"cell"`, 2 | `"user"` or `"logical_name"` pools closed development vectors from that cell with a unique matching field as known at issue. Missing, ambiguous or undersized groups use the cell mean. Minimum is a positive integer. |
| `observation` (memory) | `"peak"` | `"complete_peak"` uses peak on valid paired windows. `"without_cache"` uses max(0, peak − cache) on those windows for training, feedback and scoring. Requires audited memory snapshots with episode-linked windows. |
| `joint`, `cpu`, `memory` | Single resource | `{"joint":true,"cpu":{...},"memory":{...}}` pairs resource-specific overrides in a CPU process. Each nested object defaults to its registered settings. ρ is fixed at 0.5. |

For example, the following file compares a registered CPU sweep with a paired method. Supply audited snapshots of the same development cells through `--local-extraction CPU_DIR ... --memory-extraction MEM_DIR ...`. Tagged synthetic pairs use `--fixture-input CPU_ROWS --memory-fixture MEM_ROWS`.

```json
[
  {},
  {"joint":true,
   "cpu":{"second":[1,6,24],"per_instance":true,"prior_pool":"user","min_collections":4},
   "memory":{"memory_block_hours":24,"observation":"without_cache","recent_shift":false}}
]
```

Per-instance sizing keeps the collection's eligibility, scale and vote. Sum each replica's issued request and positive excess over its measured durations. Count each observed replica-hour once, and mark a hit against that replica's schedule. Count distinct hours when any issued replica or fallback request changes, including at issue relative to that method's carried settings. This preserves collection-week change units. External references keep their registered collection schedules.

Grouped priors use week-one lookback and the next closed report from each target cell (even IDs only in a). P keeps the ordinary development fit. E and its freshness controls start at P and apply the target's prior to their respective feedback vectors. A joint fit uses jobs eligible on both resources. Its two costs are reserved unit-hours plus the configured change charge per resource. It minimizes their sum with memory weighted by 0.5. With independent grids and separate risk constraints, the cheapest feasible pair consists of the cheapest feasible choice on each resource. If an update has no feasible pair it carries the pooled policy pair. Matching uses both resources' lookback features and donors with both reports closed. The bootstrap uses the intersection of matured collection outcomes. Combined reservation excludes penalties and is descriptive. CPU and memory retain their individual gates.

Cache runs recompute coverage on the original running denominator. The adjusted run also replays complete-case peak and records matched reservations, unmatched job counts, valid duration and missing-window counts. The OOM proxy uses the original assignment and peak, the first eligible index window per episode and the registered five-minute FAIL/KILL follow-up. Its high and below-assignment fractions describe the selected development split. New memory snapshots carry cache on the original measurement before overlap and placement checks. Older snapshots use the episode-linked sidecar and raise an input error if a window accepted at close lacks audited cache linkage.

Each completed trial appends one line to `OUT/tuning-log.ndjson`. Use `--tuning-log PATH` to accumulate several sweeps. Rows carry the configuration and its effective-settings SHA-256, resource input digests, source hashes, UTC date, cells, cell-a parity, development counts, draw count, paired metrics, bootstrap bounds and fixed-sequence gate decisions. Insufficient cohorts are recorded separately. The current invocation also writes `tuning.json`. Use cell a even for search, a odd and b–c for checks.

Single-resource replay batches contain at most two configurations. A joint replay evaluates one pair at a time. Final-week records retain the four method scores used for comparison.

The scratch database stores typed instance events and usage keyed by a compact instance ID and window end. Standard five-minute windows need only their end timestamp. Exceptional starts, exact decimal usage text, arrival order, duplicate counts and matured dispositions survive replay.

Local CPU measurements used Python 3.12.3 on a Ryzen 5 5500U, with ten bootstrap draws and one run per entry. Database sizes include events and indexes. Wall times include generation, hashing, replay, diagnostics and report output. Other local tests ran concurrently.

| Synthetic collections | Usage rows | JSON spool | Typed spool | JSON wall | Typed wall |
|---:|---:|---:|---:|---:|---:|
| 512 | 271,771 | 47.34 MB | 10.38 MB | 29.23 s | 25.24 s |
| 2,048 | 562,286 | 100.20 MB | 22.23 MB | 54.42 s | 42.67 s |

Before the fixed-reference change, on the larger input, a summary-only sweep over `[{}, {"n0":0.5}, {"gamma":0.01}]` took 25.74 s with `--split odd --draws 10` and the same 22.23 MB spool. Scaling by usage rows to **743.5 million** gives **29.4 GB** of scratch and **15.7 hours** for one ordinary replay, or **9.5 hours** for this three-configuration sweep. A sizing stress test shuffled blocks of 8,192 rows (seed 7), used 12-digit collection and machine IDs, 17 fractional digits of usage and a sample rate of .03125. Its 38.22 MB spool projects to **50.5 GB**. These estimates assume the fixture's event-to-usage ratio. Source Parquet, spill and output files need additional space. Shard order, cohort size, matching, policy grids and bootstrap draws can change runtime substantially.

The paired cache regression uses shuffled fixture seed 12, two scored even-ID collections, one joint cache trial and three bootstrap draws. On a fresh Python process it used 32,832 KiB peak RSS and 286,720 allocated bytes for all files in its temporary directory, including three simultaneous 69,632-byte SQLite spools. The partition SHA-256 was `3e3efb0e4a791a351b8d8bcd235ed1bbd4ff6b8e71fc3ecf228f0da926f776d0`. The canonical sorted JSON source-digest map in `tuning.json` hashed to `a2a079d8676e4ff5bf55ab866a9865a69e610c61846e735def2474e1671381d3` (compact separators). The fixture supplies tagged rows in memory and stubs the Parquet reader and audit. A real deployment must also budget for source files, DuckDB spill and the largest collection. The single-spool extrapolations above apply only to the historical CPU runs.

The 512- and 2,048-collection input SHA-256 values were `25fc23cbb4a4d09caf2a11d2a63024a52346c0fcc2efac43be6c4ab23cb399b1` and `67fd966bed77be929792d302532d952ae8bbb6e7276f5670445010e799e49526`. The wide-input hash was `5261ce14b3b2a62d2f0f10a95613ba4b4779c5b7844a933a381464b9bb58da8b`. Timing-run source SHA-256 was `2117d5843bba6b628668387a058cb131f53c8433b575a3b4ac82d6dde10b91cf` over run.py, spool.py, trace.py, policies.py, resources.py, stats.py and synthetic.py in order.

## Offline eligibility funnel

Run `python3 experiments/one-report-google2019/sql/duckdb/run.py a` from the project root. Omit the cell letters to process a–h sequentially. The runner uses the local DuckDB v1.2.2 CLI, six threads, a 12 GB limit and scratch space under `.state/funnel-local/`. Each [cell directory](results/funnel-local/) contains a union `candidates.parquet` for downloading usage, a generation binding, and separate CPU and memory directories with membership, counts and weekly exposure. Candidates include day-14 issues in all cells and day-7 issues in pilot cell a and development cells b and c. Funnel and extraction read both base and recovered event shards after the recovery log ends in `recover exit=0` and the recovered inventory reconciles. Preserve old generations separately. Generate into a fresh cell directory and fetch usage with the new union. Before observed use, regenerate the v3 droplist and verify legacy event projections against checksum-verified source using the staged downloader after maintainer adoption. The pilot needs independent event listings for d–h to validate planning counts.

Days are right-open 24-hour blocks from 600 s (2019-05-01 07:00 UTC). Each cell records its IANA zone and local origin. Time-zero events initialize state. Collection spans use finite, positive event times. Alloc sets count separately. Exposure and active requests use retained job tasks with explicit zero alloc ID. Event-flag shares cover retained job events through day 28. Requests take effect at submit, schedule or pending/running update, reset on restart submit, and include updates exactly at issue. Zero-request tasks count separately. Flags 1, 4 and 5 and conflicting ties invalidate state, flag 3 invalidates the request, and flag 2 marks upper-bound terminal times.

A `proxy_` stage substitutes running intervals for measured usage. History requires some running time on each of seven days. A close requires positive running time during the outcome week. Measured 90% coverage, positive usage p95, CPU-hours and duration-weighted shortfall await usage. Day-21 scaling strata are 0 unknown, 1 off, 2 constrained and 3 fully automated, with changes counted separately. Priority bands follow the August 2020 revision (100–115, 116–119 and 120–359, with the outer bands separate). [Trace findings](../../research/reports/Google%20cluster%20data%20group%20findings.md) · [Local preprocessing](../../data/google-clusterdata-2019/v3/README.md)

The historical cell-a funnel, before recovery and inclusion of day-7 issuers, had 5,726 download candidates. Their 239,496,838 of 944,056,240 retained event rows (25.37%) imply **about 111 GB** of candidate usage at the listed 407.5 GiB source size. This estimate assumes usage bytes follow retained event-row share. Filtering after downloading whole shards still transfers the full shards. [Cell a counts](results/funnel-local/a/funnel.csv)

### Local extraction and input smoke test

From this directory, freeze the visible `*.parquet` usage shards for one cell. Use fresh output directories for each snapshot. Add `--completion-log ../../.state/gcd2019-usage.log` only after the downloader records completion for that cell. Earlier snapshots are partial and the replay accepts them only with `--input-smoke`.

```bash
python3 -B sql/duckdb/extract.py a --out ../../.state/cell-a-snapshot --audit results/extraction-audit-a-partial-next
python3 -B run.py --local-extraction ../../.state/cell-a-snapshot --input-smoke \
  --smoke-collection 104019651467 --out ../../.state/cell-a-smoke
```

Complete extraction consumes the verified base usage inventory and rejects legacy usage supplements. The resource-specific membership filters that inventory. Its inventory retains null-end windows in the source audit and excludes them from the time-indexed replay count. Whole replay windows carry their multiplicities and matured dispositions. A tied top-level and child allocation leaves issue state unknown. `pieces/*.parquet` holds their effective requests and microsecond weights split at event and day boundaries. Null requests preserve unknown exposure and zero requests form a separate stratum. Canonical instance transitions supply the same as-of state at issue. Collection metadata includes noncandidate relatives for family linking. DuckDB uses six threads, a 12 GB memory limit and scratch under `.state/`. The smoke command loads the three record kinds through the replay spool and reconstructs four weeks. [Partial cell-a audit](results/extraction-audit-a-partial/README.md)

## Before BigQuery

- [ ] Read the [schema](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto). Confirm cell and region. Time zero is an initial state. Start time 600,000,000 microseconds belongs to day zero.
- [ ] Render the query locally. The next command, for an operator authorized to check it in BigQuery, estimates bytes without requesting rows. Repeat for each query. Only one cell is referenced. Projecting the CPU leaf avoids selecting the large histogram arrays. Inspect the actual partitions and clustering. A timestamp filter or join need not reduce the scan. Compare the collection-only baseline with the 3-table plans. Use an explicit maximum_bytes_billed against a reviewed estimate before anyone launches a data job.
- [ ] Confirm the event-only estimates use the paper’s denominator. Cell a is pinned for comparison. Count observed duration from the first event, clipped to trace start, through the final terminal event or the observation endpoint. Report the same bins using the maximum in-window job event as the alternative endpoint. The query uses first non-null scaling fields. Match 48 whole-trace jobs, 85.3% at ≤1000s, and 0.0/6.8/66.6/26.6% for unknown/off/user-constrained/fully automated. Record the scope of any mismatch. [Tables 3 and 4 and §4.2](https://arxiv.org/abs/2205.11582)
- [ ] Export complete data as NEWLINE_DELIMITED_JSON, keeping 64-bit keys and the count from the source query. Validate a rescheduled instance, exposure, and missingness in the cell-a export. The reports are illustrative until that audit finishes.

Follow the [first-cell validation checklist](first-cell-checklist.md) before scoring. Operators with BigQuery authorization can use the wrapper below from this directory. The first command renders and dry-runs the named query. The second repeats the estimate and submits the same SQL only if it fits the operator's positive integer cap in bytes.

```bash
./cost-guard.sh reproduce_van_loo a
./cost-guard.sh reproduce_van_loo a --maximum_bytes_billed "$REVIEWED_BYTE_CAP" --yes
```

The wrapper uses the operator's configured billing project and location. Check both first. Its gross on-demand analysis estimate uses USD 6.25 per 2⁴⁰ bytes by default. Set USD_PER_TIB to the applicable regional rate. Free allowances, billing minima, storage and transfers can change the bill. An unreadable estimate or over-cap scan stops execution. The normal bq query output is a preview. Use a separately reviewed complete export for the harness and reconcile its row count. [Google Cloud pricing](https://cloud.google.com/bigquery/pricing) · [Dry-run example](https://docs.cloud.google.com/bigquery/docs/running-queries)

| Input to render_sql.py | Output from one cell |
|---|---|
| [reproduce_van_loo](sql/reproduce_van_loo.sql) | Cell a only. Each dimension and category reports the documented-end count and share, the max-event count and their signed count difference (documented minus max-event). |
| [eligibility_funnel](sql/eligibility_funnel.sql) | cell, metric, value. Covers allocs, elapsed days, observable exposure, eligible rightsizing targets, requests, families, donors and vertical-scaling mode. |
| [extract_cohort](sql/extract_cohort.sql) | cell, kind, collection_id, payload. See records below. |

The export includes five minutes of usage and instance-event context after day 28 to validate final straddlers. The tagged export supports input diagnostics. Confirmation uses the audited local snapshots. The [export](sql/extract_cohort.sql) projects job records directly from the three single-cell sources, preserving duplicates and jobs that later abstain. The [funnel](sql/cohort.inc.sql) reconstructs coverage separately. Its component computation propagates improved minimum labels over distinct edges. A script dry run does not establish the bytes used by its iterative temporary-table operations. The live scan estimate and pruning check remain operator work. The usage payload keeps start_time, end_time, instance_index, machine_id, sample_rate and cpu (the average_usage.cpus leaf). An instance event keeps time, type, missing_type, instance_index, machine_id and request_cpu. Collection rows include time, user, collection_logical_name, parent_collection_id, alloc_collection_id and vertical_scaling. Keep exact timing for duplicate checks. Forecasts and observations at close can only use measurements ending on or before their cutoff. A partly present frame receives weight equal to the fraction observed.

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
