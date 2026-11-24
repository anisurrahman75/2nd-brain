# Anatomy of accepted resource-management / autoscaling / rightsizing / consolidation papers (2019–2026), and a template for "cluster-aware time-varying CPU request planning for Kubernetes"

Scope note: Research done 2026-11-24 with a limited tool budget (about 17 search and fetch calls). Only details I actually read are reported below. Where I saw only an abstract or landing page, I say so. Several papers named in the brief (Resource Central SOSP 2017, SHOWAR full text, Sinan numbers, Kubernetes-specific Middleware papers from 2022–2026) were checked only at abstract level or not found. They are listed under Gaps rather than filled in from memory.

## Q1. Representative accepted papers: framing, contribution type, evaluation, headline numbers, affiliation

### Takeaway
The highest-impact rightsizing and overcommit papers (Autopilot, Google overcommit, Coach) are industry-led. They pair a large production characterization with a trace-driven simulator and, where possible, a production or single-server deployment. Academic-only accepted papers (FIRM, SHOWAR, Cilantro, Sinan, rKube) instead build a real prototype on a small or modest cluster (tens to about 1,000 CPUs) running benchmark microservices, and often replay public traces as load. The Google overcommit paper is the most useful model for an outsider: its core method (peak oracle, predictors, a violation-rate vs. savings tradeoff) runs entirely on the public Google 2019 trace through an open-source simulator.

### Cited Findings

