# Evidence-Based Kubernetes Cost Optimization with an In-Cluster AI Agent

**Research paper draft · Proposed system and evaluation**

## Abstract

Kubernetes operators can reduce resource requests or move workloads between nodes, but the effect on the cloud bill depends on whether those changes reduce provisioned capacity or billable traffic. This paper proposes an in-cluster AI agent that runs a custom collector binary to observe node and pod resource usage and network traffic. Using 7-, 10-, and 30-day observation windows, the system will generate recommendations for container rightsizing, node consolidation, and reducing billable network traffic. Each recommendation will include the supporting measurements, an estimated range of savings, and the operational constraints on applying it. The proposed evaluation compares recommendations against resource-only baselines on held-out traffic, validates selected changes in a test cluster, and measures whether AI-generated reports improve operator review compared with reports generated from the same evidence using a template.

## 1. Research questions

1. Does including workload-to-workload traffic and cloud pricing change which recommendations are feasible or how they rank compared with CPU- and memory-only analysis?
2. How do 7-, 10-, and 30-day observation windows affect estimated savings, recommendation stability, and workload performance under future demand?
3. With the same verified recommendations and supporting data, does an AI-generated report help operators make correct decisions faster than a template-generated report?

The proposed research contribution is a reproducible evaluation of these questions together, including where a recommendation would have saved money, where the apparent savings would have failed to materialize, and where the available evidence was insufficient.

## 2. Proposed system

The agent runs inside the Kubernetes cluster. The author will implement a custom collector binary that continuously discovers accessible nodes and pods, samples usage, and writes timestamped records to a persistent time-series store. A read-only agent Deployment can run the binary centrally when the cluster exposes the required telemetry. Where network observation requires node-local access, a DaemonSet can run the collection component separately with the permissions required by that network source.

| Data | Proposed source and purpose |
| --- | --- |
| Node capacity and pod placement | Kubernetes API for allocatable resources, node pools, zones, pod ownership, requests, limits, and scheduling constraints. |
| Node and container usage | Kubernetes resource metrics or an existing Prometheus pipeline for CPU and memory. Collect restarts, out-of-memory events, CPU throttling, and service-level indicators where the selected sources expose them. |
| Node and pod network traffic | Collect sent and received bytes. Where a compatible flow source is available, also associate traffic with source and destination workloads and zones. Verify that the source supplies byte volumes and quantify any sampling loss. |
| Cost inputs | Timestamped node prices and applicable network rates. Reconcile estimates with cloud billing exports when available. |

