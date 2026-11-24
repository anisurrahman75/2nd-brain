# When Should a CPU Recommender Trust a Workload’s Own History?

**Working manuscript.** We measure whether one week of a workload's own history improves its next CPU request schedule beyond what equally recent data from similar workloads provides. [Experimental protocol](../research/design/paper-algorithm-plan.md) · [Candidate titles](title-recommendations.md)

## Abstract

A new workload has little history of its own. An operator choosing its CPU request can initially borrow experience from the fleet. Once the first weekly report closes, should the next recommendation change? We propose scoring twelve candidate request schedules on that completed week, combining their scores with a fleet prior, and choosing a schedule under a shortfall-frequency constraint and a penalty for request changes. We will compare this update with a fixed pooled policy, a refreshed fleet policy and policies informed by other workloads. The primary experiment uses Google’s 2019 Borg trace. It measures reserved CPU, shortfall frequency and volume, and the number of request changes. The eligibility audit, confirmatory comparison and service validation remain to be run.

## Motivation and research question

CPU reservations have a cost. Under request-based pricing an operator pays for requested CPU; in a node-billed cluster, smaller requests release capacity and lower the bill only if billed infrastructure changes. New and short-lived workloads rarely supply the long histories that operators would like for sizing. Even with one completed report, an apparent improvement may simply reflect a busy week across the entire fleet.

**After one completed weekly report, does using a workload’s own outcomes reduce its next week’s CPU reservation within the agreed risk and change limits, and does the gain persist against equally recent peer outcomes?** The fixed-pool comparison measures improvement after updating. The refreshed-pool and matched-unrelated comparisons test whether the workload’s identity matters. Prior runs of the same logical job and a small pool of matched peers provide stronger alternatives where the metadata supports them.

## Method and evidence

Each method begins with the same fleet-selected policy. For each workload we freeze four quantiles crossed with three daily block counts before observing the next week. When the report closes, the selector combines two parts fleet evidence with one part own evidence. It chooses the lowest-cost schedule meeting the estimated shortfall target and records any fallback. Autopilot already scores alternative limits from observed usage. The study tests the incremental value of own history for this decision. [Autopilot](https://doi.org/10.1145/3342195.3387524) · [Prior-work review](../research/literature/one-report-personalization-prior-work/review.md)

The first gate counts eligible jobs, families, exposure and donors. The confirmatory comparison is conditional on five cells and one post-update week. Borg limits can hide unmet demand, especially when estimating the effect of raising a request. A matched Kubernetes replay will measure latency, throttling and resize outcomes. The earlier collector and [worker CPU backtest](../experiments/codef-cpu/results/codef-19005332/result.md) supply preliminary infrastructure evidence. Traffic features, memory sizing and parallel calendar-month reports are extensions for longer collector histories.
