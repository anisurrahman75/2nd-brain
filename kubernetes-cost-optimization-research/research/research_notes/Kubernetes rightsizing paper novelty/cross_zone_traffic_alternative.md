# Alternative direction: Kubernetes cross-zone (inter-AZ) and egress cost optimization from a measured traffic matrix

Research date: 2026-11-24. Budget: about 18 tool calls (web search and fetch). Several items are only verified from abstracts, search snippets or secondary summaries, and are marked as such.

## Q1. Academic prior work (2018–2026) on communication-aware / network-aware container placement: what do they optimize, and does any target inter-AZ dollar charges?

### Takeaway
Network-aware Kubernetes scheduling is a well-populated academic area: NetMARKS (INFOCOM 2021), Nautilus (IPDPS 2021 / TPDS 2022), Diktyo (TNSM 2023, upstreamed into scheduler-plugins) and TraDE (TPDS 2026). All of them optimize latency, throughput or bandwidth. None of the papers found treats cloud inter-AZ data-transfer **dollar charges** as the objective, and none puts that charge in tension with zone spread or availability. The gap is in the objective and the evaluation, not in the mechanism. Graph partitioning, traffic-weighted affinity and scheduler extenders are all prior art.

### Cited Findings
- **NetMARKS** (Wojciechowski et al., IEEE INFOCOM 2021) is a Kubernetes pod scheduling approach that uses dynamic network metrics collected with the Istio service mesh. It is described as "fully backward compatible". — [IEEE Xplore 9488670](https://ieeexplore.ieee.org/abstract/document/9488670); [Samsung Research listing](https://research.samsung.com/research-papers/NetMARKS-Network-Metrics-AwaRe-Kubernetes-Scheduler-Powered-by-Service-Mesh)
- NetMARKS is a scheduler extender that reads Istio byte counters (`istio_request_bytes_sum`, `istio_response_bytes_sum`). Its stated goals are saving inter-node bandwidth and reducing response delay, not dollar cost. Source is a secondary summary via search; the original page was not opened. — [Samsung Research blog](https://research.samsung.com/blog/Open-Source-Kubernetes-for-the-next-level-of-network-virtualization)
- **TraDE: Network and Traffic-aware Adaptive Scheduling for Microservices Under Dynamics**, by Ming Chen, Muhammed Tawfiqul Islam, Maria Rodriguez Read and Rajkumar Buyya. arXiv 2411.05323 (v1 Nov 2024, v2 Oct 2025); journal reference IEEE TPDS vol. 37 no. 1, Jan 2026. It adaptively redeploys microservice instances. Compared with NetMARKS it reports up to 48.3% lower average response time, 1.2–1.5x throughput and a 95.36% goodput ratio. The abstract is about latency/QoS and does not mention availability zones or data-transfer charges. I checked only the abstract. — [arXiv 2411.05323](https://arxiv.org/abs/2411.05323)
- **Nautilus**, by Kaihua Fu, Wei Zhang, Quan Chen, Deze Zeng, Xin Peng, Wenli Zheng and Minyi Guo: "QoS-Aware and Resource Efficient Microservice Deployment in Cloud-Edge Continuum," IPDPS 2021. Extended version: "Adaptive Resource Efficient Microservice Deployment in Cloud-Edge Continuum," IEEE TPDS 33(8):1825–1840, 2022, DOI 10.1109/TPDS.2021.3128037. Its mapper partitions the microservice graph by communication overhead (graph cut) and maps partitions to nodes. It adds RL-based resource management. It reports 23.9% lower compute usage and 53.4% lower network bandwidth while meeting 99th-percentile latency. Details come from a catalog record and a reading-group summary; I did not read the full text. — [DOCC Lab reading group](https://docc-lab.github.io/reading-group/nautilus); [catalog record](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_journals_2607876104)
- **Diktyo: Network-Aware Scheduling in Container-Based Clouds**, IEEE TNSM vol. 20 no. 4 (Dec 2023), pp. 4461–4477. It reports up to 22% higher database throughput and 45% lower response time. Its implementation is in kubernetes-sigs/scheduler-plugins: an `AppGroup` CRD (microservice dependencies), a `NetworkTopology` CRD ("weights between regions and zones" for network cost), a TopologicalSort QueueSort plugin and a NetworkOverhead Filter/Score plugin. The "cost" weights are abstract latency/cost weights, not pulled from a cloud bill, and the dependency traffic is declared rather than measured. — [IEEE Xplore 10111024](https://ieeexplore.ieee.org/document/10111024/references); [scheduler-plugins network-aware KEP](https://scheduler-plugins.sigs.k8s.io/docs/kep/260-network-aware-scheduling/readme); [NetworkOverhead plugin docs](https://scheduler-plugins.sigs.k8s.io/docs/plugins/networkaware)
- "Network-Aware Container Scheduling in Multi-Tenant Data Center" (arXiv 1909.07673, preprint) formulates container placement as a MILP with GPU-accelerated heuristics. The context is a data center, not cloud AZ billing. — [arXiv 1909.07673](https://arxiv.org/pdf/1909.07673)
- "Cost-aware service placement and scheduling in the Edge-Cloud Continuum" (ACM; open PDF at Univ. Luxembourg) proposes two cost-aware Kubernetes scheduling plugins and a network-aware rescheduler. Its cost policy uses CPU and network usage, and the setting is edge-to-cloud, not AZ boundaries. I did not verify authors or venue details. — [ORBilu PDF](https://orbilu.uni.lu/bitstream/10993/59936/1/3640823.pdf); [ResearchGate](https://www.researchgate.net/publication/377458113_Cost-aware_service_placement_and_scheduling_in_the_Edge-Cloud_Continuum)
- "Cost Minimization in Multi-cloud Systems with Runtime Microservice Re-orchestration" (arXiv 2401.01408, preprint, 2024) uses an ILP to minimize multi-cloud virtual-node cost, with delay-sensitive microservices co-located in the same regional cluster. It is framed around node cost, not egress. Based on the search snippet only. — [arXiv 2401.01408](https://arxiv.org/html/2401.01408)
- Other recent placement preprints optimize interference, cross-node communication penalties or carbon+cost+latency, but snippets show no AZ billing model: "Interference-Aware Cross-Application Placement" (arXiv 2606.25922), Aceso (arXiv 2603.10768) and "A Kubernetes Scheduler Plugin for Cluster-Wide Placement Optimisation" (arXiv 2608.06987). I did not read their full texts. — [arXiv 2606.25922](https://arxiv.org/pdf/2606.25922); [arXiv 2603.10768](https://arxiv.org/pdf/2603.10768v1); [arXiv 2608.06987](https://arxiv.org/pdf/2608.06987)
- Follow-up papers critique NetMARKS for lacking bi-directional traffic analysis and for possibly causing imbalanced load distribution. Source is a search-snippet summary of citing papers. — [arXiv 2411.05323](https://arxiv.org/pdf/2411.05323)
- Two targeted searches ("cross-AZ" + microservice placement paper; "inter-zone data transfer cost" + network-aware scheduling) found no academic paper whose objective is cloud inter-AZ $/GB. The hits were practitioner blogs and an open-source webhook. — [search hits e.g. Lablabs](https://lablabs.io/blog/taming-the-cross-az-tax-optimizing-kubernetes-traffic-on-aws-eks); [toredash/automatic-zone-placement](https://github.com/toredash/automatic-zone-placement)

### Inferences
- Mechanism novelty is low. Graph partitioning of the call graph (Nautilus), byte-counter-driven scheduling (NetMARKS) and a zone-weighted NetworkOverhead score (Diktyo) already exist. A paper that just says "we schedule using traffic" would be scooped by reviewers.
- Objective and evaluation novelty looks moderate. One angle: treat inter-AZ $/GB (asymmetric across AWS/GCP/Azure) as the objective under explicit availability constraints (minimum zones per workload, maximum zone skew, survivable zone loss), and report dollars saved versus availability lost. Another: compare placement-based remedies (co-location) with routing-based ones (trafficDistribution, mesh locality) on the same measured matrix. I found neither in the literature.
- An absence-of-evidence caveat applies. With about 18 calls I could not do an exhaustive ACM/IEEE sweep, and a 2025–2026 workshop paper on this exact framing could exist.

### Gaps
- I did not read full texts of NetMARKS, Nautilus, Diktyo or TraDE to confirm none has a dollar-cost section.
- I did not search for service-mesh locality-specific academic papers (e.g., Envoy locality weighting evaluations), and no such paper surfaced.
- Google Scholar/ACM DL were not queried directly, so recall for 2025–2026 workshop papers (e.g., SoCC, Middleware, CLOSER, IC2E) is uncertain.

## Q2. Current cloud pricing for inter-AZ and egress, and industry anecdotes on its share of Kubernetes bills

### Takeaway
AWS and GCP still bill intra-region cross-zone traffic at roughly $0.01/GB. On AWS it is billed on both sides, so effectively $0.02/GB moved. Azure eliminated inter-AZ charges in May 2024. This splits the economics. The paper is relevant to AWS and GCP (and probably other providers), while on Azure the trade-off is only latency versus availability. Datadog's 2024 report says cross-AZ traffic is about half of all data-transfer spend and affects 98% of organizations. That is the strongest citable "why this matters" statistic.

### Cited Findings
- **AWS**: cross-AZ traffic within a region is $0.01/GB out plus $0.01/GB in, so each GB moved shows twice on the bill (effectively $0.02/GB). Sources are third-party; I did not retrieve the official AWS EC2 data-transfer pricing table in this session. — [Last Week in AWS](https://www.lastweekinaws.com/blog/aws-cross-az-data-transfer-costs-more-than-aws-says); [AWS Architecture Blog: overview of data transfer costs](https://aws.amazon.com/blogs/architecture/overview-of-data-transfer-costs-for-common-architectures); [spendark 2026](https://spendark.com/blog/aws-data-transfer-cost/)
- **GCP**: the networking pricing page charges per GiB for VM traffic to a different zone in the same region (internal or external IP, same VPC). Same-zone internal-IP traffic is free. Secondary sources put the rate at about $0.01/GiB but disagree on whether it is charged once or in each direction. The fetch of the official page was truncated, so I could not confirm the rate table. — [Google Cloud: All networking pricing](https://cloud.google.com/vpc/network-pricing); [nOps GCP egress guide](https://www.nops.io/blog/gcp-egress-cost/)
- **Azure**: an Azure Updates entry dated 21 May 2024 says Azure no longer charges for data transfer between availability zones in the same region (private or public IP). It was $0.01/GB before. Inter-region (from about $0.02/GB) and internet egress are still charged. — [Azure Update](https://azure.microsoft.com/updates/update-on-interavailability-zone-data-transfer-pricing); [InfoQ, June 2024](https://www.infoq.com/news/2024/06/azure-az-transfer-fees/); [DatacenterDynamics](https://datacenterdynamics.com/en/news/microsoft-removes-egress-fees-for-moving-data-between-availability-zones-in-same-azure-cloud-region)
- One practitioner source says the Azure price API still lists a $0.01 meter. This conflicts with the announcement, and I could not verify it. — [search summary; e.g., zop.dev](https://zop.dev/cloud-network-costs)
- **Datadog State of Cloud Costs (2024 edition; data May 2023–April 2024, AWS CUR `aws_datatransfer_type` tag)**: "Cross-AZ traffic makes up half of data transfer costs". Organizations "spend almost as much on sending data from one availability zone (AZ) to another" as on all other data-transfer types combined, and **98 percent** of organizations are affected. It recommends "colocating related resources within a single AZ whenever availability requirements allow." The report gives no data-transfer share of the total bill. — [Datadog State of Cloud Costs](https://www.datadoghq.com/state-of-cloud-costs/)
- Datadog engineering reportedly found that about two-thirds of the data its applications fetched came from a different AZ, and estimated about $630k/year savings from rack-awareness. This is secondary (via search summary); I did not open the primary post. — [Datadog cloud-costs learnings blog](https://www.datadoghq.com/blog/cloud-costs-study-learnings/)
- Halodoc engineering: zone-aware routing cut cross-AZ data-transfer spend by about 25%, with a modest latency gain. Company blog. — [Halodoc blog](https://blogs.halodoc.io/kubernetes-optimization-using-in-place-pod-resizing-and-zone-aware-routing/)
- Lablabs worked example: about 67% of internal traffic was cross-zone in a 60-node EKS cluster, estimated at about $7.2k/year. — [Lablabs](https://lablabs.io/blog/taming-the-cross-az-tax-optimizing-kubernetes-traffic-on-aws-eks)
- Uniform random endpoint selection over N equal zones sends (N−1)/N of traffic cross-zone (about 66% for 3 zones). Illustrative blog model. — [Medium: trafficDistribution](https://medium.com/@shkatara/cut-your-kubernetes-cloud-bill-with-trafficdistribution-6c63e311cbb3)
- Individual blog: zone-aware monitoring eliminated more than $10k/year in AWS cross-zone costs. — [Medium, Rauniyar](https://medium.com/@vijayrauniyar1818/how-we-eliminated-10k-year-in-aws-cross-zone-data-transfer-costs-with-zone-aware-kubernetes-09fff0c2435b)

### Inferences
- The paper's cost model must be provider-parameterized: AWS 2×$0.01, GCP about $0.01 (direction to confirm), Azure $0. Azure's change is a useful natural contrast and also a threat: if AWS/GCP follow, the dollar motivation disappears, while latency and availability motivations remain.
- Anecdotal absolute savings ($7k–$630k/year) are modest for small clusters and large only at scale. A paper should report savings as a fraction of data-transfer spend and per-GB-moved, not only in absolute dollars.

### Gaps
- I could not fetch official AWS and GCP rate tables in this session. Confirm them before citing exact numbers (GCP direction semantics especially).
- I found no 2025/2026 edition of the Datadog report with updated cross-AZ figures.
- I found no primary Grafana Labs or Coinbase post quantifying cross-AZ Kubernetes cost. Searches returned only Coinbase observability-migration stories, which are not relevant.
- I found no published figure for "inter-AZ as % of total Kubernetes bill"; the only figure is relative to data-transfer spend.

## Q3. Kubernetes and mesh features and their limitations: what gap remains for an optimizer?

### Takeaway
Kubernetes now has stable routing-side tools. Topology Aware Routing (`topology-mode: Auto`) and `trafficDistribution: PreferSameZone/PreferSameNode` are GA in v1.35 (Dec 2025). Istio locality LB is on by default. All of these are **routing-only and reactive to wherever pods already are**. They assume inbound traffic is proportional to zone CPU capacity, fall back to cluster-wide routing under many conditions, and never change placement. Nothing in-tree takes a measured service-to-service byte matrix and decides replica counts per zone or co-location under an availability budget. That is the optimizer gap.

### Cited Findings
- KEP-3015 (PreferSameZone / PreferSameNode traffic distribution): alpha v1.33, beta v1.34, **stable v1.35**. `PreferClose` was renamed to `PreferSameZone` and kept as an alias. — [KEP-3015](https://www.kubernetes.dev/resources/keps/3015/); [Kubernetes v1.35 release blog](https://kubernetes.io/blog/2025/12/17/kubernetes-v1-35-release)
- PreferSameNode is a preference: traffic does not fail if there are no local endpoints. PreferSameZone populates `hints.forZones` and PreferSameNode adds `hints.forNodes`. Secondary source. — [CloudKeeper on 1.35](https://www.cloudkeeper.com/insights/blog/kubernetes-135-understanding-prefersamenode-and-prefersamezone-traffic-distribution)
- Topology Aware Routing (Auto) allocates endpoints to zones "based on the allocatable CPU cores for nodes running in that zone". — [Kubernetes docs: Topology Aware Routing](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/)
- Verbatim limitations from the same docs: "This approach will not work well for Services that have a large proportion of traffic originating from a subset of zones. Instead this assumes that incoming traffic will be roughly proportional to the capacity of the Nodes in each zone." "This may not work well with autoscaling. For example, if a lot of traffic is originating from a single zone, only the endpoints allocated to that zone will be handling that traffic." The overload safeguard "is not based on real-time feedback. It is still possible for individual endpoints to become overloaded." — [Kubernetes docs](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/)
- Fallback safeguards from the docs: no hints if there are fewer endpoints than zones, if balance cannot be achieved, if any node lacks a zone label or allocatable CPU, if any endpoint lacks a hint, or if a zone has no hinted endpoint. The docs recommend at least 3 endpoints per zone. With fewer, there is "a high (≈50%) probability" of falling back to cluster-wide routing. The EndpointSlice controller ignores tolerations, unready nodes and control-plane nodes, and it cannot be combined with `internalTrafficPolicy: Local` on the same Service. — [Kubernetes docs](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/)
- Istio locality load balancing is enabled by default. Failover requires `OutlierDetection` in a DestinationRule (adding it "will automatically activate locality-aware failover"). It depends on region/zone node labels, and sub-zone is an Istio-specific label. — [Istio: Locality load balancing](https://istio.io/latest/docs/tasks/traffic-management/locality-load-balancing/)
- Istio ambient mode also supports `trafficDistribution`. — [Istio: Traffic Distribution (ambient)](https://istio.io/latest/docs/ambient/usage/traffic-distribution/)
- NGINX Ingress Controller supports topology-aware routing and accepts PreferSameZone/PreferSameNode on Kubernetes ≥1.34. — [NGINX docs](https://docs.nginx.com/nginx-ingress-controller/configuration/topology-aware-routing/)
- Placement-side tooling that exists today: scheduler-plugins NetworkOverhead (static declared dependencies plus zone weights) and toredash/automatic-zone-placement, a mutating webhook that injects node affinity so pods land in the zone of external resources they depend on. — [scheduler-plugins](https://scheduler-plugins.sigs.k8s.io/docs/plugins/networkaware); [GitHub toredash](https://github.com/toredash/automatic-zone-placement)

### Inferences
- The remaining gap has three parts:
  1. **Traffic-skew-aware zone replica allocation.** Choose per-zone replica counts for each Deployment from the measured source-zone traffic, not from CPU capacity. That makes PreferSameZone keep traffic local without overloading a zone. This is exactly where the docs admit the heuristic breaks.
  2. **Placement plus routing jointly.** Decide which tightly-coupled service pairs to co-locate per zone, subject to minimum-zone spread (topologySpreadConstraints) and N−1 zone-failure capacity.
  3. **An explicit $-vs-availability Pareto frontier**, priced per provider.
- Routing alone has a ceiling. With uniform replicas and skewed sources, PreferSameZone either overloads the local endpoints or the controller withholds hints. The researcher's two-zone experiment can demonstrate this failure mode empirically, which gives a nice motivating figure.
- Cilium was not researched in this pass. Cilium has its own service topology-awareness (it honors EndpointSlice hints in its kube-proxy replacement), but I did not verify any specifics, so it is not cited here.

### Gaps
- Cilium-specific topology-aware LB and the limitations of Linkerd's HAZL (High Availability Zonal Load balancing) were not verified in this session. I deliberately left them uncited.
- I did not confirm which managed services (EKS/GKE/AKS) ran 1.35 as of Nov 2026.

## Q4. Data availability: public call-graph / traffic-matrix datasets for estimating cross-zone bytes

### Takeaway
No major public microservice trace contains per-call **bytes** plus zone placement. The Alibaba 2021/2022 traces give call graphs, call rates and container-to-node mapping, but no payload sizes and no zone/cluster column. Cross-zone **bytes** must therefore come from the researcher's own collector or a benchmark testbed (DeathStarBench, Online Boutique) run under synthetic zone labels. Alibaba can only serve as a calls-count proxy, with assumed bytes per call. This is a real data gap, and it is also an opportunity: a measured, released per-pod-pair byte matrix with zones would itself be a contribution.

### Cited Findings
- Alibaba `cluster-trace-microservices-v2022` tables:
  - Node (timestamp, nodeid, cpu/mem util)
  - MSResource (msname, msinstanceid, nodeid, cpu/mem)
  - MSRTMCR (RT and call-rate pairs per RPC/MC/DB/MQ/HTTP type)
  - MSCallGraph (timestamp, traceid, service, rpc_id, um, uminstanceid, rpctype, interface, dm, dminstanceid, rt)

  **No payload/bytes field and no zone, region or cluster column.** Node placement can only be inferred by joining instance IDs to MSResource. — [alibaba/clusterdata v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)
- Scale: the 2021 release covers 12 hours and about 20M traces; the 2022 release covers 13 days and about 13B traces. — [Huye et al., ICPE 2024 (Tufts)](https://raja.cs.tufts.edu/assets/pdf/huye2024_paper.pdf)
- The 2022 traces contain inconsistencies (lower rate than 2021). Tools that follow Alibaba's specs strictly can silently produce incomplete call graphs, and negative/zero `rt` values occur. — [Huye et al., ICPE 2024](https://raja.cs.tufts.edu/assets/pdf/huye2024_paper.pdf); [Huye slides](https://raja.cs.tufts.edu/assets/pdf/huye2024_slides.pdf)
- "Complexity at Scale: A Quantitative Analysis of an Alibaba Microservice Deployment" (Winchester, Parisis, Xu; arXiv 2504.13141, preprint) analyses the 2022 ARMS data (14 days) for scale, heterogeneity and dynamicity. It notes that the earlier Luo et al. 2021 study covered 12 hours with a partial view. — [arXiv 2504.13141](https://arxiv.org/html/2504.13141v3)
- A derived Alibaba microservice time/call-rate/replica trace is on Zenodo/U. Twente. — [U. Twente dataset](https://research.utwente.nl/en/datasets/a-trace-of-microservice-time-call-rate-and-number-of-replicas/)
- "A Microservice Graph Generator with Production Characteristics" (arXiv 2412.19083, preprint) generates synthetic call graphs from production characteristics and could feed scale-up simulation. Snippet only. — [arXiv 2412.19083](https://arxiv.org/html/2412.19083v1)
- TraDE and NetMARKS evaluations use DeathStarBench-style apps (compose-post, read-user-timeline, read-home-timeline endpoints appear in the TraDE comparison), which makes DeathStarBench the de facto testbed for this line of work. — [arXiv 2411.05323](https://arxiv.org/pdf/2411.05323)

### Inferences
- A credible evaluation has three layers:
  1. The researcher's own measured RX/TX per pod (ground truth on a small cluster).
  2. DeathStarBench Social Network / Hotel Reservation or Online Boutique on a 2–3 zone cluster (kind or real cloud with zone labels), with traffic matrices from the collector or Istio byte counters.
  3. Trace-driven simulation on the Alibaba 2022 call graph, with call counts × an assumed or per-rpctype byte distribution and random or observed node→synthetic-zone assignment. This layer needs its assumptions stated loudly.
- Per-pod RX/TX alone does not give the **pairwise** matrix. The optimizer needs source→destination bytes, from conntrack/eBPF flow logs, Istio/Envoy metrics, Hubble, or VPC flow logs. If the current collector only has per-pod totals, a pairwise extension is a prerequisite.

### Gaps
- I did not verify whether DeathStarBench or other public benchmarks publish byte-level traffic matrices. I believe they do not, but this is unconfirmed.
- I did not check other traces (Meta/Uber/Google microservice RPC traces) for byte fields.

## Q5. Verdict: novelty, feasibility, likely evaluation, combine vs separate

### Takeaway
This direction is **less crowded in the specific framing, though not in the general mechanism**. "Minimize billed inter-AZ $ from a measured traffic matrix, subject to explicit zone-availability constraints, comparing placement against routing knobs (trafficDistribution, mesh locality)" has no direct academic precedent among the sources found, while network-aware scheduling itself is well covered. It is feasible for an independent researcher who already measures pod traffic and has a two-zone routing lab, provided pairwise flows are added. It should be a **separate paper** (or a clearly separated second contribution), because its objective, data and evaluation barely overlap with CPU rightsizing.

### Cited Findings
- Network-aware placement prior art optimizes latency/bandwidth (NetMARKS, Nautilus, Diktyo, TraDE). — [IEEE 9488670](https://ieeexplore.ieee.org/abstract/document/9488670); [TPDS Nautilus record](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_journals_2607876104); [IEEE 10111024](https://ieeexplore.ieee.org/document/10111024/references); [arXiv 2411.05323](https://arxiv.org/abs/2411.05323)
- Industry evidence that the cost is material and widespread: cross-AZ is about half of data-transfer spend and affects 98% of orgs. — [Datadog State of Cloud Costs 2024](https://www.datadoghq.com/state-of-cloud-costs/)
- Kubernetes routing features explicitly fail under skewed source-zone traffic and autoscaling, and are not real-time. — [Kubernetes docs](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/)
- Azure has zero inter-AZ fees since May 2024, so the dollar argument is AWS/GCP-specific. — [Azure Update](https://azure.microsoft.com/updates/update-on-interavailability-zone-data-transfer-pricing)

### Inferences
- **Novelty (moderate)**. The defensible contributions are:
  - (a) a provider-priced cost model for cross-zone bytes (asymmetric/bidirectional billing);
  - (b) a measurement study showing what fraction of pod-to-pod bytes crosses zones under default vs PreferSameZone vs mesh locality, and when the hint safeguards silently disable locality;
  - (c) a small optimizer (ILP or greedy) choosing per-zone replica counts and co-location under constraints such as "≥2 zones per workload" and "survive one zone loss with ≤X% overload";
  - (d) a $-vs-availability Pareto curve.

  Pure "traffic-aware scheduler" without (a), (b) or (d) would look incremental next to Diktyo/NetMARKS/TraDE.
- **Feasibility (good with caveats)**:
  - Kind/two-node labs can emulate zones but not real billing or cross-zone latency. A small real cloud run (e.g., EKS/GKE across 2–3 AZs for a few hours with DeathStarBench) would strengthen the dollar claims, and the cost is low.
  - Pairwise flow capture (Istio metrics, Cilium Hubble, or eBPF conntrack) is the main engineering add.
- **Likely evaluation**:
  - DeathStarBench Social Network + Online Boutique across 2–3 zones.
  - Baselines: default kube-proxy, topology-mode Auto, trafficDistribution PreferSameZone, Istio locality LB, Diktyo NetworkOverhead.
  - Metrics: cross-zone GB and $/day (provider-parameterized), p50/p99 latency, per-zone CPU overload, zone-failure recovery (kill a zone and measure error rate / capacity shortfall).
  - Scale-out: simulation on the Alibaba 2022 call graph with stated byte assumptions.
- **Venue fit (my judgment, unsourced)**: workshop or short-paper venues (e.g., IEEE CLOUD/IC2E short, ACM SoCC poster, HotCloud-style, CNSM) are realistic for a measurement-plus-heuristic paper. A full TPDS/TNSM-class paper would need the optimizer plus a real-cloud evaluation.
- **Combine or separate**:
  - The objectives (CPU $ vs network $) and data (CPU/memory time series vs pairwise byte matrix) differ.
  - They interact. Rightsizing changes replica counts and bin-packing, which changes zone spread and thus cross-zone bytes, and per-zone replica allocation changes per-replica CPU sizing.
  - A combined "joint compute+network cost" paper would be more novel but much harder to evaluate convincingly for one person.
  - Recommendation: keep the CPU rightsizing paper as is. Write this as a separate second paper, reusing the collector and lab. Optionally mention the interaction as future work in paper 1 and as a "rightsizing-aware zone allocation" extension in paper 2.
- **Risk**: the cloud pricing dependency (Azure already at $0). Hedge by also reporting latency benefit and treating $/GB as a parameter.

### Gaps
- I did not do an exhaustive search of 2025–2026 SoCC/Middleware/EuroSys/NSDI programs, so a closely matching recent paper cannot be excluded.
- No source quantifies how much availability (e.g., failover error rate) is actually lost under PreferSameZone during a zone failure. This would need to be measured, and it is a potential contribution.
- I could not confirm the exact capabilities of the researcher's collector for pairwise flows. The repo README mentions per-pod traffic and replica history, but not source→destination pairs.
