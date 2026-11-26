# Accepted decisions
- Keep each executable beside its own implementation. The root Makefile exposes the supported commands.
- Compare observation windows against the same future demand and retain missing measurements as unknown.
- Report released capacity, modeled costs and observed billing outcomes separately. Local zones and application bytes provide a routing calibration.
- Keep citation keys shared between paper/references.bib and research/literature/. Store dataset release metadata in Git and large payloads on persistent storage.

## Paper scope

The research contribution is a workload-level predictor using pod traffic, CPU and memory history. The intervention is parallel weekly and calendar-month operator-reviewed schedules of CPU and memory requests. Operators can enable either cadence or both with the same collector. Choose the 7-, 10- or 30-day lookback independently. Freeze each report at its cutoff, evaluate both on overlapping workload-hours, and track realized cost once for the actions actually taken. Treat replica scaling as context or a related baseline, node placement as downstream cost analysis, and VM evaluation as an extension. The [manuscript](../paper/draft.md) owns the evaluation design.

## Single paper (2026-11-24)

Publish one paper. The method, data splits, metrics and decision thresholds are fixed in the [paper algorithm plan](../research/design/paper-algorithm-plan.md). The plan was converged over several review rounds.

**Question.** For a CPU request schedule issued weekly, can a workload-specific update after one closed report beat a pooled request policy? "Beat" means fewer reserved CPU-unit-hours within predeclared non-inferiority margins for shortfall frequency, shortfall volume and changes.

**Main method.** E is a shrinkage selector over a 12-policy (τ, K) grid. It is compared with the pooled policy P, a direct quantile tracker Q, E with fixed K, an Autopilot-style recommender, Hedge, a hindsight-fixed reference and external baselines.

**Data.** Google ClusterData2019, with one pilot, two development and five confirmatory cells. Confirmatory results are at k = 0 and 1. The project's own collector supplies monthly cadence, larger k and the traffic test.

**Ruled out as claims.** Accuracy-vs-cost feedback, because it is equivalent to pinball loss. A regret bound. CPU-per-request drift, because Humas is prior art.

**Out of scope.** Joint request planning, routing measurement, the LLM-agent benchmark, the dataset and a survey. Evidence: [novelty report](../research/reports/Kubernetes%20rightsizing%20paper%20novelty.md), [planner design](../research/reports/Publishable%20joint%20request%20planner%20design.md), [alternative angles](../research/reports/Alternative%20publishable%20paper%20angles.md).

## Weekly outcome accounting (2026-11-26)

Use matured outcomes for the primary replay. A valid 300-second measurement crossing a weekly cutoff contributes its duration on each side to that week's issued schedule. Report close-time-only scores and the excluded duration alongside the primary. All decision inputs and feedback remain frozen at cutoff. See [closed-report scoring](../research/design/paper-algorithm-plan.md#5-closed-report-scoring).
