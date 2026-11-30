# History-Aware CPU and Memory Cost Optimization for Cloud Workloads

## In one sentence

The paper asks when a cloud workload's own short history should override what the rest of the fleet suggests in choosing its CPU reservation. It answers with a shrinkage-based recommender and a pre-registered, controlled evaluation on Google's production Borg trace.

## The problem

Cloud tenants pay for the CPU they reserve, not the CPU they use, and production services routinely reserve far more than they need. A weekly rightsizing report lets an operator cut that cost by revising next week's requests. The hard part is deciding which evidence to trust. After one week, a workload's own history is specific but extremely thin. Fleet-wide evidence is abundant, but it may describe somebody else's workload. Existing recommenders, from Kubernetes VPA to Google Autopilot, settle this tension implicitly. This paper makes it the explicit object of study.

## Algorithms

**1. Calendar-aware weekly forecaster (F0).** From the previous 168 hours, F0 builds an hour-of-day, weekday/weekend kernel-weighted quantile of each instance-hour's peak five-minute CPU. It then adds a recent-level correction: the median residual of the last 24 hours against the preceding six days. The result is a forecast for every hour of the coming week.

**2. Candidate schedule grid.** F0's forecast becomes twelve concrete request schedules. Four risk levels (τ ∈ {0.80, 0.90, 0.95, 0.99}) are crossed with three granularities: one, two or four request blocks per day. Each block takes the maximum forecast inside it, rounded up. All twelve schedules are archived before the week begins, so scoring can never peek at the future.

**3. Closed-report scoring.** When the week closes, every schedule is scored on what actually happened. The scores are reserved CPU-hours, shortfall frequency (the share of instance-hours where usage exceeded the request), integrated shortfall volume and the number of request changes. Cost is normalized reservation plus a per-change penalty.

**4. Empirical-Bayes selector (E).** E adapts Gupta and Kallus's Shrunken-SAA to a constrained, discrete policy set. For each candidate policy it blends the fleet's pooled cost and shortfall estimates with the workload's own closed-report scores. The weights are n₀ pseudo-weeks of fleet evidence against k weeks of own evidence. E then picks the cheapest schedule whose estimated shortfall stays within a 5% target. At cold start (k = 0), E provably reduces to the pooled fleet policy. As own evidence accumulates, the workload gradually earns the right to deviate.

**5. Online quantile tracker (Q).** A feedback-control alternative nudges the risk level up or down by last week's realized shortfall error. It separates "learn which policy fits" from "correct last week's miss".

## What makes the evaluation different

- **Personalization versus freshness.** Most adaptive recommenders that beat a static baseline could simply be using newer data. Two controls give the fleet policy exactly the same freshness. One is a refreshed pooled policy. The other is a matched-donor policy that feeds E an equally recent score vector from a similar but unrelated workload. A gain counts as personal only if E beats both.
- **Pre-registered confirmation.** Thresholds, cohort rules, extraction code and analysis scripts are hashed and frozen after a pilot cell. Only then are five held-out Borg cells unsealed. The success criteria are joint: at least a 5% capacity reduction, with upper bounds on extra shortfall frequency, shortfall volume and request churn.
- **A production comparator inside the data.** Borg records whether each job's requests were set by a human or by Autopilot. The comparison is stratified by vertical-scaling mode. Human-set requests serve as the operator baseline, and Autopilot-managed jobs show what Google's production ML autoscaler already achieves.
- **Measurement rigour on a notoriously subtle trace.** Requests are reconstructed with an as-of join over submit and update events, and nested alloc usage is never double counted. Each cell's own time zone sets the calendar, and interval conservation and coverage are checked before any result is read.
- **From reservations to running systems.** A matched Kubernetes replay enacts the chosen schedules under identical load. It measures throttling, tail latency and resize behaviour, so a saving on paper is checked against service impact.

## Why it matters

The paper reframes rightsizing from "which forecaster is most accurate" to a decision question operators actually face: how much should one week of a workload's own behaviour be allowed to change its bill? The shrinkage view gives a principled answer, with a built-in cold-start guarantee. The freshness controls make the claim falsifiable, and the public trace plus a released artifact make it reproducible.

## From paper to production

The method is deliberately lightweight: deterministic statistics with no model training, GPU or LLM calls. One workload's weekly recommendation costs milliseconds of CPU. That makes it practical to run inside any Kubernetes cluster:

- **Weekly Kubernetes Job.** A CronJob reads the last seven days of CPU usage from Prometheus, runs the selector, and publishes a report for each workload. The report gives the recommended request for each time block, the reserved CPU-hours saved, the shortfall risk and the change count. Operators review and apply it, with read-only cluster access.
- **Operator with a `RightsizingPolicy` CRD.** A controller applies each block's request through in-place pod resize. The spec exposes the knobs: the target workload, a mode (recommend, dry-run or apply), the shortfall target, the quantile grid and blocks per day, the change penalty, the strength of the fleet prior, CPU bounds, change caps, and rollback when shortfalls rise. The status reports the chosen policy, the weekly schedule and last week's savings.

## Data and artifact

Google ClusterData2019 (Borg, eight cells, May 2019, CC-BY 4.0). The artifact includes the extraction SQL, eligibility funnel, protocol freeze records, seeds, hashes and the scripts that reproduce every table.
