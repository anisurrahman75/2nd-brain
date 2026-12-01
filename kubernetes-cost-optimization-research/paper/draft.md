# History-Aware CPU and Memory Cost Optimization for Cloud Workloads

## Abstract

At weekly review, an operator has one completed report showing how alternative CPU and memory requests would have performed. We ask whether the workload's own report helps the operator reserve fewer normalized resource-unit-hours next week than a fixed fleet rule, within limits on shortfall and request changes. Two controls use equally recent peer reports to test whether the identity of the workload matters. We evaluate CPU and memory separately in five held-out Borg cells. The replay measures reserved capacity and exposure to shortfalls. Realized billing and service failures require separate measurements. [Experimental protocol](../research/design/paper-algorithm-plan.md)

## Method

Each resource starts with its own pooled policy (P). A calendar-weighted forecaster uses seven days of instance-hours and adjusts for the most recent day's change in level. For CPU, each instance-hour contributes its largest five-minute mean. Four quantiles (0.80, 0.90, 0.95, 0.99) crossed with one, two or four blocks per day yield twelve candidate schedules. For memory, each instance-hour contributes its largest five-minute peak (`maximum_usage.memory`), and the recorded request comes from `resource_request.memory`. Cross four quantiles (0.95, 0.99, 0.995, 1.0) with headroom multipliers (1.0, 1.1, 1.2). Multiply the maximum hourly forecast over one 168-hour block by headroom before rounding upward to 0.0001 normalized units. Memory can change once, at issue. [Memory protocol, §8](../research/design/memory-extension.md)

Each report archives the twelve schedules for its resource before issue. At close, score each on observed instance-time. Cost is reserved unit-hours divided by the workload's weekly scale (lookback p95 times observed instance-time), plus 0.005 per change. The selector (E) combines two parts fleet evidence with one part own evidence after one report. It chooses the lowest estimated cost within the shortfall-frequency target (5% CPU, 1% memory), reverting to P if none qualify. Autopilot also scores alternative limits from observed usage. Our question concerns the incremental value of one workload's feedback. [Autopilot](https://doi.org/10.1145/3342195.3387524)

Count each observed instance-hour once and mark it hit if any overlapping window exceeds the request then in force. For memory, charge positive peak excess for the measured duration of each constant-request piece. A straddling peak can mark both hours. The trace does not resolve when the peak occurred or how long it lasted.

## Development and freeze

Search configurations on even collection IDs in cell a. Check finalists on odd IDs in a, then use b–c to check transfer and make the final choice. Candidate designs include hourly CPU, per-instance requests, shorter memory blocks, cache-adjusted memory forecasts, priors from the same user or logical job, and joint CPU–memory selection. The staged search varies schedule grids, targets and change penalties, shrinkage and tracker settings, then forecaster settings. Keep five finalists per stage. Rank by absolute reservation among trials meeting the harm bounds against registered P and both freshness controls. Fix the evaluation weeks and P before the sweep, charge fallback weeks to P, and score cache-adjusted candidates against the registered peak outcomes. Compare joint trials on common jobs at the headline price ratio. Prefer a simpler configuration if the check gain falls below half the search gain. Report every dated trial, settings, inputs, code digests, split, exposure, fallbacks, estimates and bounds in the supplementary tuning log. Tuning log and frozen choice: **TODO (results)**. Seal d–h until the dated freeze, then run confirmation once. [Development tuning plan](../research/design/tuning-plan.md)

## Evaluation

Fit the confirmation priors using b–c reports closed on day 14. In d–h all methods start at P on day 14, update on day 21 and score days 21–28 on paired exposure using matured windows. Average the within-cell reservation ratios equally across the five cells. The six tests proceed in this order:

1. CPU E versus P.
2. Memory E versus P.
3. CPU E versus the refreshed cell pool, then CPU E versus the matched unrelated job.
4. Memory E versus the refreshed cell pool, then memory E versus the matched unrelated job.

Each primary requires at least 5% lower reservation and a positive lower endpoint of the two-sided 95% reduction interval. Each personalization contrast requires a positive lower endpoint. In every contrast the one-sided 95% upper bounds must allow at most 1 percentage point extra shortfall frequency for CPU or 0.2 points for memory, standardized excess volume at most 1.10 times the comparator's, and at most one extra change per collection-week. At the first failure or inconclusive test, mark every later test `not_reached` and report its descriptive estimates and bounds. Ordered decisions, estimates and intervals: **TODO (results)**.

On common exposure, report CPU reserved unit-hours plus ρ times memory reserved unit-hours. The relative price ρ converts a normalized memory unit-hour to CPU unit-hour cost. Show ρ ∈ {0.25, 0.5, 1, 2}, with 0.5 fixed as the headline. Borg normalization hides the machine shape. Reference shape and CPU/memory price source: **TODO-verify**. Combined costs at all four ratios: **TODO (results)**. This comparison is descriptive.

Two further descriptive analyses address memory measurement:

- For each running episode, take the first valid window with a peak and positive assignment. Compare peaks at or above assignment with peaks below it. Count a proxy event if the first terminal transition is FAIL or KILL within five minutes after window end, inclusive. Competing terminations close follow-up. Exclude ambiguous or incomplete follow-up. Report eligible, excluded and event counts by group, event fractions and their difference: **TODO (results)**. These events have multiple causes and describe association under the recorded assignment.
- On identical valid same-window peak/cache pairs, replay both the peak and max(0, peak − page cache). Recompute coverage for both and report missing or invalid windows, measured duration, unmatched jobs and paired effects: **TODO (results)**. The cache measurement may occur at a different instant from the peak.

The eligibility audit will report jobs, families, exposure and donor support by resource. Prior executions of the same logical job and a small pool of matched peers provide additional comparisons where identity metadata permit them. Historical Borg limits can hide unmet demand. A separate matched Kubernetes CPU replay will measure latency, throttling and resize outcomes under identical offered arrivals. Audit counts and service measurements: **TODO (results)**. [Prior-work review](../research/literature/one-report-personalization-prior-work/review.md)