The Kubernetes resource metrics pipeline exposes CPU and memory usage. The prototype therefore needs a separate source for network telemetry. Cilium Hubble is a candidate for identifying communicating workloads in Cilium clusters. The prototype will verify byte accounting before using a flow source for savings estimates. [Kubernetes resource metrics pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/), [Cilium Hubble internals](https://docs.cilium.io/en/latest/internals/hubble/)

Retain at least 30 days of observations so shorter windows can be evaluated against the same data. Join samples and flow records to pod identities and their owning workloads using timestamps, since pods can be recreated and IPs can be reused. Record coverage separately for node metrics, pod metrics, and traffic attribution. Treat missing samples as unknown and report unattributed bytes explicitly. Store flow metadata and counters without collecting packet payloads.

## 3. Recommendation and report generation

- **Right-size workloads.** Compare per-container usage with requests over the selected window. Apply a documented headroom policy and check burst demand, recent out-of-memory events, CPU throttling, and any horizontal autoscaler that uses resource utilization before proposing new requests.
- **Consolidate or resize nodes.** Simulate rescheduling against allocatable CPU and memory, DaemonSet overhead, affinity, taints, topology spread, disruption budgets, and zone-bound volumes. Estimate compute savings from node-hours that the simulated change would actually remove or replace. Node autoscaling behavior depends on both scheduling constraints and resource requests. [Kubernetes node autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/)
- **Reduce billable traffic.** Identify high-volume paths and classify their traffic using the provider's billing rules. Test whether a candidate routing or placement change lowers billable transfer while preserving replica spread and availability targets. Track direction and account for each billable leg once, including when both endpoints observe the same flow.

The analysis code will calculate savings from the modeled difference in billable node-hours and network transfer, including collector, storage, and inference costs in the net result. A decrease in requested CPU or memory will be reported as capacity released. It will count as a compute saving only when the model identifies a change to billed capacity. Interacting recommendations will be evaluated jointly before estimating total savings. [OpenCost specification](https://opencost.io/docs/specification/)

The agent will call the analysis code and use the resulting evidence to assemble a ranked report. Each entry will give the workload or node pool, proposed change, observation window, metric coverage, pricing assumptions, estimate range, and conditions for validating or reverting the change. The model will explain tradeoffs using these records. The analysis code will own the calculations and constraint checks. The prototype will operate in report-only mode.

## 4. Related software and research

| Project or company | Documented overlap with the proposed system |
| --- | --- |
| **Cast AI** | The closest commercial comparison in this initial survey. It has a read-only in-cluster monitoring agent, uses historical usage for workload rightsizing, reports cross-availability-zone network costs, and offers CastPilot, an AI assistant that explains Kubernetes costs and recommendations. Its workload autoscaler documents windows of up to seven days for regular workloads and an optional 30-day window for sporadic jobs. [Agent](https://docs.cast.ai/docs/about-the-read-only-agent), [Look-back configuration](https://docs.cast.ai/docs/workload-autoscaling-configuration), [Cast Radar](https://cast.ai/platform/cast-radar/), [CastPilot](https://docs.cast.ai/docs/castpilot-assistant) |
| **IBM Kubecost** | Documents container request recommendations, scheduled savings reports, cluster rightsizing, and a network-cost DaemonSet that can categorize cross-zone egress. This is a direct comparison for the proposed report and network attribution. [Request rightsizing](https://www.ibm.com/docs/en/kubecost/self-hosted/3.x?topic=savings-container-request-right-sizing-recommendations), [Cluster rightsizing](https://www.ibm.com/docs/en/kubecost/self-hosted/3.x?topic=savings-cluster-right-sizing-recommendations), [Network costs](https://www.ibm.com/docs/en/kubecost/self-hosted/2.x?topic=configuration-network-cost) |
| **DoiT PerfectScale** | Uses an agent to collect cluster utilization data and combines it with provider billing data in the DoiT Kubernetes offering. This overlaps with the proposed measurement and cost attribution pipeline. [DoiT Kubernetes documentation](https://help.doit.com/docs/kubernetes/intro) |
| **ScaleOps** | Continuously adjusts Kubernetes CPU and memory requests and limits based on workload demand. This overlaps with the workload rightsizing component. [ScaleOps pod rightsizing](https://scaleops.com/product/automated-pod-rightsizing/) |
| **OpenCost, Kubernetes VPA, and Karpenter** | OpenCost provides a cost allocation model. VPA in Off mode provides CPU and memory recommendations for comparison. Karpenter provides a node consolidation comparison on a supported cluster. [OpenCost](https://opencost.io/docs/specification/), [VPA recommendation mode](https://github.com/kubernetes/autoscaler/blob/master/vertical-pod-autoscaler/docs/quickstart.md), [Karpenter consolidation](https://karpenter.sh/docs/concepts/disruption/) |

Prior research also addresses network costs directly. *Cost-aware service placement and scheduling in the Edge-Cloud Continuum* implements a Kubernetes scheduler plugin that incorporates network requirements and costs into placement. The proposed paper will examine a related question at the recommendation stage by testing whether measured traffic changes which operator-reviewed actions are worth taking under the same compute and availability constraints. A publication version will need a broader literature review before making a novelty claim. [Cost-aware service placement and scheduling in the Edge-Cloud Continuum](https://orbilu.uni.lu/bitstream/10993/59936/1/3640823.pdf)

## 5. Evaluation plan

1. **Collect a reusable dataset.** Start with one multi-zone Kubernetes cluster and one cloud provider. Include a steady service, a bursty service, scheduled jobs, and a workload with known cross-zone traffic. Collect at least 30 days for the longest observation window plus a later period for testing. Use controlled traffic with known byte totals to check attribution.
2. **Compare equivalent observation windows.** At each cutoff, use the preceding 7, 10, or 30 days to generate recommendations. Evaluate all three against the same subsequent demand. Use the existing configuration as a control, VPA recommendations in Off mode as a rightsizing baseline, and a resource-only version of the same placement analysis to isolate the benefit of traffic data. Where feasible, add a Karpenter consolidation run and compare with documented commercial recommendations when equivalent inputs are available.
3. **Validate selected recommendations.** Replay matched traffic against the unchanged cluster and an isolated test configuration with the proposed changes. Use repeat runs to compare billed or billable node-hours, transfer costs, p95 latency, error rate, restarts, out-of-memory events, and scheduling failures. Define acceptable performance and availability thresholds before testing. Track model-estimated savings separately from savings observed during the validation runs.
4. **Evaluate the AI report.** Present reviewers with AI-generated and template-generated reports built from the same recommendation records, with the presentation order balanced across reviewers. Measure decision accuracy, review time, and unsupported claims in each report. Use predefined decision criteria and keep the underlying calculations fixed.
5. **Measure overhead and reproducibility.** Record collector CPU and memory, lost samples, storage growth, and inference cost. Publish the collector source, deployment configuration, baseline settings, pricing assumptions, and anonymized aggregates or synthetic replay traces where possible.

## 6. Preliminary results

The in-cluster Go collector sampled live CPU, memory and cumulative network counters from a local Kubernetes cluster. A recurring analysis summarizes 7-, 10- and 30-day windows and reports their sample coverage. The current run is still accumulating history. Pod and node byte counters quantify observed traffic volume. Workload-pair attribution requires a separate flow source.

A public-data smoke test applied a worker CPU threshold of 1.25 times each series' training p95 to held-out CODEF observations. The first 75% of each eligible series supplied the training values. Across 29 series, 53 of 4,581 held-out samples (1.16%) exceeded the threshold. This descriptive result covers short worker-level experiments. It does not evaluate pod requests, multi-day observation windows, or savings. [CODEF dataset](https://doi.org/10.5281/zenodo.19005332)

In a separate two-node Kubernetes trial, one client sent 100 requests per case to a service with endpoints in two logical zones. Default routing returned 54 responses from the remote endpoint. With `PreferSameZone`, all 100 responses came from the local endpoint. After the local endpoint was removed and routing converged, all 100 responses came from the remote endpoint. The cases recorded zero request errors. The recorded bytes represent application response bodies, and the fallback sampling starts after convergence. [Kubernetes Service traffic distribution](https://kubernetes.io/docs/concepts/services-networking/service/#traffic-distribution)

Reproduction records include the [CODEF backtest](../experiments/codef-cpu/results/codef-19005332/result.md) and [first routing trial](../experiments/two-zone-routing/results/2026-11-19-first/result.md).

## 7. Limitations and remaining evaluation

Compute and transfer savings, latency changes, and 7-, 10-, and 30-day comparisons remain unmeasured. The evaluation needs verified directional flow bytes, candidate placements with differing compute costs, and a common future workload. Validity also depends on unobserved bursts, incomplete traffic attribution, workload changes between windows, provider-specific billing rules, and generalizability beyond the lab. The analysis will document which constraints rule out otherwise cheaper placements and how sensitive recommendations are to pricing and measurement assumptions.
