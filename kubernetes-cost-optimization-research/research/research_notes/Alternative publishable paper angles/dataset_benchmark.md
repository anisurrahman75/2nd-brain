# Dataset or benchmark paper for Kubernetes resource and cost telemetry (independent researcher)

Scope: whether a single researcher with a Go per-pod collector (CPU, memory working set, RX/TX bytes, requests/limits, workload identity) can publish a dataset or benchmark paper; what such a paper needs; which venues fit. Checked November 24, 2026. Preprints are marked **[preprint]**. Dates are quoted only where an official page was fetched. Search budget was limited (about 20 calls), so several items are listed as gaps.

## Q1. Which cloud dataset and benchmark papers were published 2019–2026, where, and what they contained

### Takeaway
Almost all well-known cloud trace releases come from hyperscalers (Google, Alibaba, Azure, Huawei). They are published as *characterization* papers at systems venues (SoCC, ATC, EuroSys, NSDI, OSDI), not as standalone dataset papers. Smaller, single-team datasets do get published, but mostly in short or companion formats (ICPE data artifacts and data challenges, Zenodo plus data journals). Recent ML-style cloud benchmarks such as CloudCons **[preprint]** reuse the hyperscaler traces instead of collecting new data. None of them is Kubernetes or container-level.

### Cited Findings
- **Azure Functions 2019**: "Serverless in the Wild", USENIX ATC 2020. The paper covers all function invocations across Azure between July 15 and July 28, 2019. The public release is a subset, binned per minute, so it "does not allow the precise reconstruction of interarrival times that are smaller than one minute" — [arXiv 2003.03423](https://arxiv.org/pdf/2003.03423); [AzurePublicDataset](https://www.github.com/Azure/AzurePublicDataset)
- **Alibaba microservices v2021** went with Luo et al., SoCC '21 (12 h, 1,300+ nodes, 90,000+ containers, 20M+ call graphs). **v2022** went with Luo et al., SoCC '22 (13 days, 470,000+ containers, ~2 TB) — [v2021 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2021); [v2022 README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022) (from earlier note `../Kubernetes rightsizing paper novelty/public_datasets.md`)
- **Google ClusterData2019** went with Tirmazi et al., EuroSys 2020 (8 cells, May 2019, ~2.4 TiB) — [google/cluster-data](https://github.com/google/cluster-data) (earlier note)
- **Huawei Cloud FaaS** traces went with SoCC 2023 and EuroSys 2025 (Private 2023: 200 functions, 141 days; 2025: 31 days, 5 regions, 85B requests) — [sir-lab/data-release](https://github.com/sir-lab/data-release) (earlier note)
- **Azure Pod 2026** (AKS, 7 days, 85,570,448 pod records, requests/limits only) went with "Unipool", ATC 2026 — [AzurePodDataset2026.md](https://github.com/Azure/AzurePublicDataset/blob/master/AzurePodDataset2026.md) (earlier note)
- **Alibaba GPU traces** went with NSDI'22, ATC'23, NSDI'25, OSDI'26 and ATC'26 — [alibaba/clusterdata](https://github.com/alibaba/clusterdata) (earlier note)
- **CloudCons** **[preprint]**, arXiv 2606.13513 (June 11, 2026). The fetched arXiv page names no venue, so the "KDD 2026" attribution in the brief could **not** be verified. It is a forecast-then-optimize benchmark for consolidation that reuses Huawei2025 (174 series, ~3.35M points, 31 days), Azure2019 (10,800 series, ~104.5M points), Borg2019-d (414 series) and Borg2019-e (618 series). It aggregates to 5 min, 30 min and 1 h, and drops traces under 7 days. It evaluates statistical models (AutoARIMA/ETS/Theta), deep models (DLinear, PatchTST, DeepAR, TFT) and foundation models (Moirai 2, Chronos 2, TimesFM 2.5, Sundial, TOTO, and others), paired with FFD/BFD/ACO/Gurobi packing. Metrics: MASE, CRPS, utilization, PAR, violation rate/severity, PICP/MPIW/Winkler. Code is at github.com/dmwyd/CloudCons. Its stated gap is that prior benchmarks (BOOM, CloudOps, Toner et al.) score forecast accuracy, not downstream decisions. It does **not** cover Kubernetes or container-level data, and uses CPU demand only — [arXiv 2606.13513](https://arxiv.org/html/2606.13513)
- **Mozilla performance dataset**: "A Dataset of Performance Measurements and Alerts from Mozilla (Data Artifact)", ICPE Companion '25. It has 5,655 time series and 17,989 expert-validated alerts (May 2023–May 2024) with bug annotations, and is on Zenodo (10.5281/zenodo.14642238). This is an example of a non-hyperscaler-scale dataset paper accepted at a performance venue, as a companion or data-artifact paper. It was then reused as an ICPE 2026 Data Challenge dataset — [arXiv 2503.16332](https://arxiv.org/pdf/2503.16332); [ICPE 2026 Data Challenge](https://icpe2026.spec.org/tracks-and-submissions/data-challenge-track)
- **ICPE 2026 Data Challenge datasets** were Mozilla (ICPE'25), Alibaba DLRM GPU serving (NSDI'25), Snowflake "Shaved Ice" hourly VM demand (ICPE'25) and Azure TUNA (EuroSys'25). All were "derived from prior academic/industry research" — [ICPE 2026 Data Challenge](https://icpe2026.spec.org/tracks-and-submissions/data-challenge-track)
- **RCAEval** (benchmark-generated microservice telemetry): 735 failure cases on Online Boutique, Sock Shop and Train Ticket. It is a precedent for a lab-generated microservice dataset with a benchmark framing — [arXiv 2412.17015](https://arxiv.org/html/2412.17015v1) **[preprint at time of check]** (earlier note)

### Inferences
- The publishable pattern for lab or small datasets is "dataset plus clear research use plus baseline results", not "a trace on its own". The Mozilla paper and CloudCons both pair data with tasks.
- No surveyed dataset or benchmark paper offers container-level Kubernetes telemetry with requests, usage, bytes and placement together. The gap identified in the earlier note still holds.

### Gaps
- The venue for CloudCons could not be confirmed (no KDD listing found).
- NeurIPS D&B papers on cloud workloads, GIFT-Eval, TraceBench and Huawei VM trace papers were not checked individually because of the search budget.
- I did not verify a SIGMETRICS or IMC "dataset track" paper about cloud traces.

## Q2. Would a smaller but richer lab dataset (60–90 days, benchmark apps, replayed real diurnal load) be accepted? What do reviewers say about synthetic or lab data?

### Takeaway
It is plausible but not assured. The value has to come from field *co-presence* (requests + usage + bytes + placement + zone + call graph + resize events, over 60–90 days in real units), not from scale or realism. Expect the main objection to be "lab data, not production". The autoscaling literature also cuts the other way: offline static traces are themselves seen as weak for autoscaler evaluation. That argues for shipping a *replayable harness* alongside the recorded data.

### Cited Findings
- ScalerEval **[preprint]** states that offline static datasets are "hardly convincing" for evaluating auto-scalers. It also says building infrastructure is tedious, manual operation is error-prone, and microservice runtime state drifts across runs. Its own load is a 20-minute Wikipedia-pageviews shape (March 16, 2015, capped at 740 users) driven by Locust — [arXiv 2504.08308](https://arxiv.org/html/2504.08308v1)
- Dashtbani & Tahvildari **[preprint]** argue that existing microservice benchmarks "often overlook foundational aspects", which makes realistic auto-scaling evaluation hard. They validated on Sock Shop — [arXiv 2510.02585](https://arxiv.org/pdf/2510.02585)
- SLO-Scaler **[preprint]** drives DeathStarBench Social Network with the Alibaba 2022 trace. This shows the community already accepts "benchmark app + replayed production trace" as an evaluation setup — [arXiv 2608.18390](https://arxiv.org/pdf/2608.18390)
- NeurIPS 2026 E&D requires submissions to "clearly articulate the evaluative role their contribution plays: what claims it supports, under what assumptions, and what limitations apply", and says new benchmarks are welcome "when scientifically justified" — [NeurIPS 2026 E&D CFP](https://neurips.cc/Conferences/2026/CallForEvaluationsDatasets)
- CloudCons drops traces under 7 days and evaluates at 5 min to 1 h granularity, so 60–90 days at sub-minute resolution would exceed what current forecasting benchmarks use — [arXiv 2606.13513](https://arxiv.org/html/2606.13513)

### Inferences
- What makes the proposed dataset defensible: (a) real units (cores, bytes) where every production trace is normalized (Google NCU, Alibaba 0–100); (b) ≥37 days per container (no public per-container Kubernetes trace has this); (c) request/limit changes and resize events alongside usage; (d) per-pod RX/TX bytes with zone labels (no public trace has zone-labeled bytes); (e) ground-truth load input, because the replayed trace is known, which production traces cannot offer.
- The weak points reviewers will raise: workload diversity (3 apps), whether replayed load stands in for real user behavior, single-cluster hardware, and "anyone could rerun this". Mitigations: several load sources (Wikipedia pageviews, Azure Functions 2019 invocations, Alibaba v2022 MCR shapes), documented calibration against production statistics (for example, request-size distribution versus Azure Pod 2026, utilization CDFs versus Google 2019), and a released harness so others can regenerate the data.
- Framing it as a "trace + harness" benchmark answers the ScalerEval-style criticism of static traces.

### Gaps
- No direct reviewer quotes about lab or synthetic cloud datasets were found (OpenReview reviews were not searched).

## Q3. Does a standard Kubernetes rightsizing or autoscaling benchmark exist, and what is missing?

### Takeaway
Horizontal-scaling testbeds exist (Theodolite, ScalerEval, TeaStore-based setups). No widely adopted benchmark covers **vertical** rightsizing on Kubernetes (requests, VPA or in-place resize) with cost metrics (node-hours, request slack, cross-zone bytes) and fixed, replayable long-horizon load. ScalerEval explicitly leaves vertical scalers to future work.

### Cited Findings
- Theodolite: a Kubernetes-operator scalability benchmarking framework, listed by SPEC RG. It is applied to TeaStore with an SLO of WebUI p95 ≤ 200 ms and measures *horizontal scalability* — [SPEC RG tool page](https://research.spec.org/tools/overview/theodolite); [Henning et al., GI](https://dl.gi.de/items/477ebf76-7462-4d77-9774-d3965e7ec919/full)
- TeaStore has been used to test single- and multi-tier auto-scalers and ships with its own auto-scaler — [Theodolite/TeaStore paper](https://dl.gi.de/items/477ebf76-7462-4d77-9774-d3965e7ec919/full)
- ScalerEval **[preprint]**: Online Boutique and Sock Shop. It reimplements HPA, PBScaler and Showar, collects Prometheus/Istio/container CPU+memory, and scores SLA violation rate, success rate and total CPU/memory. Vertical scaling is "future work", and it does not mention requests or rightsizing — [arXiv 2504.08308](https://arxiv.org/html/2504.08308v1)
- Dashtbani & Tahvildari **[preprint]** compare threshold, control-theoretic, learning-based, black-box and dependency-aware autoscalers on benchmark microservices — [arXiv 2510.02585](https://arxiv.org/pdf/2510.02585)
- CloudCons **[preprint]** is the closest "decision-quality" benchmark, but it does VM or task consolidation on CPU-only traces, not per-container requests — [arXiv 2606.13513](https://arxiv.org/html/2606.13513)

### Inferences
- What is missing, and what the benchmark could own:
  1. Vertical/request rightsizing tasks. Inputs are history of usage plus requests. The output is a request schedule. Scoring is node-hours (bin-packing) plus OOM/throttle/SLO violations.
  2. Joint horizontal and vertical evaluation under the same replayed load.
  3. Cost metrics beyond CPU: memory working set, cross-zone egress bytes.
  4. Long horizons (weeks) so weekly and monthly planners can be tested. ScalerEval uses 20 min.
  5. Two modes: offline (trace replay over a recorded dataset, cheap and deterministic) and online (live harness on kind/k3s/cloud, realistic).
- Baselines to include: Kubernetes VPA recommender, HPA, percentile rules (p95/p99 plus margin), Autopilot-style moving-window, and one or two forecasting models (for example, a foundation TS model, mirroring CloudCons).

### Gaps
- I could not confirm whether SPEC RG Cloud has a dedicated autoscaler benchmark beyond Theodolite (search found none).
- Commercial or open-source VPA benchmark suites (for example, from the Kubernetes SIG Autoscaling) were not checked.

## Q4. Venues: requirements, deadlines, costs

### Takeaway
The realistic near-term targets are the **ICPE 2027 Data Challenge** (Jan 31, 2027; it requires using *listed* datasets, so it suits a later reuse, not the first release), **ICPE 2027 Emerging Research** (Feb 1, 2027) or Posters/Demos (Feb 8, 2027), and a data journal (Data in Brief has a low APC; Scientific Data has a higher one). **NeurIPS E&D** is the high-bar option, but its next deadline is ~May 2027 (2026 was May 4/6) and it needs Croissant metadata and an ML evaluation framing. **IMC** has no dataset track, only a community-contribution award. **SoCC** has no dataset track and needs a systems contribution.

### Cited Findings
- **ICPE 2027** (Gothenburg, May 24–28, 2027, fully in person, with at least one author presenting): research abstract Nov 16, 2026 and paper Nov 23, 2026 (extended from Nov 9/16, so effectively passed); Data Challenge paper **Jan 31, 2027** (notification Mar 1); Emerging Research **Feb 1, 2027**; Posters/Demos **Feb 8, 2027**; camera-ready Mar 12, 2027. The Artifact Evaluation track covers "software, data, benchmarks, traces" with no dates listed — [ICPE 2027 important dates](https://icpe2027.spec.org/important-dates/); [ICPE 2027 call](https://icpe2027.spec.org/call-for-contributions/); [SPEC news](https://www.spec.org/notes/2026/news260904/)
- ICPE Data Challenge format (2026 edition): 4 pages + 1 reference page, double-blind, and participants "must choose one or more datasets from a predefined list derived from prior academic/industry research". The page does not say how datasets are nominated — [ICPE 2026 DC](https://icpe2026.spec.org/tracks-and-submissions/data-challenge-track)
- **NeurIPS 2026 E&D track** (renamed from D&B): abstract May 4, 2026, full paper May 6, 2026, notification Sep 24, 2026. Datasets must be hosted and accessible to reviewers at submission "without a personal request to the PI" (non-compliance means desk reject). Preferred hosts are Dataverse, Kaggle, Hugging Face and OpenML. **Croissant** metadata with RAI fields is mandatory. A sample is required if the data is over 4 GB. Review is double-blind by default (single-blind is allowed if the data cannot be anonymized). Code is required at submission for benchmark suites. All data must be public by camera-ready — [NeurIPS 2026 E&D CFP](https://neurips.cc/Conferences/2026/CallForEvaluationsDatasets); [NeurIPS blog](https://blog.neurips.cc/2026/03/23/introducing-the-evaluations-datasets-track-at-neurips-2026/)
- **IMC 2026**: no dataset track. A community contribution award covers a "new dataset, source code distribution, open platform". Full papers are 13 pages and short papers 6, plus references. 2026 cycles were Nov 20, 2025 and Apr 29, 2026 — [IMC 2026 CFP](https://conferences.sigcomm.org/imc/2026/cfp)
- **SoCC 2026**: aggregators list abstract Jul 7 and paper Jul 14, 2026 (unofficial, and they conflict). No dataset-specific track was found — [PaperPilot](https://www.getpaperpilot.com/deadlines/socc-2026.html); [myhuiban](https://www.myhuiban.com/conference/35?lang=en-us)
- **KDD 2027 Datasets & Benchmarks**: an official date was not found. Aggregators say cycle 1 was ~Jul 26, 2026 and cycle 2 is expected ~Feb 2027 (projection, **unverified**) — [OpenCurious](https://www.opencurious.com/ai-conference-deadlines/kdd-2027)
- **Scientific Data** (Nature): fully OA, APC mandatory. DOAJ lists a maximum of 2,690 USD / 2,390 EUR (undated listing), with a waiver policy — [DOAJ](https://doaj.org/toc/fd960f780f8e4915ad2f172bee3f4d1d); [Scientific Data about](https://www.nature.com/sdata/about)
- **Data in Brief** (Elsevier): APC figures conflict. DOAJ lists up to 530 USD, OpenAlex and EPFL (2022) list 700 USD, and Cirad lists 850 USD. A waiver policy exists — [DOAJ](https://doaj.org/toc/57bade9c54a7467cafffdca2f5b7b99b); [OpenAlex](https://openalex.org/sources/s2481029507); [Cirad](https://ou-publier.cirad.fr/en/node/5060)

### Inferences
- Suggested sequence: (1) release on Zenodo with a DOI and a Croissant file now. (2) Submit to ICPE 2027 Emerging Research (Feb 1) or a Poster/Demo (Feb 8) describing the dataset and harness. (3) Submit a full dataset+benchmark paper to NeurIPS 2027 E&D (expected ~May 2027, unverified) or a Data in Brief / Scientific Data descriptor. (4) Pitch the dataset for a future ICPE Data Challenge list.
- The ICPE Data Challenge is attractive for *using* existing datasets (for example, Snowflake "Shaved Ice" for demand forecasting), but it is not a channel for a first release.
- ICPE in-person attendance in Sweden is a real cost for an independent researcher (registration and travel; fees not checked).

### Gaps
- The 2027 Data Challenge dataset list and the NeurIPS 2027 E&D dates are not yet published or were not found.
- I did not check IEEE DataPort hosting costs, the SIGMETRICS dataset policy, the official Scientific Data and Data in Brief APC pages, or ICPE registration fees.

## Q5. Verdict: feasibility, novelty and recommended design

### Takeaway
It is feasible and novel *if* it is framed as a "Kubernetes rightsizing dataset + benchmark harness" whose contribution is field co-presence in real units over ≥60 days. It is not feasible as a "production trace" competitor to Google or Alibaba. The best-fit first venues are ICPE 2027 Emerging Research or Posters (Feb 2027) and a data journal. NeurIPS E&D 2027 is the stretch target and needs an ML-evaluation angle such as forecast-then-pack decision quality, in the style of CloudCons.

### Cited Findings
- No public trace combines per-container requests, usage, node placement and request rate/bytes. Only Google 2019 spans ~30 days per container, in normalized units — earlier note `../Kubernetes rightsizing paper novelty/public_datasets.md`
- Existing autoscaler testbeds are horizontal-only and short-horizon (ScalerEval: 20 min load; vertical is future work) — [arXiv 2504.08308](https://arxiv.org/html/2504.08308v1)
- Decision-quality benchmarking is a current, accepted framing (CloudCons) but has not been applied to containers — [arXiv 2606.13513](https://arxiv.org/html/2606.13513)

### Inferences
Recommended design (KubeRight-style; the name is illustrative):
- **Data (recorded):** 60–90 days, 10–30 s cadence. Per pod: CPU usage (cores), memory working set and RSS, CPU throttling, OOM events, RX/TX bytes, requests/limits over time, resize/VPA events, restarts, owner workload, node, node allocatable, zone, and instance type/price. Per edge: service-to-service call rate and bytes (from Istio or eBPF) with source and destination zone. Load input: the exact replayed load file.
- **Apps:** Online Boutique, DeathStarBench (social network), TrainTicket (64 services) and optionally TeaStore, spread across at least 2 zones.
- **Load:** several public diurnal sources, each documented: Wikipedia pageviews, Azure Functions 2019 per-minute invocations, Alibaba v2022 MCR shapes. Include weekly seasonality and incident and deployment events.
- **Tasks:** (T1) request forecasting at weekly and monthly horizons; (T2) request planning scored by node-hours plus OOM/throttle/SLO violations (forecast-then-pack); (T3) traffic-normalized efficiency (CPU per request/byte); (T4) zone-aware placement scored on cross-zone bytes.
- **Baselines:** VPA recommender, HPA, percentile+margin, Autopilot-style windows, statistical and foundation TS models.
- **Release:** Zenodo DOI plus Hugging Face mirror, CC-BY 4.0, Croissant+RAI metadata, datasheet, collector source (Go), Helm-based harness for online replay, and a ≤4 GB sample.
- **Threats to state up front:** lab hardware, limited app diversity, replayed rather than organic users. Calibrate against Google 2019 and Azure Pod 2026 distributions.

### Gaps
- No evidence was gathered on acceptance rates for lab-generated datasets at NeurIPS E&D or data journals.
- Whether hyperscaler-adjacent competitors (for example, a 2026–2027 Alibaba or Azure Kubernetes trace with usage) are forthcoming is unknown.
