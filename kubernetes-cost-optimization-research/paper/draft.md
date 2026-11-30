# History-Aware CPU and Memory Cost Optimization for Cloud Workloads

**Working manuscript.** We measure whether one week of a workload's own history improves its next CPU request schedule beyond what equally recent data from similar workloads provides. [Experimental protocol](../research/design/paper-algorithm-plan.md) · [Candidate titles](title-recommendations.md)

## Abstract

At weekly review, the operator chooses the CPU requests to apply next week. Scheduling cost combines reserved CPU-hours in normalized trace units, scaled to the workload's p95-based weekly CPU scale, with a change cost per adjustment. The report scores twelve schedules fixed before the week began. The selector combines their scores with a fleet prior and chooses a schedule under a shortfall-frequency target. The primary comparison measures next-week reserved CPU-hours against the fixed fleet rule. A refreshed cell rule and a matched unrelated job test the value of the target's own feedback. Billing is outside scope unless replay converts reservations to billed node-hours.

## Motivation and research question

Even with one completed report, an apparent improvement may simply reflect a busy week across the entire fleet.

**After one completed weekly report, does using a workload’s own outcomes reduce its next week’s CPU reservation within the agreed risk and change limits, and does the gain persist against equally recent peer outcomes?** The fixed-pool comparison measures improvement after updating. The refreshed-pool and matched-unrelated comparisons test whether the workload’s identity matters. Prior runs of the same logical job and a small pool of matched peers provide stronger alternatives where the metadata supports them.

## Method and evidence

Each method begins with the same fleet-selected policy. For each workload we freeze four quantiles crossed with three daily block counts before observing the next week. When the report closes, the selector combines two parts fleet evidence with one part own evidence. It chooses the lowest-cost schedule meeting the estimated shortfall target and records any fallback. Autopilot already scores alternative limits from observed usage. The study tests the incremental value of own history for this decision. [Autopilot](https://doi.org/10.1145/3342195.3387524) · [Prior-work review](../research/literature/one-report-personalization-prior-work/review.md)

The first gate counts eligible jobs, families, exposure and donors. The confirmatory comparison is conditional on five cells and one post-update week. Borg limits can hide unmet demand, especially when estimating the effect of raising a request. A matched Kubernetes replay will measure latency, throttling and resize outcomes.