**Autopilot (EuroSys 2020, Google)**
- Problem: reduce slack (limit minus actual usage) while minimizing OOM kills and CPU throttling. It does both horizontal scaling (task count) and vertical scaling (per-task CPU and memory limits), using ML on historical job data plus finely-tuned heuristics — [Google Research](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/)
- Headline numbers: Autopiloted jobs have 23% slack vs. 46% for manually managed jobs. OOM-impacted jobs fall by 10x. Autopiloted jobs were over 48% of fleet-wide resource usage — [Google Research](https://research.google/pubs/pub49174/); [PDF copy](https://homepages.dcc.ufmg.br/~cunha/teaching/20221/cloudcomp/readings/10-readings/rzadca20autopilot.pdf)
- Contribution type: production system and deployment report. All authors are Google (Rzadca et al.) — [dblp](https://dblp.org/rec/conf/eurosys/RzadcaFSZBKNSWH20)

**Take it to the Limit: Peak Prediction-driven Resource Overcommitment (EuroSys 2021, UMass Amherst + Google)**
- Framing: a "first principles approach". It asks, "assuming complete knowledge of each task's future resource usage, what is the safest overcommit policy that yields the highest utilization?" (the "peak oracle"), then builds practical predictors that mimic the oracle — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Evaluation: simulates policies on the "recently-released Google cluster trace" (the 2019 Borg trace; the paper filters to top-level tasks with `alloc collection id is 0`, a 2019-trace field). The best policy is deployed to about 12,000 production machines and yields a 10–16% gain in usable CPU capacity over no overcommitment — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf); [Google Research](https://research.google/pubs/take-it-to-the-limit-peak-prediction-driven-resource-overcommitment-in-datacenters/)
- Metrics: savings ratio, violation rate (the count of intervals where predicted peak < oracle peak, normalized), and violation severity. The authors validate the proxy by showing machines with a higher violation rate have higher p99 CPU scheduling latency (correlation 0.42 raw, 0.95 bucketed) across 5 cells — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Baselines: borg-default (a static fraction of limits), an RC-like percentile predictor (after Resource Central), N-sigma, and a max-of-predictors policy. Sensitivity sweeps cover n, warm-up period, and history length — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Artifact: the simulator is publicly released under an open-source license at github.com/googleinterns/cluster-resource-forecast — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Lead author is from academia (UMass), with Google co-authors. Production deployment was possible only through Google — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)

**Coach (ASPLOS 2025, Microsoft Azure-led, with UIUC, UCLA and UW co-authors)**
- Motivation study: two weeks (May 2024) of traces covering more than 1M VMs from 10 clusters in 7 Azure regions, sampled every 5 minutes. VMs lasting over 1 day are about 28% of VMs but about 96% of core-hours. Average stranding is about 8% CPU, 18% memory, 29% network and 54% SSD. Most VMs average under 50% CPU. Peaks are complementary across the day and stable across days. Packing by 6×4-hour windows saves about 20% CPU and 15% memory vs. about 8% with a single 24-hour window — [arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)
- Contribution: a system (CoachVM with guaranteed and oversubscribed portions, a time-window scheduler that colocates complementary VMs, contention monitoring and mitigation) plus the characterization — [arXiv](https://arxiv.org/html/2501.11179v2); [MSR](https://www.microsoft.com/en-us/research/publication/coach-exploiting-temporal-patterns-for-all-resource-oversubscription-in-cloud-platforms/)
- Evaluation: 9 workloads on one production server (160 cores, 512 GB). Scale results come from a simulator running the production scheduler code on production traces. Baselines are None, Single (a static per-VM rate), Coach, and Aggressive Coach (P50 predictions) — [arXiv](https://arxiv.org/html/2501.11179v2)
- Headline numbers: up to about 26% more VMs hosted. Worst-case tail-latency degradation is about 10% (vs. up to 2.35× under full oversubscription). Contention is about 1% CPU and memory violations are under 1%. Scheduling takes under 1 ms per VM — [arXiv](https://arxiv.org/html/2501.11179v2)
- Section structure: 1 Intro; 2 Opportunity (allocated, stranded, underutilized); 3 Design (overview, CoachVM, time windows, contention mitigation, production considerations, implementation); 4 Evaluation (setup, VM performance, scheduling, mitigation, overheads); 5 Related; 6 Conclusion — [arXiv](https://arxiv.org/html/2501.11179v2)
- Relevance: Coach is the closest published analogue to "complementarity-aware, time-windowed joint planning". It is VM-level and needs production data, so a Kubernetes paper must differentiate clearly from it.

**FIRM (OSDI 2020, UIUC, academic-only)**
- Problem: microservice resource contention causes SLO violations. Contribution: an ML framework (online telemetry → detect the SLO-violating microservice → identify the contended low-level resource → reprovision). Evaluated on 4 microservice benchmarks. Results: up to 16x fewer SLO violations, up to 62% lower total requested CPU limit, and up to 11x lower tail latency — [USENIX OSDI'20](https://www.usenix.org/conference/osdi20/presentation/qiu)

**SHOWAR (SoCC 2021, Penn State, academic-only)**
- Covers horizontal and vertical autoscaling of microservices on Kubernetes. Vertical sizing uses the empirical variance of historical usage. Horizontal scaling uses control theory plus kernel-level metrics, and the system is dependency-aware. It improves resource allocation by up to 22% on average vs. state-of-the-art autoscalers and schedulers (abstract only; I did not read the full text) — [PSU portal](https://pure.psu.edu/en/publications/showar-right-sizing-and-efficient-scheduling-of-microservices/); [NSF PAR](https://par.nsf.gov/servlets/purl/10400291)
- A later paper criticizes SHOWAR for requiring "extensive tracing from the CPU scheduler" — [arXiv 2506.05693 (search snippet)](https://arxiv.org/pdf/2506.05693)

**Cilantro (OSDI 2023, UC Berkeley + UW-Madison, academic-only)**
- Problem: allocators optimize fairness or proxy metrics (CPU utilization) rather than real performance. Contribution: online learning of the resource→performance map with confidence bounds (uncertainty-aware policies) and pluggable objectives — [USENIX OSDI'23](https://www.usenix.org/conference/osdi23/presentation/bhardwaj)
- Evaluation: a 1,000-CPU cluster with 20 jobs, comparing 3 Cilantro policies against 9 baselines on 3 objectives; plus 160 CPUs and 19 microservices against 3 baselines. Results: 1.2–3.7x better user utilities, and P99 latency at 0.57x of the next-best baseline — [USENIX OSDI'23](https://www.usenix.org/conference/osdi23/presentation/bhardwaj)

**Sinan (ASPLOS 2021, Cornell, academic-only)**
- An ML-driven, QoS-aware per-tier allocator for microservices. Evaluated on local clusters and large Google Compute Engine deployments with social network and hotel reservation apps. Claims it "always meets QoS" while keeping utilization high and is explainable. The abstract gives no numbers — [arXiv 2105.13424](https://arxiv.org/abs/2105.13424); [ASPLOS PDF](https://www.csl.cornell.edu/~delimitrou/papers/2021.asplos.sinan.pdf)
- Note: renting public-cloud VMs (GCE) to build a "large-scale" testbed is an accepted substitute for a production cluster — [arXiv](https://arxiv.org/abs/2105.13424)

**rKube (SoCC 2021, George Mason University, academic-only)**
- A Kubernetes and Linux CPU-allocation prototype evaluated with benchmarks and Alibaba datacenter traces (from search snippet; full text not read) — [GMU PDF](https://cs.gmu.edu/~yuecheng/docs/socc21-rkube.pdf)

**Borg: the Next Generation (EuroSys 2020, Google): a characterization-only paper**
- Analyzes the new trace of 8 Borg clusters for May 2019 and compares it longitudinally with the 2011 trace. Measurement and characterization is an accepted contribution type at EuroSys — [Google Research](https://research.google/pubs/borg-the-next-generation/)

**In-place resize measurement work (Kubernetes-feature measurement studies)**
- "An Experimental Evaluation of VPA and In-Place Resource Resizing in Kubernetes under Dynamic Workloads" (Bouasker, Ait Aba, Brahmi; IP Paris portal; venue and year not confirmed) wires VPA recommendations into in-place resize with an ns-3 traffic-driven workload. It reports that eviction-free in-place scaling gives more stable resource and power behavior than traditional VPA — [IP Paris portal](https://researchportal.ip-paris.fr/en/publications/an-experimental-evaluation-of-vpa-and-in-place-resource-resizing-/)
- "Towards Serverless Optimization with In-place Scaling" (arXiv, Nov 2023) evaluates the alpha feature (K8s 1.27) and integrates it into Knative — [arXiv 2311.09526](https://arxiv.org/pdf/2311.09526)
- Feature status: in-place pod resize was alpha in v1.27, beta in v1.33, and GA in v1.35 (Dec 2025). VPA `InPlaceOrRecreate` is beta. Pod-level in-place resize is beta in v1.36 (Apr 2026) — [K8s blog 1.35](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga); [K8s blog 1.36](https://kubernetes.io/blog/2026/04/30/kubernetes-v1-36-inplace-pod-level-resources-beta/); [K8s blog 1.33](https://kubernetes.io/blog/2025/05/16/Kubernetes-v1-33-in-place-pod-resize-beta/)

### Inferences
- Two templates recur. (a) Industry: production characterization → design → trace simulator at scale plus a small real deployment. (b) Academia: a benchmark-driven prototype on a modest real cluster (DeathStarBench-style microservices, 100–1,000 CPUs) with many baselines and SLO metrics.
- The overcommit paper shows that an oracle-relative formulation ("how close to the clairvoyant optimum, at what violation rate") lets reviewers judge a policy without production access. That maps directly onto "node-hours vs. shortfall budget, relative to a clairvoyant joint planner".
- Coach is the main prior work to cite and differentiate from. Points of difference: container and request level rather than VM; in-place resize rather than VM placement; a conformal shortfall guarantee rather than percentile predictions; a cluster-wide joint plan.
- With in-place resize GA since v1.35, a paper that is the first to quantify it at cluster scale has a timely "new feature" hook. The existing measurement papers I found are small and single-workload.

### Gaps
- Resource Central (SOSP 2017): not fetched in this session, so its details are not reported. It is relevant as the "RC-like" percentile baseline used in the EuroSys'21 paper.
- SHOWAR, Sinan and rKube: full-text evaluation setup (cluster size, baselines) not verified.
- I did not find, in this budget, a 2022–2026 Middleware, SoCC or CCGrid Kubernetes rightsizing paper whose details I could verify. A search for academic trace-driven Kubernetes CPU request rightsizing papers at these venues returned nothing confirmed.
- Coach's 26% headline vs. its per-policy percentages do not obviously reconcile, per the fetch summary. Check the full paper before quoting.

## Q2. Which contribution types succeed for outsiders (trace-only, Kubernetes-feature measurement, artifact)?

### Takeaway
Pure characterization papers are accepted at top venues mainly when the trace is new and exclusive (Borg 2019, Coach's Azure data), which outsiders lack. For outsiders, the viable paths are: (1) a policy or algorithm paper evaluated through an open, reproducible trace simulator on public traces, framed against a clairvoyant oracle, plus a real-cluster prototype; (2) a measurement study of a new Kubernetes feature (in-place resize GA) for workshops or ICPE/CLOUD-tier venues; (3) a prototype on rented cloud VMs (the Sinan pattern).

### Cited Findings
- The EuroSys'21 overcommit paper's simulation half uses only the public Google trace, and the simulator is open source. Production deployment was a bonus that required Google co-authors — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Characterization-only papers at EuroSys are by trace owners (Google's "Borg: the Next Generation") — [Google Research](https://research.google/pubs/borg-the-next-generation/)
- Academic-only accepted systems papers build real prototypes on owned or rented clusters: Cilantro uses 1,000 CPUs; Sinan uses local clusters plus GCE; FIRM uses 4 benchmarks — [OSDI'23](https://www.usenix.org/conference/osdi23/presentation/bhardwaj); [Sinan arXiv](https://arxiv.org/abs/2105.13424); [OSDI'20](https://www.usenix.org/conference/osdi20/presentation/qiu)
- rKube (SoCC'21, academic) combined a Kubernetes prototype with Alibaba trace replay — [GMU PDF](https://cs.gmu.edu/~yuecheng/docs/socc21-rkube.pdf)
- Feature-measurement studies of Kubernetes in-place resize exist, but the ones I found are modest (single controller, ns-3 workload; a Knative integration) — [IP Paris](https://researchportal.ip-paris.fr/en/publications/an-experimental-evaluation-of-vpa-and-in-place-resource-resizing-/); [arXiv 2311.09526](https://arxiv.org/pdf/2311.09526)
- Workshop venue: HotCloudPerf (with ICPE, SPEC RG + ACM). Full papers are 5 pages plus 1 page for references and appendices; short papers are 3 pages plus 1. The 2026 edition (9th) was held May 5, 2026 in Florence with paper deadlines in late January 2026. Short papers got publication-fee waivers in 2026 — [HotCloudPerf site](https://hotcloudperf.spec.org); [ICPE 2026 workshops](https://icpe2026.spec.org/workshops/)
- ATC short papers "should not just contain an interesting idea without any implementation and evaluation" but are judged with smaller evaluation breadth — [ATC review guideline synthesis](https://jianxiapyh.github.io/files/useful_guides/HOWTO-review-guideline)

### Inferences
- For a solo researcher, the strongest submission combines three things. (a) A public-trace motivation study (Google 2019 Borg plus Alibaba) that quantifies the complementarity and node-hour opportunity. (b) An open-source simulator with a clairvoyant joint-plan oracle (the EuroSys'21 methodology). (c) A small real Kubernetes testbed (kind or k3s, or rented cloud VMs) showing that in-place resize actually realizes the planned requests, with measured resize latency, throttling, and p99 latency. Item (c) answers the "is it real?" question raised by Levin and Redell's guidance (see Q3).
- An open artifact (simulator plus controller) is a differentiator. The EuroSys'21 paper explicitly advertised its open-source simulator.

### Gaps
- No acceptance statistics found for trace-only vs. prototype papers. I found no list of accepted trace-only academic papers at SoCC, Middleware or CCGrid in this budget.
- HotCloudPerf 2027 CFP not yet found (as of 2026-11-24). WoC and HotOS 2027 CFPs not checked.

## Q3. Common rejection reasons (reviewer guidelines, writing guides)

### Takeaway
The recurring reasons are: no concisely stateable new idea or insufficient difference from prior work; an unimplemented or unrealistic system; untested assumptions; missing alternatives and justification of design choices; weak comparison with related work; and unfinished work. For autoscaling papers specifically, these map to weak baselines, proxy metrics not tied to real QoS, and simulation-only claims.

### Cited Findings
- Levin and Redell, SOSP-9 PC (1983). The criteria were posed as questions: "Are the ideas in the paper new?"; "Can you state the new idea concisely?"; "Is the work described significantly different from existing related work?"; "Are comparisons with previous work clear and explicit?"; "What exactly is the problem being solved?"; "Does the paper describe something that has actually been implemented?"; "What have you learned from the work?"; "How generally applicable are these lessons?"; "What were the alternatives considered…and why were the choices made the way they were?"; "What are the assumptions on which the work is based?"; "How sensitive is the work to perturbations of these assumptions?"; "Is the paper finished?" — [SOSP advice text](https://uist.acm.org/uist2002/files/SOSPadvice.txt)
- The most common failing among real-system papers was "an absence of new ideas". The acceptance rate was about 1 in 5. OSDI '25 author requirements recommend this essay — [search summary of Levin & Redell](https://www.usenix.org/legacy/event/samples/submit/advice.html); [OSDI'25 requirements](https://www.usenix.org/node/300951)
- ATC reviewing: merit is judged on whether a paper would "stimulate discussion and excite people to attend". Reviewers must cite prior work if they claim lack of novelty. The target acceptance rate is about 20%. Papers with no accept rating after Round 1 are rejected — [ATC guideline synthesis](https://jianxiapyh.github.io/files/useful_guides/HOWTO-review-guideline)
- Roscoe (2007) recommends that reviewers start by stating the paper's claimed contributions and then what they think the contributions actually are. A gap between the two is a common source of negative reviews — [Roscoe review-writing notes, as indexed](https://www.sigcommedu.web.illinois.edu/advice/review-writing.pdf)
- Domain-specific critique pattern: a later paper faults SHOWAR for needing "extensive tracing from the CPU scheduler", i.e., deployability and overhead are attacked — [arXiv 2506.05693 snippet](https://arxiv.org/pdf/2506.05693)
- EuroSys'21 preempted the proxy-metric objection by empirically correlating its violation-rate metric with p99 CPU scheduling latency — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)

### Inferences
- Rejection risks specific to the planned paper:
  - "Incremental over VPA / Autopilot / Coach". Fix: one crisp sentence on the new idea, namely joint cluster-level planning with a node-hour objective under a statistical shortfall budget, applied without restarts.
  - "Shortfall is a proxy". Fix: correlate shortfall with throttling and p99 on a real testbed, as EuroSys'21 did.
  - "Simulation only". Fix: a real in-place-resize prototype.
  - "Weak baselines". Fix: compare against VPA, a percentile/RC-like per-workload planner, N-sigma, Autopilot-style moving-window recommenders, a Coach-like time-window packing, and a clairvoyant oracle.
  - "Untested assumptions". Fix: sensitivity analysis (window length, budget, trace, cluster size, resize latency), as Levin and Redell ask for.
  - "Too many contributions". Conformal margins plus drift detection plus joint planning can look like a bag of tricks. Fix: an ablation that shows each component's marginal value.

### Gaps
- No public HotCRP reviews of autoscaling papers were found. Roscoe's full text and the "how to write a systems paper" blog posts by PC members were not fetched in full.

## Q4. Story structure and size of a persuasive motivating characterization

### Takeaway
Accepted papers follow a set sequence: an opportunity or characterization section with a few sharp numbers, then an insight, then a design, then an evaluation. The motivating data is persuasive when it (a) quantifies the waste at scale, (b) shows the specific structure the design exploits (complementary, stable temporal patterns), and (c) shows a naive version of the idea already captures part of the gain while a better version captures more.

### Cited Findings
- Coach §2 "Opportunity" covers allocated, stranded and underutilized resources at scale (1M+ VMs, 10 clusters). It then shows the exploitable structure (peaks are complementary and stable day to day) and a quick packing estimate (6×4h windows ≈ 20% CPU saving vs. ≈ 8% for 24h) before the design — [arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)
- EuroSys'21 starts from a clairvoyant "peak oracle" baseline, quantifies the oracle's headroom, then devises predictors that approach it — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Autopilot motivates with a slack gap (46% manual vs. 23% automated) — [Google Research](https://research.google/pubs/pub49174/)
- Public Google 2019 trace: 8 Borg clusters, May 2019 — [Google Research](https://research.google/pubs/borg-the-next-generation/). Alibaba 2018: about 4,000 machines over 8 days of CPU and memory utilization (search snippet) — [arXiv 1808.02919](https://arxiv.org/pdf/1808.02919.pdf)

### Inferences
- For this paper, the motivation section should report at least 3 headline numbers computed on public traces:
  - Request–usage slack in node-hours (Autopilot-style).
  - Additional node-hours recoverable by clairvoyant joint time-varying requests vs. per-workload peak or percentile requests. This is the "complementarity" number, in the form "X% of node-hours are recoverable…".
  - How much of the clairvoyant gain a realistic predictor plus a calibrated margin captures, at a given shortfall budget.
- Show that the structure exists across multiple traces (Google 2019 across all 8 cells, plus Alibaba) so it does not look like a cherry-picked cell.
- An opportunity of about 10–20% resembles accepted headline magnitudes (Google overcommit 10–16% capacity; Coach about 26% more VMs; SHOWAR up to 22%). These are reference points, not thresholds.

### Gaps
- No source states a minimum opportunity size that reviewers find persuasive. The magnitudes above are only comparisons.
- I did not compute or find a published "node-hours recoverable by complementarity" number for Kubernetes or the Google 2019 trace specifically.

## Q5. Concrete template: full conference vs. workshop version of this paper

### Takeaway
Full paper: an opportunity study on public traces, an oracle-relative problem formulation, a planner design with conformal margins and drift detection, an open simulator plus a real Kubernetes in-place-resize prototype, and strong baselines, ablations and sensitivity analysis. Workshop paper (HotCloudPerf: 5 pages + 1, or a 3 + 1 short paper): the opportunity study plus one simulator result plus a small in-place-resize feasibility measurement, framed as "early results / vision".

### Cited Findings
- Workshop page limits: HotCloudPerf full papers are 5 pages + 1 for references and appendices; short papers are 3 + 1 — [HotCloudPerf](https://hotcloudperf.spec.org)
- ATC short papers need implementation and evaluation, of smaller breadth — [ATC guideline synthesis](https://jianxiapyh.github.io/files/useful_guides/HOWTO-review-guideline)
- Model section order (Coach): Intro → Opportunity → Design (incl. production considerations, implementation) → Evaluation (setup, performance, scheduling, mitigation, overheads) → Related → Conclusion — [arXiv](https://arxiv.org/html/2501.11179v2)
- Model evaluation metrics (EuroSys'21): savings, violation rate, violation severity; per-machine CDFs plus cell-level aggregates; parameter sweeps — [EuroSys'21 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- In-place resize is GA in K8s v1.35, so it is a stable substrate to build on — [K8s blog](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga)

### Inferences (proposed template)

**Full conference paper (SoCC, Middleware, EuroSys, ATC; 12 pages)**
1. Intro. Name the waste in Kubernetes requests; state the one-sentence idea (joint, time-varying, cluster-aware request plans that minimize node-hours under a shortfall budget, applied by in-place resize); list contributions; give headline numbers.
2. Background and Opportunity (about 1.5 pages).
   - Fig. 1: CDF of request/usage slack across workloads (Google 2019 and Alibaba).
   - Fig. 2: node-hours under static requests, per-workload percentile, per-workload time-varying, and clairvoyant joint time-varying requests. This yields "X% recoverable".
   - Fig. 3: complementarity and stability of diurnal patterns (cross-correlation; day-over-day stability).
   - Fig. 4: drift examples showing efficiency (CPU per unit traffic) changes that break static recommenders.
3. Problem formulation: an optimization over time windows; the shortfall budget defined precisely; the clairvoyant oracle as an upper bound (EuroSys'21 style).
4. Design: forecaster → adaptive conformal margins (coverage under non-stationarity) → joint packing and planner → traffic-normalized drift detector → actuation via in-place resize, with a fallback for failed or deferred resizes. Include "production considerations" (resize latency, kubelet behavior, interaction with HPA and the scheduler).
5. Implementation: controller lines of code, simulator (open source), Kubernetes version.
6. Evaluation.
   - (a) Trace-driven at scale: Google 2019 (all cells) and Alibaba. Metrics: node-hours, savings vs. oracle, shortfall rate and severity, and CDFs per workload.
   - (b) Baselines: static requests, VPA-like percentile, RC-like, N-sigma, Autopilot-style, a Coach-like time-window packer, per-workload conformal, and the oracle.
   - (c) Real testbed: a Kubernetes cluster (cloud VMs) with microservice benchmarks and trace-replayed load. Measure resize latency, throttling, p99, and whether simulated shortfall correlates with real QoS.
   - (d) Ablations: no conformal, no drift, no joint planning.
   - (e) Sensitivity: budget, window length, forecast horizon.
   - (f) Overheads: planner runtime vs. cluster size.
7. Discussion and limitations: memory, multi-resource, trust in public traces.
8. Related work: autoscaling (Autopilot, VPA, SHOWAR, FIRM, Sinan, Cilantro), overcommit (Resource Central, Google'21, Coach), conformal prediction for systems.
9. Conclusion, plus an artifact link.

**Workshop paper (HotCloudPerf or similar; 3–5 pages + 1)**
- Intro, opportunity study (Figs. 1–2 on one public trace), a sketch of the planner, one trace-driven result vs. 2–3 baselines and the oracle, and a single-node or small-cluster in-place-resize feasibility measurement (resize latency, no restarts, throttling during resize). End with open questions. A negative or measurement result about in-place resize behavior alone fits the 3-page short format.

**Checklist (for reviewers' likely questions)**
- [ ] A one-paragraph new idea that is distinct from VPA, Autopilot and Coach.
- [ ] Opportunity numbers on at least 2 public traces, with the oracle upper bound.
- [ ] The shortfall metric validated against real QoS on a testbed.
- [ ] At least 5 baselines, including a strong per-workload predictor and a time-window packer.
- [ ] Ablation of each component (conformal, drift, joint).
- [ ] Sensitivity to the assumptions (Levin and Redell's "perturbations of these assumptions").
- [ ] A real implementation using GA in-place resize, with overheads measured.
- [ ] An open-source simulator and controller artifact.
- [ ] Explicit limitations (no production deployment; trace fidelity).

### Gaps
- Exact page limits and CFP dates for SoCC 2027, Middleware 2027, EuroSys 2027 and ATC 2027 were not checked in this session.
- No verified evidence on how reviewers weigh rented-cloud testbeds vs. production deployment, beyond the Sinan/GCE precedent.
