# Prior work: traffic-normalized efficiency drift (A) and conformal safety margins (B) for Kubernetes rightsizing

Search date: 2026-11-24. Searches covered arXiv, IEEE, ACM, company engineering blogs and general web search, with about 17 tool calls. Items marked **[preprint]** are arXiv-only as far as I could verify. Items marked **[from prior knowledge, not re-fetched]** are canonical references that I did not open in this session. Check their bibliographic details before submission.

## (A1) Resource-per-request / service-demand estimation, and does anyone use it to drive vertical rightsizing or reset history after a release?

### Takeaway
Normalizing CPU by traffic is well established. Queueing-model service-demand estimation and industry capacity models at Uber, Meta and Google all do it. The closest prior work is **Humas** (arXiv 2406.15769). It computes CPU-per-request ("RUE"), detects upgrade-induced "pattern drift" with a statistical test, and retrains on post-drift data only. Humas mainly drives **horizontal** container-count scaling, though. I found no paper that uses traffic-normalized efficiency drift to reset or reweight the **history of a vertical (request/limit) recommender** such as VPA or Autopilot. Component A is therefore **incremental but defensible**. Humas must be cited prominently and differentiated from.

### Cited Findings
- **Humas** **[preprint; an IEEE version appears to exist, venue unconfirmed]**: Qin Hua, Dingyu Yang, Shiyou Qian, Jian Cao, Guangtao Xue, Minglu Li, "Humas: A Heterogeneity- and Upgrade-aware Microservice Auto-scaling Framework in Large-scale Data Centers," arXiv:2406.15769, 22 Jun 2024, doi:10.48550/arXiv.2406.15769 — [arXiv](https://arxiv.org/abs/2406.15769). An IEEE Xplore record exists at document 10770190 — [IEEE](https://ieeexplore.ieee.org/abstract/document/10770190/). The fetch was blocked (HTTP 418), so the journal or conference name and the DOI are not verified.
  - Humas defines RUE as the ratio of CPU usage to workload: "RUE signifies the average resource consumption per request in microservices." It models usage against workload with generalized random forests ("ensemble of local linear models"). Capacity comes from the predicted maximum workload, a target utilization U*, and a safety margin ψ — [arXiv HTML](https://arxiv.org/html/2406.15769)
  - It detects upgrade-induced "pattern drift" with least-squares density-difference (LSDD), using a sliding window, a hypothesis test and a permutation test. After a drift it will "employ all the data collected after the drift to re-train the resource usage model." The paper does not explicitly describe reweighting pre-drift data — [arXiv HTML](https://arxiv.org/html/2406.15769)
  - Scaling is mainly horizontal ("initiation or termination of containers", Δn = n′ − n). Per-container CPU quota is normalized across heterogeneous machine types (r^j = RED^j × r^std) — [arXiv HTML](https://arxiv.org/html/2406.15769)
  - The evaluation used 50 real microservices and more than 11,000 containers, with data from "a prominent streaming video corporation" (company unnamed). It reports about 30.4% better resource efficiency and 48.0% better performance stability than state-of-the-art approaches — [arXiv](https://arxiv.org/abs/2406.15769)
- **Service-demand estimation survey**: S. Spinner, G. Casale, F. Brosig, S. Kounev, "Evaluating approaches to resource demand estimation," *Performance Evaluation* 92:51–71, 2015 (Elsevier). It classifies estimation approaches and experimentally compares seven of them, varying window size, number of workload classes and collinearity — [Imperial Spiral](https://spiral.imperial.ac.uk/entities/publication/47deb39e-4647-4fc8-b622-442cc571c038)
- **LIBRA**: Raza et al., "LIBRA: An Economical Hybrid Approach for Cloud Applications with Strict SLAs," arXiv:2104.05491; NSF PAR copy available. It estimates traffic with an EWMA plus a deviation term, provisions VMs for the persistent load and sends transient spikes to serverless. It reports more than 85% fewer SLA violations and up to 53% cost savings. It is traffic-driven horizontal and hybrid provisioning, and it does not track per-request efficiency drift — [arXiv](https://arxiv.org/abs/2104.05491); [NSF PAR](https://par.nsf.gov/servlets/purl/10347622)
- **Uber Capacity Recommendation Engine** (engineering blog, 2022): Uber normalizes throughput per instance core as "throughput per core (TPC)" and fits a linear regression of utilization against TPC to derive the cores needed for a target utilization. A guardrail checks the result against current capacity — [Uber blog](https://www.uber.com/blog/capacity-recommendation-engine)
- **Uber "Capacity Prediction"** (SREcon18 Americas, Rick Boone): Uber moved from a linear model of ingress against CPU to **p99 quantile regression** — [slides](https://www.usenix.net/sites/default/files/conference/protected-files/srecon18americas_slides_boone.pdf)
- **Uber vertical CPU scaling** (blog): sets CPU allocations for storage workloads from P99 utilization over a two-week window. It is not traffic-normalized — [Uber blog](https://www.uber.com/en-AU/blog/vertical-cpu-scaling)
- **Meta FBDetect** (SOSP 2024): "FBDetect: Catching Tiny Performance Regressions at Hyperscale through In-Production Monitoring." It catches regressions as small as 0.005% in noisy production and monitors about 800,000 time series. It uses fleet-wide stack traces and subroutine-level measurement, filters false positives and deduplicates correlated regressions. It is used for regression detection and root cause, not to feed a rightsizer — [paper PDF](https://tangchq74.github.io/FBDetect-SOSP24.pdf). A TOCS extended version combines it with ServiceLab (OSDI 2024) — [TOCS PDF](https://yangwang83.github.io/papers/tinyregression-tocs.pdf). A 2026 Meta Engineering post says FBDetect catches thousands of regressions per week and feeds an AI agent that proposes fix-forward changes — [Meta Engineering, Apr 2026](https://engineering.fb.com/2026/04/16/developer-tools/capacity-efficiency-at-meta-how-unified-ai-agents-optimize-performance-at-hyperscale/)
- **Meta, "Learning to Learn to Predict Performance Regressions in Production at Meta"** **[preprint]**, arXiv:2208.04351. It predicts regressions pre-merge — [arXiv](https://arxiv.org/abs/2208.04351)
- **Google Autopilot** (EuroSys 2020): Rzadca et al., "Autopilot: Workload Autoscaling at Google." It does horizontal and vertical autoscaling. Autopiloted jobs have 23% slack versus 46% for manually managed jobs — [Google Research](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/); [dblp](https://dblp.org/rec/conf/eurosys/RzadcaFSZBKNSWH20). A secondary write-up says its recommender uses exponentially decayed history with half-lives of 12 h (CPU) and 48 h (memory) and load-adjusted percentiles. I have not verified this against the paper — [secondary translation](https://juejin.cn/post/6915996875107598343). It contains no release-aware history reset as far as these sources show.
- **ADASCALE** **[preprint]**, arXiv:2607.15681: estimates a service's CPU demand as incoming call rate times average work per call (CPU_demand ≈ R_in·W_in/1000) for scaling and placement — [arXiv PDF](https://arxiv.org/pdf/2607.15681)
- **Practitioner evidence (not peer-reviewed)**: A DEV Community post re-runs capacity models when observed CPU-per-request deviates more than 10% for three consecutive intervals — [DEV](https://dev.to/amitesh0512/capacity-estimation-in-system-design-a-kubernetes-autoscaling-case-77h). An Azure ARO-HCP PR right-sized CPU requests after a "ServiceCPUDrift" alert (30-min average above 120% of request), using P95 drift. It is usage-to-request drift, not per-request efficiency — [GitHub PR](https://github.com/Azure/ARO-HCP/pull/6988)

### Inferences
- The novelty of component A cannot be "CPU per request" or "detect drift after upgrades" alone, because Humas already does both. A publishable angle is to (i) apply efficiency drift to **vertical** request/limit recommenders (VPA-style decaying histograms), and (ii) **reset or reweight** history instead of retraining a regression model, with separate handling for traffic-volume change and efficiency change. Traffic-only changes should *not* reset history; efficiency changes should. (iii) Evaluate on public traces with deploy markers, and compare against an Autopilot/VPA-style decay without resets and against a Humas-style LSDD retrain.
- Reviewers will expect FBDetect and ServiceLab as the industrial state of the art for post-deploy regression detection, and Spinner et al. 2015 for the estimation theory.
- Uber's TPC regression and p99 quantile regression are direct industrial precedents for traffic-normalized capacity models. Cite them to show the idea is practiced but undocumented for vertical rightsizing history.

### Gaps
- I could not verify Humas's published venue or DOI, because the IEEE page was blocked.
- I found no Alibaba or Google paper that explicitly resets autoscaler history on release. Absence in a roughly 17-call search is not proof that none exists.
- I did not fetch the Autopilot paper itself, so the decay half-lives come from a secondary source.

## (A2) Change-point / drift detection applied to autoscaling or capacity estimation (2018–2026)

### Takeaway
Drift handling in autoscaling literature mostly means **workload-forecast concept drift**, handled by retraining or continual learning. Humas is the clearest case of change-point detection on the **usage-vs-load relationship** after upgrades. Detecting a change in a traffic-normalized efficiency signal and using it to gate a vertical recommender's history looks open.

### Cited Findings
- Humas uses LSDD plus a permutation test for upgrade pattern drift and retrains on post-drift data, as described in A1 — [arXiv](https://arxiv.org/html/2406.15769)
- "Continual Learning in Predictive Autoscaling" **[preprint]**, arXiv:2307.15941. It notes that providers often set low CPU utilization targets despite variable workloads, and it adapts forecasters to workload drift — [arXiv](https://arxiv.org/pdf/2307.15941)
- DA-LSTM: "A Dynamic Drift-Adaptive Learning Framework for Interval Load Forecasting with LSTM Networks" **[preprint]**, arXiv:2305.08767. It frames change-point detection by detection delay and false-alarm rate — [arXiv](https://arxiv.org/pdf/2305.08767)
- A 2025 KEDA predictive-autoscaling paper (ResearchGate, venue unverified) names changepoint detection for trend shifts from application updates — [ResearchGate](https://www.researchgate.net/publication/399608825_Predictive_Autoscaling_in_Kubernetes_Microservices_with_KEDA_and_Time_Series_Forecasting)
- A two-stage CPU forecasting paper for private clouds (2026) retrains on an expanding window every 1000 observations to handle drift — [Pith summary of 2609.03457](https://pith.science/paper/2609.03457)

### Inferences
- Change-point methods such as CUSUM, BOCPD and LSDD are standard. The contribution would be the *signal* (CPU per byte or per request, robust to traffic shifts) and the *action* (history reset or reweight in a vertical recommender), not the detector. A sensible ablation is to compare raw-usage CPD against normalized-efficiency CPD by false resets under traffic surges.

### Gaps
- I could not verify a "DriGitScale" drift-aware Kubernetes approach mentioned in a search summary, because no primary source surfaced. Do not cite it without finding the paper.

## (B1) Conformal prediction / ACI applied to cloud autoscaling, provisioning, VM/container reservation or capacity planning (2021–2026)

### Takeaway
This area is thin but no longer empty. **BACC** (arXiv 2606.20575, May/Oct 2026) wraps forecasters with **Adaptive Conformal Inference for Kubernetes horizontal autoscaling** and adds a PI controller paced by an error budget. **RSR** (arXiv 2607.24773) applies **bootstrapped conformal prediction to VM right-sizing**. I found **no paper applying conformal or ACI calibration to vertical container requests/limits** (CPU or memory) in Kubernetes. That gap is component B's best novelty claim. It is **incremental over BACC and RSR**, which must be cited and ideally compared against.

### Cited Findings
- **BACC** **[preprint]**: Fan Liu, Behrooz Farkiani, Guanqi Li, Patrick Crowley, "BACC: Budget-Aware Calibration and Control for Horizontal Autoscaling," arXiv:2606.20575 (v1 1 May 2026, v2 13 Oct 2026), doi:10.48550/arXiv.2606.20575 — [arXiv](https://arxiv.org/abs/2606.20575)
  - It is model-agnostic and wraps any forecaster with ACI for online uncertainty calibration. A PI controller paces provisioning aggressiveness by the rate of error-budget consumption. It targets CPU-threshold horizontal autoscaling in Kubernetes.
  - It was evaluated on 5 Azure Functions traces, 3 compliance levels and 2 forecasters (ARIMA, Chronos). Mean absolute compliance gaps are 0.44 pp (ARIMA) and 0.42 pp (Chronos). In Kubernetes replay it improves compliance over native HPA under measurement and readiness delays.
  - **Guarantee:** the abstract claims empirical tracking of the target violation rate. I saw no formal guarantee in the abstract. ACI itself gives a long-run average miscoverage guarantee.
  - Its reference list reportedly cites ACI, conformal PID control, conformal Lyapunov optimization and cost-aware ACI for runtime assurance (arXiv 2605.24463). This comes from a search snippet; I could not extract the full reference list — [arXiv PDF](https://arxiv.org/pdf/2606.20575)
- **RSR** **[preprint; claims acceptance at WI-IAT 2025]**: Mehryar Majd, Feng Cheng, Ali Pahlevan, "Right-sizing Recommendations (RSR): Cloud Workload Conformal Prediction for Virtual Machines in Data Center Operations," arXiv:2607.24773, submitted 12 Jun 2026 — [arXiv](https://arxiv.org/abs/2607.24773)
  - It uses bootstrapped conformal prediction intervals for medium- and long-term VM utilization to reduce over- and under-provisioning on hyperscalers. Evaluation is by backtesting.
  - It reports that QR and CQR give "well-calibrated, tighter prediction intervals compared to the overly conservative standard Conformal Prediction." It lists Temporal Conformal Prediction "for adaptive intervals on non-stationary workloads" as future work, so it has **no adaptive or online conformal method** — [arXiv HTML](https://arxiv.org/html/2607.24773)
  - The abstract states no explicit coverage guarantee. The dataset is not named in the abstract. The 2025 conference versus 2026 arXiv date mismatch should be checked.
- **Conformal Lyapunov Optimization** **[preprint; follow-up in IEEE]**: Binucci, Simeone, Banelli, arXiv:2503.00486. It combines Lyapunov optimization with online conformal risk control (O-CRC) for **deterministic** reliability constraints in resource allocation. The applications are wireless and edge inference, not cloud — [arXiv](https://arxiv.org/abs/2503.00486). Its follow-up is "Resource Management for Multiuser Opportunistic Edge-Inference by Conformal Lyapunov Optimization" — [IEEE Xplore 11119385](https://ieeexplore.ieee.org/document/11119385/)
- **MAPS** **[preprint]**, arXiv:2609.15359: uses conformal prediction to bound LLM output length for memory budgeting and scheduling in LLM serving, with finite-sample guarantees. It concerns request-level KV memory, not container requests — [arXiv](https://arxiv.org/pdf/2609.15359)
- **S-CQR** (Springer LNCS chapter, 2026): stratified CQR for HPC job runtime in backfill scheduling, evaluated on ALCF traces (Mira, Theta, Intrepid, Aurora, Cooley). It reduces mean wait by up to 28.3% on Mira — [Springer](https://link.springer.com/chapter/10.1007/978-3-032-35251-4_22)
- **Conformal chance-constrained data-center scheduling** **[preprint]**, arXiv:2510.04053: "A Conformal Prediction-Based Chance-Constrained Programming Approach for 24/7 Carbon-Free Data Center Operation Scheduling." It gives finite-sample valid uncertainty sets for renewable energy, not resource demand — [arXiv](https://arxiv.org/pdf/2510.04053)
- **Conformal matrix completion for edge runtime** **[preprint]**, arXiv:2503.06428: "Interference-Aware Edge Runtime Prediction with Conformal Matrix Completion" — [arXiv](https://arxiv.org/pdf/2503.06428)
- **Related non-conformal uncertainty-aware autoscalers** that reviewers may raise:
  - AAPA, arXiv:2507.05653 **[preprint]**: archetype-aware serverless autoscaling on Kubernetes with confidence-based adjustments. It reports up to 50% fewer SLO violations than HPA at 2–8× resource usage — [arXiv](https://arxiv.org/html/2507.05653v1)
  - SLO-Scaler, arXiv:2608.18390 **[preprint]**: uses a Bayesian LSTM — [arXiv](https://arxiv.org/pdf/2608.18390)
  - EWMA-UCB for LLM serving, arXiv:2609.20874 **[preprint]**: a heuristic UCB margin. It reports TTFT SLO violations falling from 53% to 0.5% — [arXiv](https://arxiv.org/html/2609.20874v1)
  - InferScale, arXiv:2610.34006 **[preprint]** — [arXiv](https://arxiv.org/html/2610.34006)
- **General online conformal methods to cite as the method base**:
  - Gibbs & Candès, "Adaptive Conformal Inference Under Distribution Shift," NeurIPS 2021, arXiv:2106.00170. It guarantees long-run average miscoverage converging to α for arbitrary sequences **[from prior knowledge, not re-fetched]** — [arXiv](https://arxiv.org/abs/2106.00170)
  - Angelopoulos, Candès, Tibshirani, "Conformal PID Control for Time Series Prediction," NeurIPS 2023, arXiv:2307.16895. It gives long-run coverage via quantile tracking plus error integration and scorecasting **[from prior knowledge, not re-fetched]** — [arXiv](https://arxiv.org/abs/2307.16895)
  - Zaffran et al., "Adaptive Conformal Predictions for Time Series" (AgACI), ICML 2022, arXiv:2202.07282 **[from prior knowledge, not re-fetched]** — [arXiv](https://arxiv.org/abs/2202.07282)
  - Bhatnagar et al., "Improved Online Conformal Prediction via Strongly Adaptive Online Learning," ICML 2023, arXiv:2302.07869 **[from prior knowledge, not re-fetched]** — [arXiv](https://arxiv.org/abs/2302.07869)
  - Romano, Patterson, Candès, "Conformalized Quantile Regression," NeurIPS 2019, arXiv:1905.03222 **[from prior knowledge, not re-fetched]** — [arXiv](https://arxiv.org/abs/1905.03222)
  - Angelopoulos et al., "Conformal Risk Control," arXiv:2208.02814 — [arXiv](https://arxiv.org/pdf/2208.02814)
  - AdaptiveConformal R package, arXiv:2312.00448. It notes ACI intervals can oscillate between very narrow and very wide (hence a path-length metric) and that several methods gave non-optimal empirical coverage — [arXiv](https://arxiv.org/pdf/2312.00448)
  - Recent online CRC variants: "Capacity-Constrained Delayed Feedback for Online Conformal Risk Control" (arXiv:2611.17059, Nov 2026) — [arXiv](https://arxiv.org/pdf/2611.17059); Rockafellar-Uryasev conformal CVaR control (arXiv:2606.00320) — [arXiv](https://arxiv.org/pdf/2606.00320)

### Inferences
- Component B's novelty must be stated narrowly: **online, distribution-free calibration of vertical per-container CPU/memory requests**, where the loss is throttling or OOM risk, with the miscoverage target tied to a per-workload SLO or error budget. BACC is horizontal (replica counts); RSR is VM-level and offline/bootstrapped. Neither handles Kubernetes requests/limits or memory OOM asymmetry.
- Natural extensions that would strengthen the claim:
  - Use asymmetric or risk-controlled losses via conformal risk control, since memory under-provisioning means OOM kills.
  - Handle the delayed or censored feedback created by throttling. Observed CPU usage is capped at the limit, so coverage events are censored, and recent delayed-feedback online CRC work is relevant.
  - **Couple it with component A**: reset ACI or PID state when efficiency drift is detected. This combination is the most distinctive contribution I can see.
- Reviewers will likely ask "why not BACC's ACI+PI applied vertically?" An ablation comparing ACI, conformal PID and split/CQR against fixed percentiles is advisable.

### Gaps
- I could not read BACC's full reference list or formal analysis, because the PDF was binary in the fetch.
- I did not read RSR's datasets or exact conformal variant beyond the abstract and HTML snippets.
- I found no 2021–2025 peer-reviewed systems-venue paper (SoCC, EuroSys, ICPE, Middleware) applying conformal prediction to cloud provisioning. This search was limited, so a targeted ACM DL or Semantic Scholar query for "conformal" in SoCC and ICPE proceedings is still advisable.

## (B2) Quantile-forecast-based provisioning baselines a reviewer would expect

### Takeaway
The expected baselines are percentile or quantile provisioning at hyperscalers (Autopilot, Resource Central, Coach, Uber p99 QR), the Kubernetes VPA percentile recommender, and probabilistic forecasting autoscalers (DeepAR/TFT quantiles, Chronos). The paper should show that conformal calibration achieves *target* coverage where fixed quantiles over- or under-cover after drift.

### Cited Findings
- **Google Autopilot** (EuroSys 2020): percentile and decayed-histogram vertical recommender; slack 23% vs 46% for manual jobs — [Google Research](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/)
- **Microsoft Resource Central** (SOSP 2017): predicts P95 VM CPU utilization for scheduling and oversubscription and treats under-prediction as the main risk — [PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2017/10/Resource-Central-SOSP17.pdf)
- **Coach** (arXiv:2501.11179; venue not verified here): splits each allocation into a guaranteed portion and an oversubscribed portion. The guaranteed portion uses the maximum P95 prediction across time windows. Using P95 "might risk 5% of the accesses with lower performance but save 30% of memory" — [arXiv](https://arxiv.org/html/2501.11179v2)
- **Microsoft per-VM power capping / prediction-based power oversubscription** (USENIX ATC 2021) — [PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/10/Per-VM-Capping-ATC21.pdf)
- **"Robust Auto-Scaling with Probabilistic Workload Forecasting for Cloud Databases"** (ICDE 2024 per search summary): DeepAR and TFT quantile forecasts feed a robust optimization for scaling. It is evaluated with weighted quantile loss and coverage — [SMU repository](https://ink.library.smu.edu.sg/cgi/viewcontent.cgi?article=10264&context=sis_research); [code](https://github.com/HardingHang/robust_predictive_scaling)
- **DeepAR α-quantile scaling heuristic**: "A simple and effective predictive resource scaling heuristic for large-scale cloud applications" scales on the α-quantile of a probabilistic forecast according to the owner's risk aversion — [ResearchGate](https://www.researchgate.net/publication/343441841_A_simple_and_effective_predictive_resource_scaling_heuristic_for_large-scale_cloud_applications)
- **CloudCons** benchmark **[preprint]**, arXiv:2606.13513: finds that Chronos-2 is well calibrated, but AutoETS and DeepAR can yield better consolidation decisions. Forecast accuracy does not necessarily translate into better decisions — [arXiv](https://arxiv.org/pdf/2606.13513)
- **Uber p99 quantile regression** of CPU against ingress — [SREcon18 slides](https://www.usenix.net/sites/default/files/conference/protected-files/srecon18americas_slides_boone.pdf)
- **Predictive autoscaling taxonomy** (2026) **[preprint]**, arXiv:2606.07046, useful for related-work framing — [arXiv](https://arxiv.org/pdf/2606.07046)

### Inferences
- A minimal credible baseline set:
  - VPA's default percentile recommender, an Autopilot-style decayed percentile
  - a fixed-quantile forecaster (DeepAR or Chronos quantile)
  - split conformal or CQR (RSR-like)
  - ACI wrapper (BACC-like, applied vertically)
  - for component A, a Humas-style LSDD retrain
- Metrics should include empirical coverage over time, especially around deploys, slack, and OOM/throttle events.

### Gaps
- I did not retrieve primary documentation for AWS Predictive Scaling, Azure or Google forecasting products. Cite them only after checking official docs.
- I did not fetch the Kubernetes VPA recommender documentation in this session. It is needed as the primary baseline citation.

## Verdict summary (inference, based on the findings above)
- **Component A (traffic-normalized efficiency drift → history reset)**: **Incremental, with a defensible gap.** Humas already does CPU-per-request plus upgrade drift detection plus a post-drift retrain, for mostly horizontal scaling. The new parts are vertical recommender history reset or reweighting and disentangling traffic change from efficiency change. Must cite: Humas, Spinner et al. 2015, FBDetect/ServiceLab, Autopilot, Uber TPC/QR.
- **Component B (adaptive conformal safety margins)**: **Incremental, with a narrow novel slice.** BACC already applies ACI to Kubernetes horizontal autoscaling, and RSR already applies conformal prediction to VM right-sizing. Vertical per-container requests/limits with online conformal calibration, especially memory and OOM risk, censored throttled observations, and drift-triggered recalibration, appear unpublished as of Nov 2026. Must cite: Gibbs & Candès 2021, Conformal PID 2023, CQR 2019, Conformal Risk Control, BACC, RSR, Conformal Lyapunov Optimization.
- **Combination A+B**: the most publishable angle is efficiency-drift-aware reset of conformal and history state for vertical rightsizing. I found nothing doing this.
