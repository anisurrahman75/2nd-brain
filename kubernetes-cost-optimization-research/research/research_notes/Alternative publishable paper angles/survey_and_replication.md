# Survey/SoK and replication routes for a Kubernetes cost/resource-optimization paper

Research date: 2026-11-24. "Preprint" means arXiv-only, with no venue confirmed. Several publisher pages (ScienceDirect, PeerJ) returned HTTP 403, so details for those come from search snippets or aggregators and are marked as such.

## Q1. Existing surveys (2019–2026): coverage, cutoffs, gaps, and room for a 2027 survey/SoK

### Takeaway
Autoscaling surveys published in 2025–2026 are recent and cover the field broadly. Xu et al. (with Buyya) and Chen et al. (with Buyya, April 2026) are preprints, and Jeong and Jeong appeared in Computer Science Review in Nov 2025. None of them, based on their abstracts, centers on vertical scaling after in-place pod resize, cost-vs-performance metrics, or Karpenter-era node consolidation. A generic "autoscaling survey" therefore has little novelty left. A narrow SoK on "vertical rightsizing after in-place resize" or "how Kubernetes cost-optimization papers measure cost" still looks open.

### Cited Findings
- **Xu, Liao, Wen, Wu, Ye, Buyya, Xu, "Auto-scaling Approaches for Microservice Applications: A Survey and Taxonomy"** (later versions titled "...for Cloud-native Applications..."). Preprint: arXiv v1 posted 23 Jul 2025, v2 revised 9 Mar 2026, with no venue listed. It covers work published since 2018 and organizes it along five dimensions: infrastructure, architecture, scaling methods, optimization objectives, and behavior modeling. The abstract names "cost efficiency" as an objective. It does not mention vertical scaling, in-place resize, or LLMs. — [arXiv 2507.17128](https://arxiv.org/abs/2507.17128); [v2 HTML](https://arxiv.org/html/2507.17128v2)
- **Chen, Islam, Rodriguez Read, Buyya, "Adaptive Management of Microservices in Dynamic Computing Environments: A Taxonomy and Future Directions."** Preprint, 28 Apr 2026, 33 pages, in ACM-CSUR-style formatting (the venue is not confirmed). It synthesizes 84 system entries and 13 evaluation artifacts across autoscaling, placement, routing, isolation, and remediation. Its stated gaps are:
  - production dynamics are only partially modeled
  - "reported gains depend on evaluation fidelity"
  - future work should cover "reproducible dynamic evaluation" and safe learning-based control

  The abstract does not mention cost, Karpenter, in-place resize, or LLM agents. — [arXiv 2604.25222](https://arxiv.org/abs/2604.25222)
- **Jeong and Jeong, "Autoscaling techniques in cloud-native computing: A comprehensive survey,"** Computer Science Review, Nov 2025, DOI 10.1016/j.cosrev.2025.100791. It also covers cyberattacks that exploit autoscaling. Details come from an aggregator because ScienceDirect returned 403. — [Bohrium listing](https://www.bohrium.com/paper-details/autoscaling-techniques-in-cloud-native-computing-a-comprehensive-survey/1149956783519825921-2440); [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S157401372500067X)
- **Kumar, Verma, Buyya, "Predictive Autoscaling in Cloud-Native and Federated Cloud-Edge Computing Environments: A Taxonomy and Future Directions."** Preprint, 2026. — [arXiv 2606.07046](https://arxiv.org/pdf/2606.07046)
- **Other autoscaling surveys:**
  - Tran et al., "A Survey of Autoscaling in Kubernetes," 2022. — [ResearchGate](https://www.researchgate.net/publication/362145963_A_Survey_of_Autoscaling_in_Kubernetes)
  - Alharthi et al., "Auto-Scaling Techniques in Cloud Computing: Issues and Research Directions," Sensors, 2024. — [PMC](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11398277/)
  - "ML-Based Autoscaling for Elastic Cloud Applications: Taxonomy, Frameworks, and Evaluation," MDPI MCA, 2026. — [MDPI](https://www.mdpi.com/2297-8747/31/2/49)
- **Container orchestration surveys:**
  - Zhong, Xu, Rodriguez, Xu, Buyya, "Machine Learning-based Orchestration of Containers: A Taxonomy and Future Directions," 2021. The final venue was not verified in this session. — [arXiv 2106.12739](https://ar5iv.labs.arxiv.org/html/2106.12739)
  - Rodriguez and Buyya, "Container-based Cluster Orchestration Systems: A Taxonomy and Future Directions," 2018. — [arXiv 1807.06193](https://ar5iv.arxiv.org/html/1807.06193)
  - "Benefits, Challenges, and Research Topics: A Multi-vocal Literature Review of Kubernetes," 2022. — [arXiv 2211.07032](https://arxiv.org/pdf/2211.07032)
  - "A Survey on Task Scheduling in Carbon-Aware Container Orchestration." Preprint, 2025. — [arXiv 2508.05949](https://arxiv.org/pdf/2508.05949)
- **FinOps and cost reviews:**
  - PeerJ CS, "Bridging FinOps practice and machine learning research: a systematic review of cloud cost optimization." According to search snippets, it searched IEEE Xplore, Springer, and arXiv cs.DC and counted 17 studies under "workload optimization (DRL and rightsizing models)." It calls Nawrocki and Smendowski (2025), which covers 70+ articles, the most comprehensive recent survey. The full text was blocked (403), so the inclusion criteria are not verified. — [PeerJ cs-3964](https://peerj.com/articles/cs-3964/); [ResearchGate copy](https://www.researchgate.net/publication/407483096_Bridging_FinOps_practice_and_machine_learning_research_a_systematic_review_of_cloud_cost_optimization)
  - The search found no dedicated systematic review of Kubernetes rightsizing. — same search; see [FinOps Agent preprint arXiv 2510.25914](https://arxiv.org/html/2510.25914v1)
- **Platform changes that existing surveys predate or do not address:**
  - In-place pod resize was alpha in v1.27 and beta in v1.33, and became GA (stable) in Kubernetes 1.35 on 19 Dec 2025. — [Kubernetes blog v1.35](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga); [v1.33 beta blog](https://kubernetes.io/blog/2025/05/16/kubernetes-v1-33-in-place-pod-resize-beta/)
  - In v1.36 (Apr 2026), in-place vertical scaling for pod-level resources reached beta. The community's focus is VPA integration on the way to GA. — [Kubernetes blog v1.36](https://kubernetes.io/blog/2026/04/30/kubernetes-v1-36-inplace-pod-level-resources-beta/)
  - VPA's InPlaceOrRecreate mode tries an in-place update first and evicts the pod only if that fails. — [VPA AEP-4016](https://github.com/kubernetes/autoscaler/blob/master/vertical-pod-autoscaler/enhancements/4016-in-place-updates-support/README.md)
  - InPlaceOrRecreate is reportedly in beta. That claim comes from third-party coverage only. — [The New Stack](https://thenewstack.io/kubernetes-vpa-inplace-resize/)
  - Practitioners warn that in-place memory decreases can trigger OOM kills. These are blog sources. — [alikhil.dev](https://alikhil.dev/posts/in-place-pod-resize/)
- **Academic work using in-place vertical scaling:**
  - Sponge (inference serving with dynamic SLOs). Preprint, 2024. — [arXiv 2404.00704](https://arxiv.org/pdf/2404.00704)
  - "Towards Serverless Optimization with In-place Scaling." Preprint, 2023. — [arXiv 2311.09526](https://arxiv.org/pdf/2311.09526)
  - The search found no survey dedicated to vertical scaling or VPA after in-place resize.
- **Evaluation-methodology gap:** Straesser et al. (ICPE 2023) state that "there is no widely-used evaluation methodology" for autoscalers and that many papers evaluate "only on limited setups." — [ICPE 2023 proceedings p31](https://research.spec.org/icpe_proceedings/2023/proceedings/p31.pdf)

### Inferences
- Buyya's group alone has posted three overlapping autoscaling taxonomies in 2025–2026. A broad "autoscaling in Kubernetes" survey submitted in 2027 would likely draw "insufficient novelty over Xu et al. / Chen et al." reviews, especially for an author with no prior record.
- A more defensible SoK would be narrow and evidence-centric. One option is "Vertical rightsizing in Kubernetes after in-place resize (2018–2026)," covering VPA, Autopilot-style recommenders, predictive vertical scaling, in-place resize semantics, and OOM/throttling risk. Another is "How cost is measured in Kubernetes resource-optimization research," which would code each paper's cost model (requested vs. used vs. node-hours vs. $), its baselines, traces, and whether artifacts exist. The second is the SoK framing that best links to a replication study.
- LLM-agent FinOps and autoscaling work exists, for example the FinOps Agent preprint and the MAS-H2 multi-agent autoscaler preprint ([arXiv 2603.07607](https://arxiv.org/pdf/2603.07607)). It is too thin and too fast-moving to anchor a survey, but it could be one section.

### Gaps
- No venue was confirmed for Xu et al. 2025 or Chen et al. 2026. Both may be under review at CSUR, which would narrow the space further.
- Full texts were not read, so the claims about what the surveys omit (in-place resize, Karpenter, cost metrics) rest on their abstracts only.
- The Nawrocki and Smendowski 2025 survey was not located directly. The search found no Karpenter- or consolidation-specific academic survey, which suggests absence but does not prove it.

## Q2. SLR methodology expected and prospects for independent authors at CSUR, IEEE Access, JSS, JoCC, Computing, SPE

### Takeaway
Software-engineering and systems journals expect systematic reviews to follow Kitchenham-style SLR guidelines or PRISMA: a written protocol, search strings, inclusion and exclusion criteria, quality assessment, and a PRISMA flow diagram. The PeerJ FinOps review follows this pattern of named databases and category tallies. I could not verify acceptance rates or any policy on independent (unaffiliated) authors for these journals in this session.

### Cited Findings
- The recent PeerJ CS cloud-cost systematic review searched named databases (IEEE Xplore, Springer, arXiv cs.DC) and tallied studies by category. This is the template reviewers will compare against. — [PeerJ cs-3964](https://peerj.com/articles/cs-3964/) (from snippets)
- The Chen et al. 2026 preprint adds an "evaluation evidence" axis and a reproducibility checklist. This sets the bar for an SoK: it should code evaluation fidelity, not just catalog mechanisms. — [arXiv 2604.25222](https://arxiv.org/abs/2604.25222); search snippet on the reproducibility checklist in [arXiv 2604.25222 PDF](https://arxiv.org/pdf/2604.25222)

### Inferences
- These points are background knowledge, not verified in this session:
  - Kitchenham and Charters (2007) is the standard SLR guideline in software engineering. PRISMA 2020 is the general reporting standard.
  - JSS and IST reviewers typically expect one of the two, plus a replication package listing all screened papers.
  - CSUR is highly selective and favors senior, well-known authors. IEEE Access and Springer Computing are more accessible. Journal of Cloud Computing (Springer Open) charges an APC.
- For an independent author, the practical route is to pre-register or publish the protocol, post the dataset of coded papers on Zenodo, and post an arXiv preprint early. A narrow SoK in JSS, JoCC, or Computing is realistic. CSUR is a stretch.

### Gaps
- No verified data on acceptance rates, independent-author policies, or APCs for CSUR, IEEE Access, JSS, JoCC, Computing, or SPE. Each journal's author guidelines need checking directly.
- No open special issues on Kubernetes cost or autoscaling were verified.

## Q3. Do venues accept replication or negative results, and what replication targets exist?

### Takeaway
Yes. ICPE's Research Track explicitly accepts reproductions, both positive and negative, as "EERCS" papers. ACM REP lists "experience comparing published systems in a domain" as a topic. ReScience C publishes replications, including failed ones. On the replication side:
- FIRM has public code.
- Sinan has a third-party reproducibility complaint (unverified provenance).
- Reimplementations of Sinan and FIRM needed modifications to handle asynchronous events and queues.
- No dedicated replication or negative-result paper on Kubernetes autoscalers was found, which suggests a real gap.

### Cited Findings
- **ICPE 2027 Research Track** accepts "EERCS papers focusing on empirical evaluation, real-life experiences, reproductions, or case studies." It states: "Both positive and negative reproduction studies are welcome." The limit is 10 pages. Authors of accepted papers are strongly encouraged to submit to the Artifact Evaluation Track. — [ICPE 2027 Research Track](https://icpe2027.spec.org/tracks-and-submissions/research-paper-track/)
- **ACM REP 2026 CfP:**
  - Full papers are 10 pages and short papers 4 pages. Research, survey, vision, and experience papers are accepted.
  - Artifacts are mandatory for full papers with experiments.
  - Listed topics include "Experience comparing published systems in a domain."
  - Reproduction work must offer "new analysis, insights, or improvements" rather than a bare re-run. When full reproduction fails, documenting the experience is "equally valuable."
  - Review is double-blind. Publication is ACM Open, with an APC subsidy of $250 for members and $350 for non-members unless the author's institution is an ACM Open member.
  - — [ACM REP 2026 CfP](https://acm-rep.github.io/2026/cfp)
- **ReScience C** publishes independent replications of computational work using open-source code. It accepts negative results (failed replications) and runs open review on GitHub. — [ReScience C about](https://resciencec.theoj.org/about); [Wikipedia](https://en.wikipedia.org/wiki/ReScience_C)
- **Other 2026–2027 replication tracks** found: the IMC 2027 Replicability Track (Expression of Interest due 13 Jan 2027), EASE 2026 "Reproducibility and Negative Results," ICPC 2026 RENE, and ECIR 2027 reproducibility papers. — [IMC 2027 CfP](https://conferences.sigcomm.org/imc/2027/cfp/); [EASE 2026 track](https://conf.researchr.org/track/ease-2026/ease-2026-reproducibility-and-negative-results); [ICPC 2026 RENE](https://conf.researchr.org/track/icpc-2026/icpc-2026-replications-and-negative-results--rene-)
- **FIRM (OSDI 2020)** published its code at gitlab.engr.illinois.edu/DEPEND/firm. Whether the repository is still maintained was not checked. — [FIRM OSDI'20 PDF](https://www.usenix.org/system/files/osdi20-qiu.pdf)
- **Sinan (ASPLOS 2021)** has preprints on arXiv. — [arXiv 2105.13424](https://arxiv.org/pdf/2105.13424); [arXiv 2112.06254](https://arxiv.org/pdf/2112.06254)
  - A search snippet attached to a ResearchGate page says Sinan "could not be reproduced due to proprietary platform dependencies and unavailable model weights." The author of that statement is unidentified, so treat it as a lead only. — [ResearchGate Sinan](https://www.researchgate.net/publication/350949082_Sinan_ML-based_and_QoS-aware_resource_management_for_cloud_microservices)
- **"Analytically-Driven Resource Management for Cloud-Native Microservices"** (preprint, 2024) reimplemented Sinan and FIRM as baselines. Its authors had to modify both to handle asynchronous events and queues, because the originals were built "exclusively for RPCs." This is evidence that baseline reimplementation is non-trivial and that the original results are tied to their setups. — [arXiv 2401.02920](https://arxiv.org/html/2401.02920v1)
- **ScalerEval** (Xie et al., preprint, Apr 2025, 4 pages) is an open-source, one-click testbed for comparing microservice autoscalers, published as WHU-AISE/ScalerEval on GitHub. Its motivation is that manual evaluation "can make comparisons between auto-scalers inconsistent." The abstract reports no replication results. — [arXiv 2504.08308](https://arxiv.org/abs/2504.08308)
- **SPEC RG prior work on fair autoscaler comparison:**
  - Chameleon (IEEE TPDS 2018) benchmarked five state-of-the-art autoscalers on three clouds. — [Chameleon PDF](https://researchgate.net/profile/Andre-Bauer/publication/327658529_Chameleon_A_Hybrid_Proactive_Auto-Scaling_Mechanism_on_a_Level-Playing_Field/links/5bae2b28299bf13e60525bbe/Chameleon-A-Hybrid-Proactive-Auto-Scaling-Mechanism-on-a-Level-Playing-Field.pdf)
  - "Methodological Principles for Reproducible Performance Evaluation in Cloud Computing" (SPEC RG, 2019) proposes eight principles. — [SPEC RG PDF](https://research.spec.org/fileadmin/user_upload/documents/rg_cloud/endorsed_publications/SPEC_RG_2019_Methodological_Principles_for_Reproducible_Performance_Evaluation_in_Cloud_Computing.pdf)
  - Straesser et al. (ICPE 2023) give an autoscaler evaluation guideline. — [ICPE 2023 p31](https://research.spec.org/icpe_proceedings/2023/proceedings/p31.pdf)
- **Chen et al. 2026 preprint:** reported gains "depend on evaluation fidelity." The survey also treats evaluation realism and reproducibility as fragmented. — [arXiv 2604.25222](https://arxiv.org/abs/2604.25222)

### Inferences
- **Most tractable trace-driven replication targets** (code status not verified for every item here):
  - VPA's recommender, which is open source in kubernetes/autoscaler.
  - Google Autopilot's published recommender algorithms (moving-window and ML recommenders). There is no official code, so this would be a reimplementation from the paper, and the Google cluster traces are public.
  - Simple predictive vertical scalers.
- FIRM and Sinan require full microservice testbeds (DeathStarBench) and ML training. That is a heavy lift for one person, and Sinan has a reported weights or platform problem.
- A credible scope is a trace-driven, common-harness replication of rightsizing recommenders, for example: VPA, Autopilot moving-window and max, percentile baselines, and one or two published ML predictors. Run them on public traces (Google 2019, Alibaba) and ask: (a) do the claimed slack or savings reductions hold under a common cost metric, and (b) how sensitive are the results to the choice of metric, the trace, and the OOM/throttle penalty model? This fits ICPE EERCS ("reproductions... positive and negative") and ACM REP ("comparing published systems").
- I found no published replication or negative-result paper specifically on Kubernetes autoscalers or rightsizing. This supports novelty, though absence in search results is weak evidence.

### Gaps
- SHOWAR, AWARE, and PEMA code availability was not checked in this session. SIGMETRICS/POMACS replicability and EuroSys artifact-evaluation reproduction-rate statistics were also not found.
- The origin of the Sinan non-reproducibility statement was not traced.

## Q4. Verified deadlines

### Takeaway
ICPE 2027 Research and EERCS papers were due in Nov 2026, so that deadline has passed or is passing as of 24 Nov 2026. Remaining ICPE 2027 options are the Emerging Research track (1 Feb 2027) and the Data Challenge (31 Jan 2027). The ACM REP 2027 CfP has not been published. By analogy with 2026, expect a deadline around March 2027, but that is unverified. IMC 2027 Replicability EoI is due 13 Jan 2027.

### Cited Findings
- **ICPE 2027:** Gothenburg, Sweden, fully in person, 24–28 May 2027.
  - The important-dates page shows both original and revised dates for the Research and Industry tracks: abstracts Nov 9 → Nov 16, 2026; papers Nov 16 → Nov 23, 2026 (AoE).
  - Notification is 25 Jan 2027 and camera-ready 12 Mar 2027.
  - Emerging Research papers are due 1 Feb 2027. Data Challenge papers are due 31 Jan 2027. Posters and Demos are due 8 Feb 2027. Tutorials are due 1 Feb 2027.
  - No dates are listed yet for Artifact Evaluation.
  - — [ICPE 2027 important dates](https://icpe2027.spec.org/important-dates/); [ICPE 2027 home](https://icpe2027.spec.org/)
  - Aggregator dates conflict: WikiCFP says Nov 16/23, and conferences-computer.science says Nov 16. — [WikiCFP](http://www.wikicfp.com/cfp/servlet/event.showcfp?copyownerid=90704&eventid=203034); [conferences-computer.science](https://www.conferences-computer.science/icpe/2027/)
- **ACM REP 2026 timeline:** abstract due 17 Mar 2026 (extended from 10 Mar), paper due 24 Mar 2026 (extended from 17 Mar), notification 26 May, conference 20–22 Jul 2026. — [ACM REP 2026 CfP](https://acm-rep.github.io/2026/cfp)
  - ACM REP 2025's deadline was 7 Apr 2025, for a conference in Vancouver on 29 Jul 2025. — [myhuiban listing](https://www.myhuiban.com/conference/5463)
  - No 2027 page was found.
- **IMC 2027:** Replicability Track Expression of Interest due 13 Jan 2027. — [IMC 2027 CfP](https://conferences.sigcomm.org/imc/2027/cfp/)
- **ReScience C** takes rolling submissions (no deadline) through GitHub. — [ReScience C](https://resciencec.theoj.org/about)

### Inferences
- For a replication paper, ICPE 2028 EERCS (expect a ~Nov 2027 deadline) and ACM REP 2027 (expect ~Mar 2027) are the natural targets. ReScience C can take a single-system replication at any time.

### Gaps
- ACM REP 2027 dates and location are not published. ICPE 2027 Artifact Evaluation dates are unknown. No journal special-issue deadlines were verified.

## Q5. Verdict and recommended scope

### Takeaway
Both routes are viable and work well together, but their scopes need to be narrow. **Route 1 (survey/SoK):** a generic autoscaling survey is crowded. Recommend a narrow, evidence-coding SoK on how Kubernetes rightsizing and cost-optimization papers evaluate themselves, including vertical scaling after in-place resize. **Route 2 (replication):** recommend a trace-driven, common-harness replication of 4–6 rightsizing recommenders on public traces. Route 2 has the higher novelty: no Kubernetes rightsizing replication paper was found, and venues explicitly welcome negative reproductions.

### Cited Findings
- Crowding is shown by three 2025–2026 Buyya-group taxonomies plus Jeong and Jeong 2025. — [arXiv 2507.17128](https://arxiv.org/abs/2507.17128); [arXiv 2604.25222](https://arxiv.org/abs/2604.25222); [arXiv 2606.07046](https://arxiv.org/pdf/2606.07046); [Bohrium/CSR](https://www.bohrium.com/paper-details/autoscaling-techniques-in-cloud-native-computing-a-comprehensive-survey/1149956783519825921-2440)
- The evaluation-fidelity and reproducibility gap is explicitly named by recent surveys and by SPEC RG. — [arXiv 2604.25222](https://arxiv.org/abs/2604.25222); [ICPE 2023 p31](https://research.spec.org/icpe_proceedings/2023/proceedings/p31.pdf)
- Venue fit: ICPE EERCS ("positive and negative reproduction studies are welcome") and ACM REP ("experience comparing published systems"). — [ICPE 2027 Research Track](https://icpe2027.spec.org/tracks-and-submissions/research-paper-track/); [ACM REP 2026 CfP](https://acm-rep.github.io/2026/cfp)
- The in-place resize GA in Dec 2025 creates a natural date boundary for an SoK. — [Kubernetes blog v1.35](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga)

### Inferences
- **Recommended sequencing:**
  1. **Months 0–4:** run the SoK with a Kitchenham/PRISMA protocol over 2018–2026 and code every paper for:
     - cost metric
     - baselines
     - traces
     - SLO/OOM penalty
     - artifact availability

     Post it to arXiv, then submit to JSS, JoCC, or Computing. The coded table produces the replication candidate list.
  2. **In parallel, months 2–8:** build the common harness and run the replication.
  3. **Submission targets for the replication:** ACM REP 2027 (~Mar 2027, unverified) or ICPE 2028 EERCS (~Nov 2027). Release a reproducible package on Zenodo, and send single-method replications to ReScience C.
  4. **Reuse:** the harness and cost metric can become the main research paper's evaluation backbone.
- **Risks:**
  - Survey: a Buyya-group CSUR paper may appear first.
  - Replication: original authors' code or weights may be missing, which yields a "reimplementation from the paper" rather than a strict reproduction. Venues accept this, but it must be framed carefully.
  - Replication: trace-driven simulation cannot capture in-place resize latency or OOM behavior. Add a small kind/k3s validation to cover this.

### Gaps
- Effort estimates are my own judgment. The availability of a replicable codebase for each candidate autoscaler (SHOWAR, AWARE, PEMA, the Autopilot open reimplementations) needs a dedicated follow-up check.
