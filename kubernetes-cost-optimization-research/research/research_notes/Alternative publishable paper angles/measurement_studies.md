# Measurement and empirical characterization study opportunities in Kubernetes cost and resource management

Scope: measurement and characterization papers an independent researcher could finish in 3 to 6 months. The researcher has no production access and a small budget, but owns a per-pod CPU, memory, RX and TX collector and a two-zone kind lab. Searches were run on 2026-11-24. Items marked "preprint" are arXiv or TechRxiv papers that have not been peer reviewed, as far as the sources show. Only abstracts, search snippets and the fetched pages named below were read, not full papers.

## Candidate topics and prior art (a) to (g): is each already measured?

### Takeaway
Prior art differs a lot across the seven topics. Kepler accuracy (f) is already well studied, and spot interruption (g) now has real-EKS preprints. In contrast, nothing found measures in-place resize together with node autoscalers (a), the cross-zone byte reduction of `trafficDistribution` (c), or Helm chart default requests against measured usage (d). For Karpenter vs Cluster Autoscaler (b), the evidence is only blog posts and vendor case studies, with no peer-reviewed controlled study.

### Cited Findings

**(a) In-place pod resize at scale, interaction with node autoscalers, VPA InPlaceOrRecreate**
- In-place Pod Resize became stable (GA) in Kubernetes 1.35, released December 2025. The official post names prohibited combinations (swap, static CPU Manager, static Memory Manager) and admits "known race conditions between the kubelet and scheduler" with in-place resize — [Kubernetes blog, 2025-12-19](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga)
- The same post says VPA's `InPlaceOrRecreate` mode has graduated only to beta, with the eventual goal of stable. Third-party posts that call it GA are wrong — [Kubernetes blog](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga)
- Pod-level resources with in-place vertical scaling reached beta in v1.36, and the community is "focusing on VPA integration" — [Kubernetes blog, 2026-04-30](https://kubernetes.io/blog/2026/04/30/kubernetes-v1-36-inplace-pod-level-resources-beta/)
- Academic work so far applies resize to one workload type at a time. None of it characterizes the feature at cluster scale:
  - Serverless study of the 1.27 alpha that measures resize duration overhead — [arXiv 2311.09526 (preprint)](https://arxiv.org/abs/2311.09526)
  - MPI CFD rank-aware CPU reservation — [arXiv 2603.22691 (preprint)](https://arxiv.org/abs/2603.22691)
  - Sponge, inference serving with in-place vertical scaling — [arXiv 2404.00704 (preprint)](https://arxiv.org/abs/2404.00704)
  - PRISM, edge microservices, CPU-only in-place scaling — [arXiv 2608.21910 (preprint)](https://arxiv.org/abs/2608.21910)
- A Karpenter feature request says Karpenter "makes scheduling and disruption decisions assuming pod resource requests are immutable" and asks for resize awareness. The search found no evidence that it was implemented — [kubernetes-sigs/karpenter #829](https://github.com/kubernetes-sigs/karpenter/issues/829)
- Practitioner posts report that VPA falls back to eviction when a node cannot fit the resize. This is anecdotal, not measured — [DEV, "VPA in production: in-place resize works until it doesn't"](https://dev.to/ntctech/vertical-pod-autoscaler-in-production-in-place-resize-works-until-it-doesnt-1796)
- No academic or industry source was found that measures how often resizes end Deferred or Infeasible, how long they take at scale, or how they interact with Karpenter or Cluster Autoscaler consolidation (search: [resize/Karpenter query results incl. Zesty guide](https://zesty.co/finops-academy/auto-scaling/how-to-actually-in-place-pod-resize-work/)).

**(b) Karpenter vs Cluster Autoscaler, cost and disruption**
- The most transparent comparison is a SimKube blog post by David Morrison (September 13, 2024). It replayed DeathStarBench social-network traces in kind with KWOK fake nodes and 102 EC2 types, 10 runs per autoscaler. On the scaled-up trace, Cluster Autoscaler averaged about 1,000 pending pods and Karpenter about a quarter of that. Cluster Autoscaler's main loop took 20–60 s per scale-up, against at most about 12 s for Karpenter's provisioner. The author says it is "not a formal scientific experiment," and it used no diurnal load and no cost or disruption accounting — [Applied Computing blog](https://blog.appliedcomputing.io/p/using-simkube-10-comparing-kubernetes)
- An AWS Builder Center article (Parth Shah, 2026-11-18) collects self-reported results: Salesforce about 5% first-year savings across 1,000+ clusters, Slack about 12%, Audi more than 60%. It runs no benchmark of its own and has no disruption metrics — [AWS Builder Center](https://builder.aws.com/content/3MIVfYSpkkwbMAAbGF65UR8Smge/cluster-autoscaler-vs-karpenter-on-amazon-eks-seven-claims-tested-and-what-agent-workloads-change)
- A vendor benchmark reports that Karpenter with consolidation saved 9.1% over baseline — [CAST AI blog](https://cast.ai/blog/karpenter-vs-cluster-autoscaler/)
- The only academic items found were a low-visibility journal survey, which claims Karpenter has lower provisioning latency — [ASRJETS](https://asrjetsjournal.org/American_Scientific_Journal/article/download/12002/2888/28421) — and KubePACS, which compares only against Karpenter — [arXiv 2604.24027 (preprint)](https://arxiv.org/abs/2604.24027)

**(c) `trafficDistribution: PreferSameZone` / topology-aware routing**
- The feature is defined in KEP-4444 (traffic distribution) and KEP-3015 (PreferSameZone and PreferSameNode). KEP-3015 says "topologically proximate" may be interpreted differently by different implementations — [KEP-4444](https://www.kubernetes.dev/resources/keps/4444/); [KEP-3015](https://www.kubernetes.dev/resources/keps/3015/)
- Sources disagree on version status. NGINX docs say 1.34+ accept PreferSameZone by default; OVHcloud says trafficDistribution is GA in 1.33 and the new values were alpha in 1.33 — [NGINX docs](https://docs.nginx.com/nginx-ingress-controller/configuration/topology-aware-routing/); [OVHcloud blog](https://blog.ovhcloud.com/discover-kubernetes-1-33-features-topology-aware-routing-in-multi-zones-kubernetes-clusters/)
- Istio ambient implements the same API differently, so implementations can be compared — [Istio docs](https://istio.io/latest/docs/ambient/usage/traffic-distribution/)
- All reduction figures found come from vendor blogs, such as "up to 70%" cost cuts and "70–80% intra-AZ," none with a controlled measurement. The only measurement advice is practitioner-level: check EndpointSlice hints and cloud network metrics — [InfraForensics](https://infraforensics.com/aws-cross-az-data-transfer-charges-inter-zone-traffic-audit-2026/); [OneUptime GKE guide](https://oneuptime.com/blog/post/2026-02-17-how-to-use-gke-topology-aware-routing-to-reduce-cross-zone-network-costs/view)
- No peer-reviewed or preprint measurement of cross-zone byte reduction or load imbalance under PreferSameZone was found.

**(d) Requests vs usage in public Helm charts and manifests**
- An Empirical Software Engineering 2025 registered report mined Artifact Hub Helm charts with seven scanners. "Absent resource limit" was among 11 security misconfiguration categories. It treats resources as a policy-presence check and does not compare default values with measured usage — [arXiv 2403.09537 (preprint version)](https://arxiv.org/abs/2403.09537); [PMC published version, DOI 10.1007/s10664-025-10688-0](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12227474/)
- A vendor scan of 100+ charts reports 50–60% have no requests or limits (60% have no memory limits; 51% declare no CPU requests). It is not peer reviewed — [Prequel blog 2025](https://www.prequel.dev/blog-post/the-real-state-of-helm-chart-reliability-2025-hidden-risks-in-100-open-source-charts)
- Cluster-level overprovisioning numbers come from vendors only:
  - CAST AI 2024 benchmark: 13% of provisioned CPU and 20% of memory used across about 4,000 clusters — [ITPro](https://www.itpro.com/cloud/cloud-management/kubernetes-over-provisioning-is-causing-cloud-bills-to-skyrocket-and-developer-resource-anxiety-is-a-key-factor)
  - Datadog's 2020 figure: 49% of containers use under 30% of requested CPU — [Datadog blog](https://datadoghq.com/blog/kubernetes-cpu-requests-limits)
- No study was found that deploys charts, measures their idle or benchmark usage, and compares it with the chart's default `resources`.

**(e) Cost of observability itself**
- An ICPE 2026 paper (Reichelt et al.) benchmarks Java tracing agents and finds OpenTelemetry at about 315 ns per call. This is a microbenchmark, not per-node cluster cost — [ICPE 2026 preprint PDF](https://icpe2026.spec.org/preprint/Benchmarking_the_Overhead_of_Distributed_Tracing_Agents_2.pdf)
- An edge GPU study with 200 ms sampling measured the Prometheus server at about 1.5 cores and 15 GB RAM, exporters at about 35% CPU and 300 MB, and about 115 KBps per node — [arXiv 2510.20495 (preprint)](https://arxiv.org/abs/2510.20495)
- eBPF dependency-discovery tools (Coroot, Caretta, Ripple) were measured at 0.7–4.4 ms added latency, with Ripple using up to about 10–12% of a core — [arXiv 2510.15490 (preprint)](https://arxiv.org/abs/2510.15490)
- A Kubernetes issue from about 2015 notes that the CPU and memory cost of Prometheus metrics in components had never been measured. No follow-up study was found — [kubernetes/kubernetes #18571](https://github.com/kubernetes/kubernetes/issues/18571)
- No study was found that compares the per-node cost (CPU, memory, network egress, and dollars) of standard Kubernetes observability stacks under one controlled workload. Examples are kube-prometheus-stack, OTel Collector DaemonSet, Grafana Alloy, Datadog agent, and Cilium/Hubble.

**(f) Energy and carbon of idle capacity (Kepler)**
- An IEEE-published study finds Kepler's container-level estimates have an RMSE of 11.9 W against RAPL, about a 15× overestimate, and that co-tenancy hurts accuracy — [IEEE Xplore 11371310](https://ieeexplore.ieee.org/abstract/document/11371310/); [TechRxiv preprint](https://www.techrxiv.org/doi/pdf/10.36227/techrxiv.175825680.03395162/v1)
- Pijnacker finds Kepler misattributes power to system processes and proposes KubeWatt — [arXiv 2504.10702 (preprint)](https://arxiv.org/abs/2504.10702); [RUG MSc thesis](https://fse.studenttheses.ub.rug.nl/34420/1/mCS2024PijnackerB.pdf)
- Other evaluations:
  - EdgeCom 2025 concludes Kepler does not consistently give satisfactory container attribution — [IEEE CSDL](https://www.computer.org/csdl/proceedings-article/edgecom/2025/877900a079/2du5c0fpAfC)
  - A model-training pipeline paper reports about 2× better cross-platform accuracy — [arXiv 2407.00878 (preprint)](https://arxiv.org/abs/2407.00878)
  - A carbon-aware scheduling survey exists — [arXiv 2508.05949 (preprint)](https://arxiv.org/abs/2508.05949)

**(g) Spot interruption behavior with Karpenter**
- Argus is a real-EKS study with 80 trials. It finds that reacting on the 2-minute notice degrades toward no protection once interruptions outpace the notice. It uses a custom operator, not Karpenter — [arXiv 2609.39067 (preprint)](https://arxiv.org/abs/2609.39067)
- KubePACS builds multi-objective spot provisioning inside the Karpenter controller — [arXiv 2604.24027 (preprint)](https://arxiv.org/abs/2604.24027)
- A cloud-native HPC runtime study uses AWS FIS to inject interruptions and reports that capacity rebalancing cuts handling overhead by about 50% — [arXiv 2603.14630 (preprint)](https://arxiv.org/abs/2603.14630)
- Anecdote: over 5% of 240 Karpenter NodeClaims were interrupted within 3 minutes of launch over about 16 hours — [aws/karpenter-provider-aws #6425](https://github.com/aws/karpenter-provider-aws/issues/6425). Karpenter exposes `spot_interrupted` and `rebalance_recommendation` disruption-reason metrics — [Karpenter metrics docs](https://karpenter.sh/v1.15/reference/metrics/)

### Inferences
- **(a) is the most open gap.** Resize went GA only in December 2025, VPA in-place mode is still beta, and Karpenter's own issue tracker says its consolidation assumes immutable requests. A study could measure three things: the rate of Deferred and Infeasible outcomes against node fill level, resize latency against pod count, and whether consolidation undoes or fights resize-driven shrinkage. That study would be first-of-kind. It also follows directly from the author's earlier joint request planner work.
- **(c) fits the existing lab and collector almost exactly.** Per-pod RX and TX bytes, labelled by zone, can directly measure the cross-zone byte fraction and per-endpoint load imbalance. The comparison would cover default routing, PreferSameZone, PreferSameNode, and the older topology-aware hints, across replica skew. kind zones are synthetic, so latency results will not transfer to the cloud. Byte fractions and imbalance do transfer, because they depend on EndpointSlice and kube-proxy logic, not physics.
- **(d) is novel as a measurement framing.** The EMSE study only checks whether resource fields are present. A paper that installs the top-N Artifact Hub charts and measures idle and loaded usage would quantify the "default request inflation" that end users inherit. Two complications are workload realism for loaded runs and charts that need external dependencies.
- **(e) is partly occupied.** ICPE already publishes tracing-agent overhead. A per-node dollar cost comparison of full monitoring stacks, as a fraction of node cost by node size, still appears open and is cheap to run on kind or a few small VMs.
- **(b) is crowded with vendor claims but has no controlled study.** On a small budget it would have to be simulation-based, using SimKube or KWOK. That reduces credibility on real cloud provisioning latency and interruptions, but cost and disruption counts under diurnal replay are still measurable.
- **(f) and (g) are poor fits.** Kepler accuracy is well covered, and Kepler cannot be validated in kind or VMs without RAPL or BMC access. Spot interruptions are uncontrollable, need sustained AWS spend, and already have real-EKS preprints.

### Gaps
- Not verified whether Karpenter merged in-place-resize awareness after issue #829, or whether Cluster Autoscaler handles resized pods differently. The Karpenter and CA changelogs for 2026 should be checked before writing.
- Not verified whether the kubernetes-sigs/karpenter KWOK cloud provider can run Karpenter consolidation inside kind for (a) and (b). This needs to be confirmed in the repository.
- KubeCon talk schedules and YouTube were not searched, so practitioner talks measuring resize or PreferSameZone may exist.
- Google Scholar, ACM DL and IEEE Xplore were not searched directly. The "no study found" statements rest on web search over arXiv, publisher pages and blogs.

## Which venues publish measurement and experience papers in this area?

### Takeaway
ICPE 2027 (Industry and Research tracks, Gothenburg, May 24–28, 2027) and the Middleware Experimentation and Deployment track are the two verified fits for measurement and experience papers. ICPE's Industry track takes 10-page papers, is not double-blind, and requires in-person presentation. Middleware papers can run 12 pages, and the call explicitly rewards "lessons learned." Deadlines for SoCC 2027, IEEE CLOUD 2027 and IMC 2027 were not found.

### Cited Findings
- **ICPE 2027 Industry track:**
  - Papers are marked "Industrial Paper," use ACM double-column format, and run at most 10 pages excluding references, plus up to 2 extra pages at camera-ready. Review is NOT double-blind.
  - A new application of known theory at scale fits this track. Research, theory or experience papers may also go to the research track regardless of affiliation.
  - Chairs are Sören Henning (Dynatrace) and Sai Malleni (Nvidia).
  - ICPE 2027 runs May 24–28, 2027 in Gothenburg, fully in person — [ICPE 2027 Industry Track](https://icpe2027.spec.org/tracks-and-submissions/industry-track/)
- **ICPE 2027 other tracks:** Research, Industry, Industry Presentation (new), Journal-first, Artifact ("software, data, benchmarks, traces"), Emerging research, Poster/demo, Data challenge. At least one author must present each accepted paper in person — [ICPE 2027 Call for Contributions](https://icpe2027.spec.org/call-for-contributions/)
- **ICPE 2026 precedent:** The 2026 Industry track welcomed "old ideas that have not previously been published," which is friendly to experience reports. ICPE 2026 also published the tracing-agent overhead benchmark — [ICPE 2026 Industry Track](https://icpe2026.spec.org/tracks-and-submissions/industry-track/); [ICPE 2026 preprint](https://icpe2026.spec.org/preprint/Benchmarking_the_Overhead_of_Distributed_Tracing_Agents_2.pdf)
- **Middleware 2026:**
  - Tracks are Research, Experimentation and Deployment ("comprehensive experimental evaluations of alternative designs," judged on "the quality and weight of the lessons learned"), and Big Ideas.
  - Research and E&D papers are limited to 12 pages of technical content; Big Ideas to 6.
  - Submission is in two cycles (Winter: full paper December 12, 2025; Summer: June 5, 2026), with possible major or minor revision.
  - The call does not mention negative results — [Middleware 2026 CFP](https://middleware-conf.github.io/2026/calls/call-for-research-papers)
- Middleware's separate industry track for 6-page papers was last seen in 2023 — [Middleware 2023 industry CFP](https://middleware-conf.github.io/2023/calls/call-for-industry-papers)
- SIGMOD 2027's industrial track requires a non-academic author and is due 2026-11-24. It is a poor topical fit, listed only for completeness — [SIGMOD 2027 industrial CFP](https://2027.sigmodconf.hosting.acm.org/calls_industrial_track_papers.shtml)

### Inferences
- **(a) and (c)** fit best at **ICPE 2027 Research** or **Middleware 2027 E&D** as "comprehensive experimental evaluation" papers. The ICPE 2027 research deadline is probably already past or close, since ICPE research deadlines are usually in autumn; verify this. A realistic path is an arXiv preprint, then the Middleware 2027 Summer cycle or ICPE 2028.
- **(d) Helm defaults** would also suit software engineering venues that already published the Artifact Hub study: EMSE, MSR mining track, ICSE SEIP. This is an inference from the EMSE precedent; their CFPs were not checked.
- **(e) observability cost** fits the ICPE Industry or Research track directly, since ICPE published the closest prior work.
- The ICPE Artifact track and Data challenge track offer a secondary outlet for the per-pod RX/TX dataset itself.

### Gaps
- Exact ICPE 2027 research and industry deadlines were not retrieved; the important-dates page was not fetched.
- SoCC 2027, IEEE CLOUD 2027 (industry and experience tracks), IMC 2027 (which takes short measurement papers), SIGMETRICS/POMACS, and CNCF research or TAG outlets were not verified. No page limits or deadlines are given for them here, to avoid inventing details.
- Whether Middleware 2027 keeps the E&D track and the same cycle dates is unconfirmed.

## Ranking by novelty × feasibility for this author

### Takeaway
1. In-place resize × node-autoscaler consolidation (a)
2. PreferSameZone cross-zone bytes and imbalance (c)
3. Helm chart default requests vs measured usage (d)
4. Per-node cost of observability stacks (e)
5. CA vs Karpenter under diurnal replay, simulation only (b)
6. Spot interruption with Karpenter (g)
7. Kepler idle-capacity carbon (f)

### Cited Findings
- The rank-1 gap rests on GA timing, VPA beta status, and Karpenter's immutable-request assumption — [Kubernetes blog](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga); [karpenter #829](https://github.com/kubernetes-sigs/karpenter/issues/829). Prior resize papers are single-workload — [arXiv 2311.09526](https://arxiv.org/abs/2311.09526); [arXiv 2603.22691](https://arxiv.org/abs/2603.22691)
- The rank-2 gap: only vendor estimates exist for the reduction — [InfraForensics](https://infraforensics.com/aws-cross-az-data-transfer-charges-inter-zone-traffic-audit-2026/). Implementations are allowed to differ — [KEP-3015](https://www.kubernetes.dev/resources/keps/3015/)
- The rank-3 gap: prior chart studies check only whether resource fields are present — [arXiv 2403.09537](https://arxiv.org/abs/2403.09537); [Prequel](https://www.prequel.dev/blog-post/the-real-state-of-helm-chart-reliability-2025-hidden-risks-in-100-open-source-charts)
- Rank 4 is partly occupied — [ICPE 2026 tracing overhead](https://icpe2026.spec.org/preprint/Benchmarking_the_Overhead_of_Distributed_Tracing_Agents_2.pdf); [arXiv 2510.20495](https://arxiv.org/abs/2510.20495)
- Rank 5 has a simulation precedent — [SimKube blog](https://blog.appliedcomputing.io/p/using-simkube-10-comparing-kubernetes)
- Ranks 6 and 7 are crowded — [arXiv 2609.39067](https://arxiv.org/abs/2609.39067); [IEEE 11371310](https://ieeexplore.ieee.org/abstract/document/11371310/)

### Inferences
Novelty and feasibility are each scored High, Medium or Low, from the evidence above.

| Rank | Topic | Novelty | Feasibility (kind lab, small budget, 3–6 mo) | What the paper measures | Likely venue |
|---|---|---|---|---|---|
| 1 | (a) In-place resize × Karpenter/CA consolidation × VPA InPlaceOrRecreate | High | Medium-High: kind on Kubernetes 1.35+ with cgroup v2; KWOK-backed Karpenter if workable; a few hours of small real-cloud runs to validate | Resize latency distribution against pods per node and resize rate; Deferred and Infeasible rates against node fill; VPA eviction fallback rate; whether consolidation removes nodes made reclaimable by shrinking, or causes evictions that undo resizes; node-hours saved against restart-based VPA | ICPE 2027/2028 Research, Middleware E&D |
| 2 | (c) trafficDistribution PreferSameZone/PreferSameNode vs hints vs default | High | High: the two-zone kind lab and RX/TX collector are exactly the needed instruments | Cross-zone byte fraction; per-endpoint request and CPU imbalance under replica skew; fallback behavior when a zone has 0 or 1 endpoints; kube-proxy vs Cilium vs Istio ambient implementations; dollar model at $0.01/GB per direction (vendor-cited rate, verify against AWS pricing) | ICPE, Middleware E&D; possibly a short IMC paper (unverified) |
| 3 | (d) Helm chart default requests vs measured usage | Medium-High | High: needs only compute for installing charts, but realistic load generation is hard | Requested/used ratio at idle and under a standard load for the top-N Artifact Hub charts; share with no requests; implied wasted node-cost per install | MSR/EMSE (inference), ICPE |
| 4 | (e) Per-node cost of observability stacks | Medium | High | CPU, memory and egress per node for kube-prometheus-stack, OTel Collector, Alloy and eBPF agents across scrape intervals and cardinality; cost as a % of node price by size | ICPE Industry/Research |
| 5 | (b) CA vs Karpenter under diurnal replay | Medium | Medium: simulation only on this budget | Node-hours, pending-pod time, evictions per day, consolidation churn under diurnal traces | Middleware E&D |
| 6 | (g) Spot interruption with Karpenter | Low-Medium | Low: needs sustained AWS spend, and interruptions cannot be controlled | Interruption-to-reschedule time, cascade evictions | — |
| 7 | (f) Kepler idle-capacity carbon | Low | Low: needs RAPL or BMC ground truth that kind and most VMs lack | — | — |

- **Recommended pairing:** (a) as the main paper, since it extends the joint request planner line and needs Karpenter. (c) can run in parallel as a fast second paper on the existing lab. (c) also produces the pairwise zone byte data that the earlier report said no public trace provides.

### Gaps
- Real-cloud validation costs for (a) and (c) were not estimated.
- Whether kind or kube-proxy in the lab supports PreferSameNode on the chosen Kubernetes version was not checked. Sources disagree on version status.
- No search was run for the exact phrase "default resource requests" in MSR or ICSE 2025–2026 proceedings, so a recent study of (d) may have been missed.
