# Research index

Start with the [paper algorithm plan](design/paper-algorithm-plan.md) (the agreed method), the [paper objective](../paper/draft.md), the [forecaster and data alignment](design/weekly-prediction-algorithm.md), and the [next executable task](../memory/status.md). The [roadmap](roadmap.md) puts that task in context.

The [publication plan](publication-plan.md) lists target venues, deadlines and the recommended submission path.

The [cluster deployment plan](design/cluster-deployment-plan.md) records how the recommender should later run in Kubernetes: a weekly Job first, then a CRD-based operator.

The [memory extension](design/memory-extension.md) proposes how the weekly report protocol covers memory as well as CPU: peak-memory observations, a weekly memory request with headroom, a 1% shortfall target and gates tested after the CPU primary.

The [tuning plan](design/tuning-plan.md) lists the knobs we tune on development data (cell a, b–c) before the freeze, the fixed selection objective, the overfitting check and the fallbacks if gains are small.

The [forecast design review](design/forecast-review.md) records proposed controls for the traffic and cadence comparisons.

## Publication research reports

The [single-paper decision](../memory/decisions.md#single-paper-2026-11-24) draws on three deep-research reports, each with its source notes in `research_notes/`.

- [Kubernetes rightsizing paper novelty](reports/Kubernetes%20rightsizing%20paper%20novelty.md): prior work, datasets, venues and the cross-zone alternative.
- [Publishable joint request planner design](reports/Publishable%20joint%20request%20planner%20design.md): the parked planner blueprint and its unverified derivations.
- [Alternative publishable paper angles](reports/Alternative%20publishable%20paper%20angles.md): measurement, replication, LLM-agent benchmark, dataset and survey options.
- [Google cluster data group findings](reports/Google%20cluster%20data%20group%20findings.md): ClusterData2019 access routes, errata, field semantics, pitfalls and extraction actions.

## Literature and related software

- [One-report personalization review](literature/one-report-personalization-prior-work/review.md) compares shrinkage, fleet and own-history baselines, and documents Google trace feasibility.

- [Weekly rightsizing prior work](literature/weekly-rightsizing-prior-work/review.md) covers [traffic](literature/weekly-rightsizing-prior-work/sources/traffic.md), [vertical scaling](literature/weekly-rightsizing-prior-work/sources/vertical.md), and [reservations and feedback](literature/weekly-rightsizing-prior-work/sources/schedules.md).
- [Reference papers](literature/README.md) indexes notes on individual publications.
- [CyberAgent Intelligent HPA](software/intelligent-hpa.md) documents a predictive controller and six public forecasting samples.

## Dataset surveys

Keep each survey in its own directory with its review and any source notes. Register usable releases in the [dataset catalog](../data/README.md) and record measured outcomes in [experiments](../experiments/README.md).

| Search pass | Report | Source notes |
| --- | --- | --- |
| Public datasets for Kubernetes cost | [Report](surveys/kubernetes-datasets/review.md) | [experiment design](surveys/kubernetes-datasets/sources/experiment-design.md), [production traces](surveys/kubernetes-datasets/sources/production-traces.md), [traffic data](surveys/kubernetes-datasets/sources/traffic-data.md) |
| Additional Kubernetes research datasets | [Report](surveys/additional-kubernetes-datasets/review.md) | [kubernetes](surveys/additional-kubernetes-datasets/sources/kubernetes.md), [network](surveys/additional-kubernetes-datasets/sources/network.md), [production](surveys/additional-kubernetes-datasets/sources/production.md) |
| VM and server workload datasets | [Report](surveys/vm-and-server-datasets/review.md) | [network](surveys/vm-and-server-datasets/sources/network.md), [servers](surveys/vm-and-server-datasets/sources/servers.md), [vm](surveys/vm-and-server-datasets/sources/vm.md) |
| Workload traffic and cost evidence | [Report](surveys/traffic-and-cost-evidence/review.md) | [cost](surveys/traffic-and-cost-evidence/sources/cost.md), [resources](surveys/traffic-and-cost-evidence/sources/resources.md), [traffic](surveys/traffic-and-cost-evidence/sources/traffic.md) |
| Trace-driven and synthetic workload data | [Report](surveys/trace-driven-workloads/review.md) | Sources cited in the review |

## Earlier proposals

The [historical traffic and cost review](archive/historical-traffic-cost-recommendations.md) and [replay-based cost proposal](archive/replay-validated-cost-recommendations.md) record earlier research directions.
