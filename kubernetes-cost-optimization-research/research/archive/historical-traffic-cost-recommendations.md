# Generating cost recommendations from historical traffic

Use the percentile and predictive-scaling mechanisms as related work. The original novelty discussion concerned placement and cost ranking. See the [current paper design](../../paper/draft.md).

<details>
<summary>Original research notes and proposals from this search</summary>

**Four mechanism families appear across the papers and products we checked: percentile rightsizing over usage windows, traffic-matrix-aware placement, forecast-driven pre-provisioning, and forecast-plus-optimizer geo-placement.** None of the systems we found generates an operator-facing cost recommendation from measured directional workload-pair bytes with zone labels and provider billing rates: the compute-focused recommenders ignore traffic, and the network-aware systems optimize placement at scheduling or deployment time rather than producing operator-reviewed recommendation reports. That is the gap the [draft's](../../paper/draft.md) evaluation plan targets. This note records each mechanism so the paper can cite precedent. [Methodology note on trace-driven evaluation](../surveys/trace-driven-workloads/review.md), [dataset surveys](../surveys/kubernetes-datasets/review.md)

## The four mechanism families

| Family | Historical input | Core algorithm | Output | Representative systems |
| --- | --- | --- | --- | --- |
| **Percentile rightsizing** | CPU and memory usage samples over a lookback window | Usage percentile × safety margin, adjusted by sample confidence | New resource requests plus a modeled savings estimate | [VPA recommender](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler), [GKE Active Assist](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/optimize-workload-resource-utilization), [Cast AI workload autoscaler](https://docs.cast.ai/docs/workload-autoscaling-configuration), [Kubecost right-sizing](https://www.ibm.com/docs/en/kubecost/self-hosted/2.x?topic=savings-container-request-right-sizing-recommendations) |
| **Traffic-aware placement** | Inter-VM or inter-service traffic matrix from counters | Graph partitioning or cost-weighted scheduling over node prices plus network cost | Scheduling or co-location decisions | [Li and Wu, INFOCOM 2014](https://scholar.google.com/scholar?q=%22Let%27s+Stay+Together%22+traffic+aware+virtual+machine+placement), [Rac and Brorsson, IC2E 2023](https://orbilu.uni.lu/bitstream/10993/59936/1/3640823.pdf) |
| **Forecast + optimizer placement** | Short-horizon traffic forecasts and per-service profiles | Genetic algorithm or ILP over candidate placements including transfer cost | Deployment plan across regions | [Aceso, arXiv 2026](https://arxiv.org/abs/2603.10768) |
| **Predictive scaling** | Load/traffic time series | SMA + Fourier + ARIMA hybrid, or ML forecast | Capacity scheduled ahead of predicted load | [Scryer, Netflix 2013](http://techblog.netflix.com/2013/11/scryer-netflixs-predictive-auto-scaling.html), [AWS predictive scaling](https://docs.aws.amazon.com/autoscaling/ec2/userguide/predictive-scaling-policy-overview.html) |

## Percentile rightsizing: the dominant compute mechanism

The Kubernetes VPA recommender is the open-source reference, and its constants are readable in source. On master, the target is the **90th percentile** of CPU usage samples and of memory peaks (memory usage is aggregated as the peak over 24-hour intervals across an **8-day window**), multiplied by a **15% safety margin**, with lower and upper bounds at the 50th and 95th percentiles ([config.go](https://github.com/kubernetes/autoscaler/blob/master/vertical-pod-autoscaler/pkg/recommender/config/config.go), [aggregations_config.go](https://github.com/kubernetes/autoscaler/blob/master/vertical-pod-autoscaler/pkg/recommender/model/aggregations_config.go)). Samples older than a **24-hour half-life** count for less, and a confidence multiplier widens the upper bound when history is short — ×3 at 12 hours, ×2 at 24 hours, ×1.14 at one week — so the system claims less precision than it has data for ([recommender.go](https://github.com/kubernetes/autoscaler/blob/master/vertical-pod-autoscaler/pkg/recommender/logic/recommender.go)). OOM kills raise the memory recommendation by ×1.2 (at least +100 MiB), and recommendations never fall below 25m CPU / 250 MiB per pod. The recommender emits bounds only; savings numbers are added by consumers.

The vendor recommenders follow the same shape with different constants:

| System | Lookback | Decision rule | Savings estimate |
| --- | --- | --- | --- |
| GKE Recommender (Active Assist) | 15 days of signals; waits 3 days for new workloads; excludes the metric an HPA targets | Underprovisioned when utilization exceeds 150% for at least 10% of the time; overprovisioned when below 50% for at least 90% of the time | Projected monthly savings from request-weighted CPU and memory cost over the past 30 days; the docs state these are projections, not guarantees |
| Cast AI workload autoscaler | 3 hours to 7 days per resource; 30-day extension for sporadic jobs | CPU default at the 80th percentile (configurable p50–max), memory default max or p99, averaged across pods; 10% overhead default (hard cap 250%); a 10% optimization threshold gates changes, with an adaptive "dynamic" threshold; optional CPU-only predictive mode forecasts ≤3 days ahead from ≥5 days of history, refreshing every 30 minutes with a fixed 15% buffer | Request deltas bounded by min/max constraints; savings from projected request cost |
| Kubecost right-sizing | Configurable window and percentile | Environment profile (production versus development) sets target percentiles and margins | Current versus projected monthly request cost |

## Traffic-aware placement embeds cost at scheduling time

[Li and Wu](https://scholar.google.com/scholar?q=%22Let%27s+Stay+Together%22+traffic+aware+virtual+machine+placement) (INFOCOM 2014) build a traffic matrix from hypervisor counters, group interdependent VMs into k-degree "fraternity" communities, and place the groups by graph partitioning to minimize cross-topology traffic. [Rac and Brorsson](https://orbilu.uni.lu/bitstream/10993/59936/1/3640823.pdf) (IC2E 2023; extended in 2024 as *Cost-aware Service Placement and Scheduling in the Edge-to-Cloud Computing Continuum*) implement a Kubernetes scheduler plugin that weighs node prices together with network cost when making each scheduling decision. Both act at scheduling time on a live cluster; neither produces a periodic, operator-reviewed recommendation with a savings range.

[Aceso](https://arxiv.org/abs/2603.10768) (arXiv 2026) is the closest end-to-end pattern: a GBDT model forecasts the next hour of traffic at five-minute granularity from about one week of request traces; a profile table maps each traffic bucket to per-service CPU, memory, network and energy footprints (using μ+σ conservative values sampled from Prometheus and Kepler); the call-graph DAG identifies critical-path services that get pinned; and a genetic algorithm with region filtering minimizes a weighted carbon-plus-cost objective under latency SLOs, with data-transfer overhead included in the cost. It was evaluated on a DeathStarBench deployment across AWS regions plus a simulator validated to 2–3% error against it, reporting 37.4% carbon and 3.6% cost reduction in the EU scenario. This is deployment-time optimization, not recurring recommendations, and its traffic input is a forecast trained on request traces rather than measured directional flow bytes.

## Predictive scaling pre-provisions from load history

Netflix's Scryer (2013) combined SMA, Fourier analysis and ARIMA on traffic metrics to forecast predictable peaks and scale ahead of them. AWS predictive scaling applies ML to CloudWatch history (at least 24 hours required), detects daily and weekly patterns, forecasts future load, and schedules minimum capacity in advance while dynamic target-tracking scaling handles residuals; it retrains continuously. Both treat historical traffic as a forecast input, not as a cost-attribution input.

## What none of them does, and what our paper can claim

1. **Vendor recommenders are compute-only.** GKE, Cast AI and Kubecost generate requests and savings from CPU and memory windows; network cost appears in separate dashboards, not in the recommendation objective.
2. **Network-aware systems optimize placement, not recommendations.** Mahout, Rac and Brorsson and Aceso embed traffic in a scheduler or deployment optimizer; none emits an operator-facing report with per-recommendation evidence, constraints, savings ranges and revert conditions.
3. **No holdout validation of recommendation quality across windows.** None of the systems we found scores its recommendations by replaying the same future demand across different lookback windows, and none reconciles modeled savings against billing exports. Our 7-, 10- and 30-day comparison on a common holdout and the modeled-versus-observed savings split therefore have documented precedent for their parts but not for their combination.

## Practical notes for our implementation

- Adopt VPA-style confidence behavior: recommendations derived from short windows must widen bounds instead of claiming precision, which matches our existing per-window coverage reporting.
- Keep OOM events and throttling as recommendation inputs; the OOM bump-up ratio is established precedent.
- Aceso's evaluation pairing (validated simulator plus real regional deployment) supports our lab-plus-public-trace evaluation design.
- The GKE documentation explicitly calls its savings projections, not guarantees — cite this when defending our modeled-versus-observed distinction.

Bib entries added to [references.bib](../../paper/references.bib): li2014traffic, rac2023costeffective, christofidi2026aceso, jacobson2013scryer, kubernetes2026vpa.

Verification status: the VPA constants were read from the source on master; the GKE, Cast AI, AWS and Kubecost parameters come from official documentation pages fetched during this search; Aceso was read from its arXiv HTML; Rac and Brorsson's venue and authors were confirmed through search listings, while the PDF itself did not fetch on this host; Scryer and Li and Wu rest on the blog and search summaries respectively, and the INFOCOM paper has no direct publisher link verified here.

## Related software recorded in the earlier manuscript

| Project or company | Documented overlap with the proposed system |
| --- | --- |
| **Cast AI** | The closest commercial comparison in this initial survey. It has a read-only in-cluster monitoring agent, uses historical usage for workload rightsizing, reports cross-availability-zone network costs, and offers CastPilot, an AI assistant that explains Kubernetes costs and recommendations. Its workload autoscaler documents windows of up to seven days for regular workloads and an optional 30-day window for sporadic jobs. [Agent](https://docs.cast.ai/docs/about-the-read-only-agent), [Look-back configuration](https://docs.cast.ai/docs/workload-autoscaling-configuration), [Cast Radar](https://cast.ai/platform/cast-radar/), [CastPilot](https://docs.cast.ai/docs/castpilot-assistant) |
| **IBM Kubecost** | Documents container request recommendations, scheduled savings reports, cluster rightsizing, and a network-cost DaemonSet that can categorize cross-zone egress. This is a direct comparison for the proposed report and network attribution. [Request rightsizing](https://www.ibm.com/docs/en/kubecost/self-hosted/3.x?topic=savings-container-request-right-sizing-recommendations), [Cluster rightsizing](https://www.ibm.com/docs/en/kubecost/self-hosted/3.x?topic=savings-cluster-right-sizing-recommendations), [Network costs](https://www.ibm.com/docs/en/kubecost/self-hosted/2.x?topic=configuration-network-cost) |
| **DoiT PerfectScale** | Uses an agent to collect cluster utilization data and combines it with provider billing data in the DoiT Kubernetes offering. This overlaps with the proposed measurement and cost attribution pipeline. [DoiT Kubernetes documentation](https://help.doit.com/docs/kubernetes/intro) |
| **ScaleOps** | Continuously adjusts Kubernetes CPU and memory requests and limits based on workload demand. This overlaps with the workload rightsizing component. [ScaleOps pod rightsizing](https://scaleops.com/product/automated-pod-rightsizing/) |
| **OpenCost, Kubernetes VPA, and Karpenter** | OpenCost provides a cost allocation model. VPA in Off mode provides CPU and memory recommendations for comparison. Karpenter provides a node consolidation comparison on a supported cluster. [OpenCost](https://opencost.io/docs/specification/), [VPA recommendation mode](https://github.com/kubernetes/autoscaler/blob/master/vertical-pod-autoscaler/docs/quickstart.md), [Karpenter consolidation](https://karpenter.sh/docs/concepts/disruption/) |

</details>
