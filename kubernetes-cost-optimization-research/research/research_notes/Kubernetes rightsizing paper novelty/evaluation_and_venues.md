# Evaluation Methodology and Publication Venues for a Kubernetes Cost-Optimization Paper

Scope: (1) how systems reviewers expect Kubernetes/cloud resource-management work to be evaluated; (2) realistic venues and deadlines for an unaffiliated, Bangladesh-based first author. Current as of 2026-11-24. Deadlines are marked VERIFIED only when read on an official CFP page or the official EasyChair CFP. Everything else is marked "check CFP".

## Q1. What evaluation methodology do systems reviewers accept? (simulators, baselines, metrics, scale, common criticisms)

### Takeaway
No single standard autoscaler-evaluation methodology exists. The SPEC RG group says so directly, which means reviewers judge papers against de facto norms from Autopilot (slack and OOM/throttling versus user-set limits) and from the SPEC-endorsed elasticity metrics. A credible paper pairs trace-driven simulation, on a public trace with many workloads, with a real-cluster run. For the real-cluster part, use KWOK/SimKube to emulate the control plane at scale, plus a small real cluster for resize and autoscaler behaviour. Release artifacts and report repetitions or variance.

### Cited Findings
**Absence of a standard methodology and the SPEC guidance**
- The ICPE 2023 paper by Straesser, Eismann, von Kistowski, Bauer, and Kounev gives a practical guideline for getting meaningful, interpretable autoscaler results at reasonable overhead. It notes there is no widely used evaluation methodology in the literature. — [ICPE 2023 proceedings p31](https://research.spec.org/icpe_proceedings/2023/proceedings/p31.pdf) (search-snippet level; the PDF was too large to fetch in full)
- SPEC RG endorsed a set of elasticity metrics covering the timing, stability, and accuracy of scaling (under-/over-provisioning accuracy and timeshare, instability). The Bungee benchmarking framework is built on these metrics. — [Herbst dissertation](https://opus.bibliothek.uni-wuerzburg.de/files/16431/Herbst_Nikolas_Dissertation.pdf)
- Chamulteon (ICDCS 2019) evaluated with the SPEC-endorsed elasticity metrics plus user-perspective metrics, and defined an aggregate metric. The Chameleon journal version reports about 400 hours of aggregated experiment time. — [Chamulteon PDF](https://pure.tudelft.nl/ws/files/69004422/chamulteon_icdcs19.pdf); [Chameleon PDF](https://researchgate.net/profile/Andre-Bauer/publication/327658529_Chameleon_A_Hybrid_Proactive_Auto-Scaling_Mechanism_on_a_Level-Playing_Field/links/5bae2b28299bf13e60525bbe/Chameleon-A-Hybrid-Proactive-Auto-Scaling-Mechanism-on-a-Level-Playing-Field.pdf)
- SPEC RG published "Methodological Principles for Reproducible Performance Evaluation in Cloud Computing" (SPEC-RG-2019-03). It is the reference reviewers in the performance community (ICPE, TOMPECS) expect cloud experiments to follow: repeated runs, reported variability, a documented setup, and open data and code. — [SPEC RG 2019 report](https://research.spec.org/fileadmin/user_upload/documents/rg_cloud/endorsed_publications/SPEC_RG_2019_Methodological_Principles_for_Reproducible_Performance_Evaluation_in_Cloud_Computing.pdf) (I could not extract the PDF text, so the principle list is not quoted here. Read the PDF directly.)
- An experimental evaluation of autoscalers for workflows (Ilyushkin, Ali-Eldin, Herbst, Bauer et al., ACM TOMPECS) is an example of a multi-autoscaler, metric-driven comparison. — [Herbst/SPEC search result](https://repository.tudelft.nl/file/File_8e3f93ea-a7ff-4330-8bb7-41c68debcd24?preview=1)

**Autopilot as the de facto vertical-scaling reference (baseline and metrics)**
- Autopilot (Rzadca et al., EuroSys 2020) aims to reduce slack (limit minus usage) while limiting OOMs and CPU-throttling slowdowns. Autopiloted jobs had 23% slack versus 46% for manually managed jobs, and about 10x fewer jobs were severely affected by OOMs. Its recommenders are a moving-window/exponential-smoothing recommender and an ML meta-recommender that picks the best variant per job on historical data. — [Google Research](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/); [PDF mirror](https://homepages.dcc.ufmg.br/~cunha/teaching/20221/cloudcomp/readings/10-readings/rzadca20autopilot.pdf)

**Simulators and emulators**
- KWOK (Kubernetes WithOut Kubelet) emulates clusters "with low cost and high fidelity" and supports Cluster Autoscaler testing. — [KWOK docs](https://docsearch.algolia.com/mcp/docs/repo/kubernetes-sigs/kwok)
- SimKube (acrlabs) is a KWOK-based record-and-replay simulator for Kubernetes scheduling and autoscaling. Its tracer records pod create/delete events into a replayable trace. A 2023 review called it early-stage. — [The New Stack](https://thenewstack.io/simulate-kubernetes-cluster-behavior-with-simkube/?p=22728539); [ecosyste.ms](https://awesome.ecosyste.ms/projects/github.com%2Facrlabs%2Fsimkube)
- A 2026 arXiv Kubernetes scheduler-plugin paper used a trace-driven framework with KWOK virtual nodes, noting that KWOK faithfully emulates scheduling logic without running containers. It also says there is no public benchmark for Kubernetes scheduling or preemption policies, so the authors generated their own traces. — [arXiv 2608.06987](https://arxiv.org/pdf/2608.06987)

**Artifact badges (ACM)**
- ACM badges: **Artifacts Available** means the artifact is in a permanent public repository, with no functionality check. **Artifacts Evaluated – Functional** means the artifact is documented, consistent, complete, and exercisable, as audited by the AEC. **Artifacts Evaluated – Reusable** is a higher-quality, repurposable tier. **Results Reproduced** means the AEC obtained the main results independently on the same or a comparable setup. ACM swapped the meanings of "reproduced" and "replicated" in July 2020, so the older v1.0 page uses the opposite wording. Current policy is v1.1. — [EuroSys 2021 AE badges](https://sysartifacts.github.io/eurosys2021/badges); [SOSP 2023 badges](https://sysartifacts.github.io/sosp2023/badges); [ACM v1.0 (not current)](https://www.acm.org/publications/policies/artifact-review-badging/)
- At Middleware, artifact submission is voluntary for accepted papers, is vetted by a separate Artifact Availability committee, does not affect acceptance, and earns a badge printed on the paper. — [Middleware 2026 CFP](https://middleware-conf.github.io/2026/calls/call-for-research-papers)
- ICPE 2027 has a dedicated Artifact track. Its dates were not posted on the dates page. — [ICPE 2027 CfC](https://icpe2027.spec.org/call-for-contributions/); [ICPE 2027 dates](https://icpe2027.spec.org/important-dates/)

### Inferences
Inferences are my synthesis for this paper, not sourced facts.
- **Simulation layer.** Use a custom trace replayer (Python or Go) over public traces for the large-scale node-hour study. The candidates are Alibaba cluster-trace v2018/microservices, Google cluster-data 2019 (Borg), Azure VM/Functions traces, and the repo's own datasets (codef, kubewatch, microservice-demand). Validate the replayer against KWOK/SimKube for scheduling and packing fidelity. CloudSim Plus and Alibaba OpenSim are acceptable, but reviewers question their fidelity to Kubernetes scheduler, kubelet, and CA semantics, so KWOK-based emulation better supports a "Kubernetes-specific" claim.
- **Real-cluster layer.** Use a managed cloud cluster (EKS/GKE) with Cluster Autoscaler or Karpenter consolidation, running microservice benchmarks such as DeathStarBench, TrainTicket, or Online Boutique with replayed load. A kind/k3s-only evaluation cannot show node-hour savings, because kind has no real node provisioning, and reviewers will say "no real cluster." KWOK supplies scale. A small cloud run, a few hours on 3–10 nodes, supplies realism. In-place pod resize (InPlacePodVerticalScaling, beta in Kubernetes 1.33) behaviour must be measured on a real kubelet.
- **Baselines reviewers will expect:**
  - Static requests as set by users (as in the trace)
  - Static percentile rightsizing (p95/p99 over a window)
  - The Kubernetes VPA recommender (default histogram/decaying-percentile settings)
  - An Autopilot-style moving-window/exponential-smoothing recommender, reimplemented
  - HPA-only, where relevant
  - Karpenter consolidation or Cluster Autoscaler scale-down with static requests
  - An oracle or hindsight-optimal lower bound
  - Ablations: no cluster-awareness, no conformal margin, no drift detection
- **Metrics:**
  - Node-hours and cost, the primary objective
  - Slack and relative slack (Autopilot)
  - Shortfall: time or volume of usage above the request
  - CPU throttling (cgroup nr_throttled/throttled_time) and p95/p99 latency or SLO violations
  - Resize count and frequency, plus resize failure/deferral rate (actuation overhead)
  - Pod evictions or restarts
  - Conformal coverage versus target (empirical miscoverage)
  - SPEC elasticity accuracy and timeshare metrics
  - Recommender compute overhead
- **Scale.** Strong venues (SoCC, EuroSys, Middleware) typically see thousands of workloads or containers from public traces plus at least two microservice apps on a real cluster. Report CDFs across workloads, not only means. Run repeated runs (≥3–5) with confidence intervals, following SPEC RG principles.
- **Common criticisms to pre-empt:**
  - Synthetic or unrealistic workloads
  - Simulator not validated against a real cluster
  - Weak baselines, such as no VPA or no Autopilot-like recommender
  - Single-run results without variance
  - Missing actuation costs (resize latency, kubelet behaviour when resize is infeasible)
  - Ignoring memory
  - No artifact
  - Cost claims based on list prices without stating instance types
- **Artifacts.** Apply for at least Available and Functional badges where offered. For an unaffiliated author, a badge signals credibility at low cost. Use Zenodo DOIs for permanence.

### Gaps
- I could not extract the full text of the ICPE 2023 autoscaler-evaluation guideline (recommended repetitions and durations) or the list of SPEC RG 2019 principles. Both PDFs are linked; read them directly.
- I found no survey quantifying how many workloads Kubernetes rightsizing papers typically evaluate. The scale recommendations above are inference.
- I did not verify that kube-scheduler-simulator or Alibaba OpenSim are used in published autoscaling evaluations.
- I did not verify the exact Autopilot baselines or metric definitions beyond the headline slack and OOM results.

## Q2. Which venues fit, with 2026–2027 deadlines, acceptance rates, fees, double-blind policy, affiliation, and presentation requirements?

### Takeaway
The only verified conference deadline that is still open right now is **CCGrid 2027: full paper due Dec 1, 2026**. The abstract was due Nov 24, 2026, which is today. Its Track 2 covers autoscaling, and its Track 7 covers consolidation and autoscaling. The paper is probably not ready for it. ICPE 2027's research deadline has just passed (Nov 23, 2026). Its **Emerging Research track (Feb 1, 2027)** and **Data Challenge (Jan 31, 2027)** are still open, but ICPE is fully in person in Sweden. The **Middleware 2027 winter cycle** (likely December 2026) and **SoCC 2027** (likely around July 2027) need CFP checks. For a low-cost, no-travel route, use an arXiv preprint plus an open-access journal such as Journal of Cloud Computing (APC up to USD 1,890, waiver policy exists) or a subscription-route journal (FGCS, JSS, SPE, IEEE TCC), which typically has no fee.

### Cited Findings
**Conferences, verified dates**
- **CCGrid 2027** (27th IEEE/ACM CCGrid, Dallas–Fort Worth, May 24–27, 2027) — VERIFIED from the official EasyChair CFP:
  - Abstract due Nov 24, 2026; full paper due **Dec 1, 2026** (AoE); notification Feb 1, 2027; camera-ready Mar 16, 2027
  - 10 pages including references, IEEE template, up to 2 extra pages purchasable
  - **Double-blind**
  - Track 2 (Software Systems) covers resource management, scheduling, elasticity, autoscaling, and placement. Track 7 (Sustainable Computing) covers consolidation and autoscaling. Track 5 covers cost–performance and SLOs.
  - Proceedings go to IEEE Xplore.
  - A third-party aggregator (myhuiban) lists conflicting dates (Dec 8, 2026). Trust EasyChair.
  — [EasyChair CCGrid27 CFP](https://easychair.org/cfp/ccgrid27); [myhuiban](https://www.myhuiban.com/conference/342?lang=en-us)
- **ICPE 2027** (ACM/SPEC, Gothenburg, May 24–28, 2027) — VERIFIED from the official dates page:
  - Research track: abstract Nov 16, 2026, paper **Nov 23, 2026**. **Passed.**
  - Emerging Research track: paper **Feb 1, 2027**, notification Mar 5, 2027
  - Data Challenge: **Jan 31, 2027**
  - Posters/Demos: **Feb 8, 2027**
  - Camera-ready for all: Mar 12, 2027
  - Workshop proposals were due Nov 17, 2026, so the individual workshop CFPs are not yet posted.
  - "ICPE 2027 is fully in person." At least one author must present in person.
  — [ICPE 2027 dates](https://icpe2027.spec.org/important-dates/); [ICPE 2027 CfC](https://icpe2027.spec.org/call-for-contributions/); [SPEC news](https://www.spec.org/notes/2026/news260904/)
- **HotCloudPerf** (ICPE workshop):
  - The 2026 edition had papers due Jan 23, 2026. Formats were full papers (5 pages), short papers (3 pages), and talk-only.
  - Review is **single-blind**, in ACM format.
  - No 2027 CFP was found. Check [hotcloudperf.spec.org](https://hotcloudperf.spec.org) for 2027; it will likely be due in late January 2027.
  — [ICPE 2026 workshops](https://icpe2026.spec.org/workshops/)
- **ACM/IFIP Middleware** (2026 model; the 2027 CFP was not found, so check CFP):
  - Two cycles. Winter: abstract Dec 9, 2025 and paper Dec 12, 2025, with notification Mar 6, 2026. Summer: paper Jun 5, 2026, with notification Aug 28, 2026.
  - Doubly anonymous review, and violations cause desk rejection
  - 12 pages excluding references, ACM sigconf
  - Paper categories: Research, Experimentation & Deployment, and Big Ideas (6 pages)
  - Revision decisions are possible.
  - At least one author must attend to present.
  - Artifact evaluation is voluntary.
  - Middleware 2026 was held Nov 30–Dec 4, 2026 in Tarragona.
  — [Middleware 2026 CFP](https://middleware-conf.github.io/2026/calls/call-for-research-papers); [Middleware 2026](https://middleware-conf.github.io/2026)
- **EuroSys 2027** (Rabat, April 2027):
  - The fall deadline (about Sep 17/24, 2026) has passed. Aggregators conflict on the exact date.
  - Per BERI, the ACM OA APC for 2027 is $500 for ACM members and $750 for non-members, and one full registration is required per paper.
  - EuroSys 2028 deadlines are expected around May and Sep 2027. That is an estimate, so check the CFP.
  — [PaperPilot](https://www.getpaperpilot.com/deadlines/eurosys-2027.html); [BERI](https://www.beri.net/events/eurosys-2027); [SSLab deadlines](https://sslab.skku.edu/deadlines.html)
- **ACM SoCC 2026** (Singapore, Nov 2026):
  - Aggregators list the abstract on Jul 7 and the paper on Jul 14, 2026.
  - No official SoCC 2027 CFP was found. Check [acmsocc.org](https://acmsocc.org). It will likely be due around July 2027.
  — [PaperPilot SoCC 2026](https://www.getpaperpilot.com/deadlines/socc-2026.html); [myhuiban](https://www.myhuiban.com/conference/35?lang=en-us)
- **IEEE CLOUD** (part of IEEE SERVICES): the 2026 deadline was extended to Mar 22 / Apr 11, 2026. The 2027 CFP was not found, so check CFP. Historical research-track acceptance was 15–18% (2011–2017). — [IEEE SERVICES 2026 CLOUD CFP](https://services.conferences.computer.org/2026/cloud/cloud-call-for-papers/); [CLOUD 2018 about](https://conferences.computer.org/cloud/2018/about)
- **IEEE IC2E**: the 2026 edition was held Oct 13–16, 2026 in Santa Clara, with papers due Apr 24, 2026. The 2027 CFP was not found, so check CFP. — [IC2E 2026 CFP](https://conferences.computer.org/IC2E/2026/cfp-main.html)
- **IEEE Cloud Summit 2027** (Washington DC, from Jun 24, 2027): the Sessionize call closes Feb 28, 2027. It is a summit, not the CLOUD conference. — [Sessionize](https://sessionize.com/ieee-cloud-summit-2027)

**Acceptance rates found**
- SoCC 2013: 23 of 114 (about 20%). This is old; no recent official series was found. — [SoCC 2013](https://socc2013.cs.cornell.edu)
- IEEE CLOUD research track: 15–18% (2011–2017). — [CLOUD 2018 about](https://conferences.computer.org/cloud/2018/about)
- IEEE TCC: about 11% in its early years, per a 2014 editor email. This is historical only. — [hpc-announce 2014](https://lists.mcs.anl.gov/pipermail/hpc-announce/2014-March/001062.html)

**Journals**
- **Journal of Cloud Computing: Advances, Systems and Applications** (SpringerOpen, fully OA): APC up to USD 1,890 / EUR 1,490 / GBP 1,340, and a waiver policy exists. DOAJ does not give eligibility details, and I did not verify whether Bangladesh qualifies. — [DOAJ](https://www.doaj.org/toc/2192-113X)
- Wiley's automatic APC-waiver country list includes Bangladesh. That is relevant only for Wiley journals, such as **Software: Practice and Experience** and **Concurrency and Computation: Practice and Experience**, if published OA. — [Wiley waivers](https://authors.wiley.com/author-resources/Journal-Authors/open-access/article-publication-charges/waivers-and-discounts.html)
- **IEEE TCC**: the call for papers is on the IEEE Computer Society site. I did not verify the review model (single- or double-blind) or current acceptance rate. — [TCC CFP](https://www.computer.org/digital-library/journals/cc/cfp-ieee-transactions-cloud-computing)

### Inferences
These are my synthesis and not verified.
- **Affiliation.** None of the CFPs I read require a university affiliation. Double-blind venues (CCGrid, Middleware, EuroSys) remove affiliation entirely during review, which helps an independent author. List "Independent Researcher, Dhaka, Bangladesh" at camera-ready.
- **arXiv and double-blind.** arXiv first-time submitters in cs.DC may need an endorsement from an established author. Most systems double-blind venues allow arXiv preprints but forbid advertising them during review. Check each CFP's anonymity and preprint policy.
- **In-person risk.** ICPE (fully in person, Sweden), Middleware, EuroSys (Morocco), and CCGrid (USA) all require an author to present. Visa timelines for Bangladeshi passport holders (Schengen and the US often take months) and self-funded registration ($600–1,000+) plus travel are the main barriers. Ask about student/independent registration discounts, SIGOPS/SIGMETRICS travel grants, and visa-letter timing at acceptance. Journals avoid this entirely.
- **Fit ranking for this paper:**
  1. Middleware (Experimentation & Deployment category fits well; revision path)
  2. SoCC (best topical fit, strong prestige)
  3. ICPE (performance methodology fit, but the 2027 research deadline has passed)
  4. CCGrid (Tracks 2/7)
  5. IEEE CLOUD / IC2E
  6. Journals: FGCS, JSS, SPE, IEEE TCC, JoCC
  - EuroSys is reachable only with a very strong real-cluster evaluation.
  - IEEE Access is fast and OA but has low prestige with systems reviewers, and its APC is about USD 2,000. The fee is unverified.

### Gaps
- Not posted or not found:
  - SoCC 2027, Middleware 2027, IEEE CLOUD 2027, IC2E 2027, UCC 2026/27, CloudCom 2026/27, IEEE/IFIP NOMS 2027 and CNSM 2027 CFPs
  - A "Workshop on Container Technologies (WoC)" 2027 edition
  - CNCF-affiliated academic workshops
- Not verified:
  - Registration fees and virtual-presentation options for any 2027 conference
  - The APCs, OA options, and review model (single- or double-blind) of FGCS, JSS, IEEE TCC, IEEE Access, and SPE
  - Springer's JoCC waiver eligibility for Bangladesh
  - CORE rankings, which I did not fetch. Commonly cited ranks: SoCC A, EuroSys A, Middleware A, CCGrid A, ICPE A?/B. Check the [CORE portal](https://portal.core.edu.au/conf-ranks/).
  - Recent acceptance rates for SoCC, Middleware, ICPE, and CCGrid (no reliable source found)

## Q3. What staged publication plan is recommended?

### Takeaway
Post a complete arXiv preprint with a Zenodo artifact first, to establish priority. Use a lightweight workshop or emerging-track venue (ICPE Emerging Research Feb 1, 2027, or HotCloudPerf around Jan 2027) for early feedback, only if travel is feasible. Then target a full conference in the 2027 cycles (Middleware, SoCC around mid-2027, CCGrid 2028) or go straight to a journal if travel is not viable.

### Cited Findings
- ICPE 2027 Emerging Research paper deadline is Feb 1, 2027, with notification Mar 5, 2027. — [ICPE 2027 dates](https://icpe2027.spec.org/important-dates/)
- HotCloudPerf accepts 3–5 page papers and talk-only submissions, single-blind. The 2026 deadline was Jan 23. — [ICPE 2026 workshops](https://icpe2026.spec.org/workshops/)
- Middleware runs Winter (December) and Summer (June) cycles with revision outcomes. — [Middleware 2026 CFP](https://middleware-conf.github.io/2026/calls/call-for-research-papers)
- CCGrid 2027 full paper is due Dec 1, 2026. — [EasyChair](https://easychair.org/cfp/ccgrid27)

### Inferences
This is a proposed timeline.
- **Dec 2026–Jan 2027:** Finish the trace-driven simulator and KWOK validation. Post arXiv v1 (check endorsement) with code and data on GitHub plus a Zenodo DOI. Skip CCGrid's Dec 1 deadline unless the evaluation is already complete.
- **Late Jan–Feb 1, 2027:** Submit a short version to HotCloudPerf 2027 (check CFP) or ICPE Emerging Research. Do this only if in-person attendance in Gothenburg (May 24–28, 2027) is fundable and a Schengen visa is realistic. Otherwise skip it.
- **Feb–May 2027:** Run the real cloud cluster experiments (EKS/GKE with Karpenter/CA, in-place resize), add baselines and ablations, and prepare the artifact.
- **Jun 2027:** Middleware 2027 Summer cycle (check CFP) or SoCC 2027 (around July, check CFP). Fallback: EuroSys 2028 (around May or Sep 2027) or CCGrid 2028 (around Nov/Dec 2027).
- **Parallel or fallback, no travel:** submit an extended version to FGCS, JSS, or IEEE TCC (no APC under the subscription route, to be verified), or to JoCC (OA, request a waiver). Timeline is 4–9 months to decision (unverified).
- After acceptance, apply for artifact badges (Available plus Functional at minimum).

### Gaps
- I did not verify journal review turnaround times.
- I did not verify arXiv endorsement rules for cs.DC as of 2026.
- No information was found on travel grants specific to independent researchers from Bangladesh.
