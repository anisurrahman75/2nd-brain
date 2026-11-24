# Forecasting and uncertainty calibration for a cluster-aware Kubernetes CPU request planner

Scope: the per-container probabilistic CPU forecast (next day or week), its online calibration (ACI-family) with drift resets, and the joint risk model for co-located workloads that the planner consumes. Context: the earlier report (`reports/Kubernetes rightsizing paper novelty.md`) concluded that forecasting is the substrate, not the claim. The joint, chance-constrained request planner is the contribution, and drift-reset conformal margins are secondary. These notes are written to that framing.

Citation convention: "(preprint)" marks arXiv-only work with no peer-reviewed venue confirmed in this pass. Items marked "(ID from prior knowledge, not re-fetched)" are standard references whose arXiv IDs I did not re-open in this session. The report writer should verify them before final use.

## Q1. Which forecasters do recent cloud-workload papers use and find best at hour and day horizons? Are there benchmarks on cluster traces, and what do they cost to run?

### Takeaway
The only end-to-end benchmark on Google Borg 2019, Azure and Huawei traces (CloudCons, KDD 2026) finds foundation models (Chronos-2, TimesFM 2.5) best on MASE and CRPS. It also finds that this accuracy **does not translate into better consolidation outcomes**, and that the chosen quantile level matters more than the model. An ICLR 2025 workshop paper shows several foundation models failing zero-shot on cloud data, where simple linear baselines win. Microsoft's production Seagull system deployed a previous-day persistent forecast. The defensible choice is therefore a cheap primary forecaster (seasonal naive or weekly analogue, plus a quantile GBM), with Chronos-Bolt or Chronos-2 included as a baseline or ablation rather than as the core.

### Cited Findings
- **CloudCons** (Zhang et al., accepted to KDD 2026; arXiv 2606.13513, submitted June 11, 2026) is "a comprehensive end-to-end benchmark for cloud resource consolidation" built on Huawei Cloud, Microsoft Azure and Google Borg traces. [arXiv abs](https://arxiv.org/abs/2606.13513)
  - **Models:** AutoARIMA, AutoETS and AutoTheta (statistical); DLinear, PatchTST, DeepAR and TFT (deep learning); and Moirai 2, Chronos 2, TimesFM 2.5, Sundial, TOTO, FlowState-9.1M and Kairos 50M (foundation models).
  - **Datasets:** Huawei2025, Azure2019, Borg2019-d and Borg2019-e, aggregated to 5-minute, 30-minute and 1-hour granularity. [arXiv HTML](https://arxiv.org/html/2606.13513)
  - **Accuracy (MASE / CRPS):** Chronos 2 is best on Huawei2025 (0.752 / 0.642) and on Borg2019-d (0.702 / 0.625). On Azure2019, Chronos 2 has the best MASE (0.690) and TimesFM 2.5 the best CRPS (0.354). On Borg2019-e, TimesFM 2.5 has the best CRPS (0.333), with PatchTST close at 0.371. AutoARIMA trails, for example with MASE 0.913 on Borg2019-d. [arXiv HTML](https://arxiv.org/html/2606.13513)
  - **Decision utility:** Foundation models "fail to improve resource consolidation." On Huawei2025, PatchTST had the lowest violation rate (0.096, versus 0.195 for AutoARIMA). On Borg2019-e, AutoETS (VR 0.038) and DeepAR (VR 0.042) beat the foundation models on reliability at similar utilization. The paper concludes that forecast accuracy and decision utility are misaligned. [arXiv HTML](https://arxiv.org/html/2606.13513)
  - **Quantile choice:** Utilization and violation rate both fall as the quantile α rises. VR < 0.01 first appears at α ≥ 0.8, and the median forecast is "insufficient." The paper recommends α in [0.4, 0.6] for cost-sensitive workloads and α ≥ 0.8 for mission-critical services. [arXiv HTML](https://arxiv.org/html/2606.13513)
  - **Gaps in the paper:** Seasonal naive appears only in its related work, not in its results tables. I did not find inference cost in the part of the text I read. [arXiv HTML](https://arxiv.org/html/2606.13513)
- **"Performance of Zero-Shot Time Series Foundation Models on Cloud Data"** (Toner et al., ICLR 2025 "I Can't Believe It's Not Better" workshop; arXiv 2502.12944) reports that many well-known foundation models "fail to generate meaningful or accurate zero-shot forecasts" on cloud data and are "outperformed consistently by simple linear baselines," and that some produce erratic, random-looking forecasts. [arXiv](https://arxiv.org/abs/2502.12944)
  - A summary page says the models tested were VisionTS, TTM, TimesFM, Chronos, Moirai and Mamba4Cast. Moirai was unstable when the window start shifted, and several models missed seasonality and spikes. This detail is from a secondary page and was not verified in the PDF. [alphaXiv](https://www.alphaxiv.org/abs/2502.12944)
  - **Conflict:** This contradicts CloudCons' accuracy finding. The likely reasons are that CloudCons used newer models (Chronos-2, TimesFM 2.5) and different traces. It is still a conflict the paper must acknowledge.
- **Seagull** (Microsoft, PVLDB 14(2), 2021; arXiv 2009.12922) predicted per-server load 24 hours ahead for Azure PostgreSQL and MySQL servers. [VLDB PDF](https://www.vldb.org/pvldb/vol14/p154-poppe.pdf)
  - It compared three persistent forecasts (previous day, previous equivalent day, previous-week average) against NimbusML SSA, a GluonTS feed-forward estimator and Prophet. ARIMA was dropped early because fitting took "up to 3 hours per server."
  - The previous-day persistent forecast was deployed "for all servers." On stable or daily-pattern servers (53.7%), it correctly selected 99.83% of low-load windows.
  - On unstable servers, "the accuracy of ML models is not significantly higher than the accuracy of persistent forecast."
  - Prophet inference took 1–15 hours for 10–100 servers and ran out of memory beyond 200. [ar5iv](https://ar5iv.arxiv.org/html/2009.12922)
- **Industry baseline:** CAST AI forecasts CPU up to 3 days ahead, refreshes every 30 minutes, adds a fixed 15% buffer and requires daily or weekly cycles. This is a natural "per-workload forecast plus fixed margin" baseline. [CAST AI docs](https://docs.cast.ai/docs/workload-autoscaling-configuration) (from the earlier report)
- **BACC** wraps ARIMA and Chronos with ACI for HPA. Its mean absolute compliance gaps are 0.44 pp (ARIMA) and 0.42 pp (Chronos) on five Azure Functions traces, so forecaster choice barely changed calibration quality once ACI was applied. BACC is a preprint (cs.NI), v2 dated October 13, 2026. [arXiv 2606.20575](https://arxiv.org/abs/2606.20575)
- **Cost of foundation models:**
  - Chronos-Bolt is up to 250x faster and 20x more memory-efficient than the original Chronos of the same size, and Chronos-Bolt (Base) beats Chronos (Large) while being over 600x faster. It runs on CPU. [AWS ML blog](https://aws.amazon.com/blogs/machine-learning/fast-and-accurate-zero-shot-forecasting-with-chronos-bolt-and-autogluon/)
  - The Hugging Face model card points to `amazon/chronos-2` as the newer version. [HF card](https://huggingface.co/amazon/chronos-bolt-mini)
  - One 2026 preprint measured TimesFM 2.0, TimesFM 2.5 and Chronos at 200–1,764 ms per forecast on GPU, against under 120 ms for supervised CPU baselines. It estimates foundation-model cost at roughly 1,000x the XGBoost baseline. [arXiv 2605.24381](https://arxiv.org/pdf/2605.24381) (preprint; not cloud data)
  - On a desktop CPU, Chronos-2 had a median of 1.4 s per forecast, 6–9x slower than GPU. [arXiv 2604.22328](https://arxiv.org/pdf/2604.22328) (preprint; energy data)
  - TimesFM's startup memory peaked near 887 MB on CPU, against 444–478 MB for Chronos-2. [arXiv 2607.17758](https://arxiv.org/pdf/2607.17758) (preprint)
- **GIFT-Eval** (Salesforce) has 23 datasets across seven domains, including Web/CloudOps, with 97 configurations and a Hugging Face leaderboard. [Salesforce blog](https://www.salesforce.com/blog/gift-eval-time-series-benchmark/); [HF Space](https://huggingface.co/spaces/Salesforce/GIFT-Eval/tree/main)
  - A third-party summary claims deep learning beats foundation models in Transport and Web/CloudOps. That claim is not verified against the leaderboard. [benchmarklist](https://benchmarklist.com/benchmarks/gift_eval/)
- **Foundation-model papers to cite** (IDs from prior knowledge, not re-fetched): Chronos (Ansari et al., TMLR 2024, arXiv 2403.07815); TimesFM (Das et al., ICML 2024, arXiv 2310.10688); Moirai (Woo et al., ICML 2024, arXiv 2402.02592); Lag-Llama (Rasul et al., arXiv 2310.08278, preprint); GIFT-Eval (Aksu et al., arXiv 2410.10393).

### Inferences
- The two cloud-specific results point the same way for this paper: the forecaster is not where the value lies. CloudCons shows that accuracy gains do not reach the decision. BACC shows that ARIMA and Chronos calibrate equally well under ACI. A planner paper should pick a cheap, explainable forecaster and show robustness by swapping it.
- **Recommended forecaster set:**
  1. **Seasonal naive or weekly analogue.** This is the author's existing forecaster, and it is Seagull-style, so it is the production-credible primary.
  2. **Quantile LightGBM or XGBoost.** Use one global model across containers, with lag, hour-of-week and per-container scale features. It is cheap, gives multiple quantiles directly and handles short histories by pooling.
  3. **Chronos-Bolt (small) or Chronos-2, zero-shot.** This is the foundation-model baseline reviewers will ask for. It is CPU-feasible at block-level cadence.
  4. **Optional: AutoETS and DeepAR or PatchTST.** CloudCons found these the most reliable at the decision level.
- **Cost check at block cadence:** With 6-hour blocks and daily replanning, even about 1.4 s of CPU per series for Chronos-2 is about 23 CPU-minutes per 1,000 containers per run. That is affordable, but the cost should be reported. A global GBM is milliseconds per series.
- Report decision-level metrics (node-hours at matched shortfall) for each forecaster, not only MASE and CRPS. This mirrors CloudCons' central lesson and defuses the "use a better model" objection.

### Gaps
- I did not obtain CloudCons' horizons, look-back windows or inference cost, which were in truncated parts of the paper.
- I found no benchmark on **Alibaba** traces with foundation models in this pass.
- I found no published per-container (rather than per-machine or per-function) foundation-model evaluation at day or week horizons.
- I could not verify the GIFT-Eval Web/CloudOps sub-ranking.
- I did not confirm Toner et al.'s exact datasets and models from the PDF.

## Q2. How to get valid per-workload coverage with short histories (pooled, Mondrian or hierarchical conformal), and conformal methods for multi-step horizons

### Takeaway
There is no off-the-shelf per-series guarantee for short histories. The standard practical answer has three parts:
- Pool calibration residuals across workloads, normalized by a per-workload scale. This is "global" conformal, with exchangeability across series.
- Stratify the pool by group and horizon, using Mondrian bins such as workload class × horizon step × hour-of-week bucket.
- Run a per-workload online ACI or PID correction on top, which adds long-run per-series coverage without exchangeability.

For multi-step horizons, use per-horizon calibration with delayed feedback. AcMCP (Wang & Hyndman) is the most directly relevant method.

### Cited Findings
- **ACI** (Gibbs & Candès, NeurIPS 2021) adapts α online and guarantees long-run coverage without exchangeability. [arXiv 2106.00170](https://arxiv.org/abs/2106.00170)
- **Successors to ACI:**
  - Gibbs & Candès' follow-up tunes ACI's step size online and handles arbitrary distribution shifts. [arXiv 2208.08401](https://arxiv.org/abs/2208.08401)
  - SAOCP (Bhatnagar et al., ICML 2023) runs experts on their own active intervals and achieves near-optimal strongly adaptive regret for all interval lengths at once. That makes it a principled fit for abrupt changes. [PMLR](https://proceedings.mlr.press/v202/bhatnagar23a.html); [arXiv 2302.07869](https://arxiv.org/abs/2302.07869)
  - Conformal PID control (Angelopoulos, Candès & Tibshirani, NeurIPS 2023). [arXiv 2307.16895](https://arxiv.org/abs/2307.16895)
  - AgACI (Zaffran et al., ICML 2022). arXiv 2202.07282 (ID from prior knowledge, not re-fetched)
- **ACI oscillation:** ACI intervals can oscillate between very narrow and very wide; this is noted in the AdaptiveConformal R package paper. [arXiv 2312.00448](https://arxiv.org/pdf/2312.00448)
- **Global (pooled) conformal across series:**
  - A 2026 benchmark describes Global-CP, which pools calibration residuals across a cohort of series with horizon-specific intervals and treats "each entire series as an exchangeable unit."
  - In that benchmark, multi-step split CP met 90% coverage with the best efficiency.
  - Pooling all errors in one bucket gives intervals "too wide for short-term forecasts and too narrow for long-term ones," which argues for per-horizon bins. [arXiv 2601.18509](https://arxiv.org/pdf/2601.18509) (preprint)
- **Across-series exchangeability:** Stankeviciute et al. (2021) get their multi-step guarantee from exchangeability across series. This is noted in [arXiv 2410.13115](https://arxiv.org/pdf/2410.13115).
- **AcMCP** (Wang & Hyndman; arXiv 2410.13115, v3 November 5, 2026, preprint, stat.ME) is online multi-step conformal with delayed feedback, since an h-step error is known only after h steps.
  - It models the serial dependence among multi-step errors.
  - It guarantees long-run coverage at every horizon "without exchangeability," with a finite-sample bound on the coverage shortfall.
  - It gives narrower intervals than the version without the dependence term, especially at long horizons. [arXiv](https://arxiv.org/abs/2410.13115)
- **CopulaCPTS** (Sun & Yu, ICLR 2024) calibrates the joint distribution across forecast steps with a copula and claims finite-sample validity over the whole horizon. [arXiv 2212.03281](https://arxiv.org/abs/2212.03281); [ICLR PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/8707924df5e207fa496f729f49069446-Paper-Conference.pdf)
- **Time-series conformal baselines reviewers know:**
  - EnbPI (Xu & Xie). [arXiv 2010.09107](https://arxiv.org/pdf/2010.09107)
  - SPCI (Xu & Xie, ICML 2023). arXiv 2212.03463 (ID from prior knowledge, not re-fetched)
  - CQR (Romano et al., NeurIPS 2019). arXiv 1905.03222 (ID from prior knowledge, not re-fetched)
- **Short-history pooling papers make no stronger guarantees:**
  - Conformal Seasonal Pools reports coverage only as an empirical property, noting that EnbPI, ACI and CTSF rely on conditions that cannot be checked from finite data. [arXiv 2605.03789](https://arxiv.org/pdf/2605.03789) (preprint)
  - Conformal Expert Pools targets short and trending histories without cross-series learning. [arXiv 2611.21267](https://arxiv.org/html/2611.21267) (preprint)
- **RSR** (conformal VM rightsizing) uses bootstrapped conformal intervals offline and lists adaptive conformal methods as future work. [arXiv 2607.24773](https://arxiv.org/abs/2607.24773) (from the earlier report)

### Inferences
- **Minimal per-workload calibration recipe:**
  1. Build a normalized score s = (y − q̂_τ) / scale_i, where scale_i is a robust per-workload scale such as the median absolute deviation (MAD) of recent usage or the forecast's own interquantile range.
  2. **Pool across workloads within Mondrian strata** (horizon block × workload class, for example service, batch or Autopilot-labelled, or size bucket) to set a warm-start quantile. This is defensible under across-series exchangeability within a stratum, which is the Global-CP and Stankeviciute assumption.
  3. Apply a **per-workload ACI, or conformal PID, offset** online. Its guarantee is a long-run per-series miss rate that needs no exchangeability.
- This hierarchical warm start addresses the cold-start and post-reset problem: right after a reset, the workload falls back to its stratum's pooled quantile instead of an empty calibration set.
- **Multi-step handling:** The planner needs margins for each 6-hour block up to 7 days ahead. Keep a separate α_h per horizon bucket, for example day 1 and days 2–7, and update each when its feedback matures. That is the delayed-feedback structure AcMCP formalizes, and AcMCP is the right citation for it. The simpler per-horizon ACI is an acceptable baseline.
- **Miss-event granularity:** For a request, the natural one-sided event is "usage in block b exceeded request" at a high percentile of 5-minute samples. Define it once (for example p95 within the block exceeds the request) and calibrate that indicator. A one-sided quantile ACI is simpler than two-sided intervals and matches the asymmetric cost.
- **ACI step size:** Use FACI/DtACI-style step-size tuning or a small fixed γ with clipping, and report request churn. Oscillation means resize churn.

### Gaps
- I found no paper giving finite-sample **per-series** coverage when series are pooled hierarchically with short histories. Claims should be framed as marginal-over-workloads (pooled) plus long-run per-workload (ACI).
- I did not verify Mondrian conformal's original citation (Vovk et al.) in this pass.

## Q3. Joint guarantees for co-located workloads (node-level overflow risk): conformal risk control, multivariate conformal, scenarios and copulas. What is simplest and defensible?

### Takeaway
The simplest defensible design is to **calibrate the node-level event directly**. Treat "sum of usage on node n in block b exceeds node allocatable (or exceeds summed requests by more than δ)" as a single scalar score per node-block, and calibrate it with split or online conformal. That is conformal predictive programming (CPP) applied to the planner's chance constraint. To generate the scenarios the planner needs, resample historical joint residual vectors of co-located workloads by time index. That is an empirical copula that preserves cross-workload correlation for free. Multivariate ellipsoid and copula conformal methods exist, but they target joint coverage of all coordinates, which is stricter than, and different from, the sum constraint the planner needs.

### Cited Findings
- **Conformal predictive programming (CPP)** (arXiv 2402.07407) solves chance-constrained problems by replacing the constraint with an empirical quantile over samples. A separate calibration step supplies a posteriori conformal feasibility guarantees, and there is a joint variant for several simultaneous chance constraints. [arXiv](https://arxiv.org/abs/2402.07407)
  - A follow-up contrasts CPP with scenario programs and sample-average approximations. [arXiv 2605.08506](https://arxiv.org/pdf/2605.08506) (preprint)
- **Bridging conformal prediction and scenario optimization** gives calibration-conditional bounds on constraint violation in scenario programs. [arXiv 2503.23561](https://arxiv.org/html/2503.23561)
  - A further paper covers discarded constraints and modular risk allocation, which is relevant to splitting a cluster-level ε. [arXiv 2603.19396](https://arxiv.org/pdf/2603.19396) (preprint)
- **Conformal risk control** (Angelopoulos et al.) controls the expected value of any bounded monotone loss, not just miscoverage. It suits an expected-shortfall or OOM-weighted loss. [arXiv 2208.02814](https://arxiv.org/pdf/2208.02814)
- **Multivariate and joint conformal for time series:**
  - CopulaCPTS covers joint coverage across steps. [arXiv 2212.03281](https://arxiv.org/abs/2212.03281)
  - MultiDimSPCI builds ellipsoidal regions for non-exchangeable multivariate series. [arXiv 2403.03850](https://arxiv.org/pdf/2403.03850)
  - SPACE builds sample-cloud adaptive conformal ellipsoids. [arXiv 2608.17333](https://arxiv.org/abs/2608.17333) (preprint)
  - Filtered Conformal Ellipsoids. [arXiv 2606.17014](https://arxiv.org/html/2606.17014v1) (preprint)
- **Conformal chance-constrained scheduling in a data center:** A 24/7 carbon-free data-center scheduling paper uses conformal prediction inside chance-constrained programming. [arXiv 2510.04053](https://arxiv.org/pdf/2510.04053) (preprint)
- **Provider-side precedent for machine-level peak prediction:** Google's overcommit work defines a "peak oracle" with full knowledge of future task usage and builds policies that predict future **machine** usage. These beat policies based on per-task allocations and raised usable CPU by 10–16% in production; the work was simulated on the Google 2019 trace. [Google Research](https://research.google/pubs/take-it-to-the-limit-peak-prediction-driven-resource-overcommitment-in-datacenters/); [PDF](https://storage.googleapis.com/gweb-research2023-media/pubtools/6074.pdf)
- **Chance-constrained bin packing:** Cohen et al. formulate overcommit as bin packing with chance constraints. [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335) (from the earlier report)
- I found no paper that conformally calibrates a **sum** of co-located workloads' usage specifically. The CPP search returned nothing on sums of uncertain loads. [arXiv 2402.07407](https://arxiv.org/abs/2402.07407)

### Inferences
- **Marginal quantiles alone are wrong for the planner.** Summing per-workload q_0.95 values over-provisions when workloads are independent or complementary, because quantiles are not additive. Exploiting complementarity is the paper's whole point. Summing marginal quantiles is still the right **baseline**: it is what independent rightsizing implicitly does.
- **Recommended consumption: joint scenarios plus a node-level conformal check.**
  1. **Scenario generation:** For each block, take the point (median) forecasts and add residual vectors resampled jointly across all workloads from the same historical timestamps. Block bootstrap by day preserves cross-workload and within-day correlation. This is nonparametric, needs no copula fitting, and is easy to explain.
  2. **Planner constraint:** For each candidate packing, the empirical probability over scenarios that node-block usage exceeds capacity must be at most ε. This is SAA or scenario programming.
  3. **Conformal calibration of the node constraint:** On held-out days, compute the node-level score (realized node-block usage) − (planned capacity headroom quantile). Set a conformal offset so that the realized node-overflow rate is at most ε. This is CPP's a posteriori calibration. Online, run ACI on the **node-level** miss indicator to adapt the scenario quantile level. This gives the cluster-level shortfall budget a long-run guarantee.
- **Two-level ACI:** Per-workload ACI controls each workload's request shortfall, which is the SLO-facing metric. Node-level ACI controls overflow, which is the contention-facing metric. They answer different reviewer questions, and keeping both is cheap.
- **Copula option:** A Gaussian copula fitted to rank-transformed residuals is a more "textbook" alternative, and an empirical copula via joint resampling is a special case of the same idea. Include it as an ablation only if reviewers request it, since joint resampling is simpler and assumption-light.
- **Risk-weighted loss:** Use conformal risk control when the target is expected shortfall magnitude (CPU-seconds above request) rather than a miss probability. That is the right tool for asymmetric costs, and for memory, where OOM is catastrophic.
- **Reallocation caveat:** Workload membership on a node changes when the planner repacks. Node-level calibration should therefore be on the **planned** packing's sum, computed from per-workload realized usage, not on historical node identity.

### Gaps
- I found no source that calibrates sums of co-located container demands conformally. That is plausibly an open point and a minor methodological novelty, but it is unconfirmed beyond these searches.
- I could not verify the exact predictor family (N-sigma, max-of-predictors) in Google's peak-prediction paper, because only the abstract was read.
- I found no study comparing scenario counts against accuracy for this problem size.

## Q4. CPU throttling censors observed usage. How do papers handle censored demand?

### Takeaway
Systems papers mostly handle censoring **heuristically**. They probe upward when throttled, as Autothrottle's margin does when the throttle ratio exceeds its target, or they predict throttling directly. The statistics literature has conformal methods for censored outcomes (conformalized survival analysis), but none was found applied to CPU. For a request planner the problem is smaller than it looks. Usage is capped at the **limit**, not the request, so the "usage > request" miss indicator stays observable whenever limit > request. Only the magnitude of shortfall and the forecaster's training targets are censored.

### Cited Findings
- **Autothrottle** (bi-level resource management for SLO-targeted microservices) sets CPU quota from the maximum and standard deviation of recent usage. Its margin increases when the CPU throttle ratio exceeds a target ratio and decreases otherwise. Under frequent throttling it must "incrementally probe the actual CPU demand." [arXiv 2212.12180](https://arxiv.org/pdf/2212.12180)
- **Throttling-aware AI autoscaling** for Kubernetes (IMT Atlantique) uses one model to size resources and a second to predict CPU throttling events, which trigger scaling. [IMT Atlantique](https://www.imt-atlantique.fr/en/research-innovation/scientific-publications/4874230)
- **"CPU-Limits kill Performance"** argues limits harm performance and should be rethought. [arXiv 2510.10747](https://arxiv.org/html/2510.10747v1) (preprint)
- **Autopilot** (EuroSys 2020) explicitly targets reducing slack while limiting OOMs and CPU throttling. Its autopiloted jobs run at 23% slack against 46% for manually managed jobs, with 10x fewer jobs severely impacted by OOMs. [Google Research](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/)
  - I could not access the PDF (ACM returned HTTP 403), so I could not verify how Autopilot treats throttled samples.
- **Conformalized survival analysis** (Candès, Lei & Ren, JRSS-B 2023) builds valid lower predictive bounds under censoring. Applying conformal inference naively to censored outcomes is valid but conservative. [arXiv 2103.09763](https://arxiv.org/abs/2103.09763v2)
  - Sesia & Svetnik extend it to right censoring with unobserved censoring times. [arXiv 2412.09729](https://arxiv.org/html/2412.09729v2)

### Inferences
- **Practical treatment for the paper:**
  1. Record throttled periods (`container_cpu_cfs_throttled_periods_total` in the author's own cluster; Google 2019 has CPU histograms but no throttle counters, so this is unverified for that trace).
  2. Treat samples where usage ≥ about 0.95 × limit as **right-censored**, meaning demand ≥ observed value.
  3. For training, either drop censored samples from quantile-loss fitting or apply a censored quantile loss, which only penalizes predictions below the observed value.
  4. For calibration, a censored sample whose usage already exceeds the request is a **known miss**, so the indicator is exact. Only when limit == request (Guaranteed QoS) is a capped sample ambiguous. Count it as a miss, which is conservative and mirrors the "naive is valid but conservative" result in Candès et al.
  5. Report the fraction of censored block-samples per dataset.
- Recommend running evaluation workloads with limit > request, or no CPU limit, so censoring is rare. Say so explicitly as a threat to validity.

### Gaps
- I found no systems paper using formal censored regression (Tobit or censored quantile) for container CPU demand.
- I could not verify Autopilot's treatment of throttled samples, because the PDF was inaccessible.
- I could not confirm whether Google 2019 exposes throttling.

## Q5. Drift detection (CUSUM, BOCPD, ADWIN, KS and permutation tests) and restarting ACI after a change point

### Takeaway
The conformal literature handles change points by **adaptivity rather than explicit resets**: SAOCP's interval-local experts and step-size-tuned ACI. CPTC (Sun & Yu) goes further with **per-regime calibration pools** selected by a state model. Humas, the closest systems precedent, uses a density-difference permutation test and retrains. The simplest defensible design is a deploy-anchored test: at each rollout event, run a one-sided CUSUM or two-sample test on the per-workload **efficiency** series (CPU per request). On detection, reset that workload's ACI state to its Mondrian stratum's pooled quantile and truncate the forecaster's history. SAOCP should be the "no explicit reset" baseline that a reviewer will name.

### Cited Findings
- **CPTC** (Sun & Yu; arXiv 2509.02844, v4 December 2025, preprint) pairs a switching dynamical system state predictor with per-state score sets and per-state ACI levels.
  - It builds state-specific intervals for every state with nonzero predicted probability and merges them, updating only the sampled state's α.
  - Asymptotic coverage holds without assumptions on the data-generating process, provided state distributions are stationary in the long run.
  - **Baselines:** RED-SDS, split and sequential CP, ACI, SPCI and HopCPT.
  - **Results at 90% target:** Traffic 92.38% coverage at width 7.92, against ACI's 90.01% at 27.81. On Electricity, CPTC is wider (139.75 against ACI's 45.74, with a large standard deviation).
  - **Limitations:** Convergence is slower with frequent or unpredictable transitions. [arXiv](https://arxiv.org/abs/2509.02844); [HTML](https://arxiv.org/html/2509.02844v4)
- **SAOCP** gives near-optimal strongly adaptive regret on every interval length, so coverage recovers on any sub-interval after a shift without a detector. [arXiv 2302.07869](https://arxiv.org/abs/2302.07869)
- **Step-size tuning:** Gibbs & Candès tune ACI's step size over time for arbitrary shifts. [arXiv 2208.08401](https://arxiv.org/abs/2208.08401)
- **Humas** defines resource usage efficiency as average consumption per request. It detects upgrade-induced drift with least-squares density difference plus a permutation test and retrains on post-drift data, across 50 microservices and more than 11,000 containers. [arXiv 2406.15769](https://arxiv.org/abs/2406.15769)
- **FBDetect** (Meta, SOSP 2024) detects regressions as small as 0.005% across about 800,000 time series. [PDF](https://tangchq74.github.io/FBDetect-SOSP24.pdf) (from the earlier report; detector internals not re-checked here)
- **Online localized conformal prediction** treats temporal shift separately from localization. [arXiv 2605.05497](https://arxiv.org/html/2605.05497v2) (preprint)

### Inferences
- **Explicit resets still pay off** even though SAOCP and DtACI adapt on their own. Deploys are **known timestamps**, from Kubernetes rollout events or image digest changes. A known, external change point is the best case for an explicit reset, and it avoids the lag adaptive methods need to "notice" a shift.
- **The contribution is the gating, not the detector.** Reset only when the *efficiency* signal shifts, not on traffic-volume changes. That makes the detector choice secondary.
- **Recommended detector:** Run a one-sided two-sample test (Mann–Whitney or KS, or a permutation test on the median ratio) of CPU-per-request in a pre-deploy window (for example 24–72 hours) against a post-deploy window (for example 2–6 hours). Add CUSUM for non-deploy drift.
- **BOCPD and ADWIN** suit unlabeled change points. They are optional and make reasonable ablations.
- **Restart rule:**
  1. Reset α_i to the stratum-pooled value, with a widened margin for one "burn-in" block.
  2. Re-seed the calibration set from the stratum pool, CPTC-style, so the workload borrows calibration from the regime "freshly deployed workload."
  3. Truncate or down-weight the forecaster's pre-deploy history, or rescale it by the efficiency ratio. Rescaling is cheaper: post = pre × (new CPU per request / old CPU per request), which preserves the seasonal shape.
- **Ablations:** no reset (plain ACI); SAOCP or DtACI (adaptive, no detector); reset on raw-usage drift (expected to fire falsely under traffic surges); and reset on efficiency drift (proposed). Measure coverage in the 0–48 hours after a deploy, false-reset counts under synthetic traffic surges, and node-hours.

### Gaps
- I did not find a paper that explicitly resets ACI at **externally known** change points, such as deploys. Searches suggest this is unaddressed, but that is not confirmed.
- I did not retrieve which detector FBDetect uses.
- I found no systems paper comparing CUSUM, BOCPD and ADWIN on container metrics.

## Q6. Recommended minimal design and ablations

### Takeaway
The recommended design is a cheap per-container quantile forecaster, pooled-then-per-workload one-sided ACI per horizon bucket, deploy-gated efficiency-drift resets, and joint residual-resampled scenarios with a node-level conformal (CPP-style) offset consumed by the planner. Every component has a citable precedent, and the novelty stays in the joint planner and the drift gating, as the earlier report recommends.

### Cited Findings
- Accuracy and decision utility are misaligned, and the quantile level is the critical lever. [CloudCons, arXiv 2606.13513](https://arxiv.org/html/2606.13513)
- ACI on top of ARIMA or Chronos gives about 0.4 pp compliance gaps in autoscaling. [BACC, arXiv 2606.20575](https://arxiv.org/abs/2606.20575)
- A persistent previous-day forecast was good enough for production at Azure. [Seagull](https://ar5iv.arxiv.org/html/2009.12922)
- CPP turns the planner's chance constraint into a quantile constraint with a posteriori conformal guarantees. [arXiv 2402.07407](https://arxiv.org/abs/2402.07407)
- AcMCP gives per-horizon online coverage with delayed feedback. [arXiv 2410.13115](https://arxiv.org/abs/2410.13115)
- Per-regime calibration (CPTC) and strongly adaptive OCP (SAOCP) are the change-point-aware conformal baselines. [arXiv 2509.02844](https://arxiv.org/abs/2509.02844); [arXiv 2302.07869](https://arxiv.org/abs/2302.07869)

### Inferences
**Minimal design (in pipeline order)**

1. **Forecaster.**
   - **Primary:** a weekly-analogue or seasonal-naive median per container per 6-hour block, scaled by forecast traffic if available.
   - **Secondary:** a global quantile LightGBM at τ ∈ {0.5, 0.8, 0.9, 0.95, 0.99}.
   - Use 5-minute data aggregated to a block statistic: the block's p95 of 5-minute usage.
2. **Per-workload marginal calibration.** Use a one-sided normalized score, a Mondrian-pooled warm start by (workload class, horizon bucket), and per-workload ACI with tuned or clipped γ. Conformal PID is an optional upgrade. The output is a calibrated request candidate r_i,b(α_i), the per-workload shortfall control that the SLO depends on.
3. **Joint scenarios.** Use S ≈ 200–1,000 scenarios per block, built from the medians plus joint residual vectors drawn by day-block bootstrap across all workloads, which is an empirical copula.
4. **Planner (the contribution).** Solve chance-constrained temporal bin packing with a node-overflow probability of at most ε over the scenarios. Each request is at least its own calibrated marginal floor, or a per-workload shortfall budget applies. Minimize node-hours plus churn.
5. **Node-level conformal offset.** Online ACI on the node-overflow indicator adjusts the effective ε so that the realized overflow rate tracks the target. This is the cluster-level guarantee, and it is long-run, not finite-sample.
6. **Drift gate.** At each deploy event, test CPU-per-request. On detection, reset ACI to the stratum pool, rescale the history by the efficiency ratio, and use one widened burn-in block.
7. **Censoring.** Flag usage ≥ 0.95 × limit as censored, use a censored quantile loss, treat a capped sample as a miss when request == limit, and report the censored fraction.

**How the planner should consume uncertainty.** Use marginal quantiles as per-workload **floors and SLO constraints**, and joint scenarios for **packing feasibility**. Report "sum of marginal quantiles" as the independent-rightsizing baseline. The gap between the two is the measured value of complementarity, which is the headline number.

**Baselines reviewers expect**
- **Forecasters:** seasonal naive and weekly analogue; AutoETS; quantile LightGBM; DeepAR or PatchTST; Chronos-Bolt or Chronos-2 zero-shot. TimesFM 2.5 is optional.
- **Margins:** a fixed quantile (p95 or p99); a fixed 15% buffer (CAST-AI-like); split conformal or CQR (RSR-like); plain ACI (BACC-like); DtACI or SAOCP; and AcMCP for multi-step (optional).
- **Joint:** a sum of marginal quantiles; a Gaussian sum approximation in the style of Cohen et al.'s chance-constrained packing; a Gaussian copula; and the joint empirical bootstrap (proposed). Include an oracle with perfect foresight.
- **Drift:** no reset; reset on raw-usage change; Humas-style retrain; and the efficiency-gated reset (proposed).

**Ablations (in priority order)**
1. Joint scenarios against the sum of marginal quantiles, at matched node-overflow and workload-shortfall rates. This is the main claim.
2. Node-level ACI on or off. Measure realized overflow against the target over time.
3. Per-workload ACI against a fixed quantile against split conformal. Measure coverage CDF across workloads, width, and resize churn.
4. Drift reset variants. Measure coverage and node-hours in the 0–48 hours after a deploy, and false resets under synthetic traffic surges.
5. Forecaster swap: seasonal naive against GBM against Chronos. The expected outcome, and a robustness claim, is a small decision-level difference.
6. Mondrian pooling against per-workload-only calibration for short histories (under 7 days).
7. Handling of censored samples.

**Metrics.**
- Coverage per workload (CDF) and per horizon.
- Rolling coverage around deploys.
- Node-overflow rate against ε.
- Node-hours at matched shortfall.
- Request churn (resizes per day).
- Forecaster and calibration CPU cost per 1,000 containers.

### Gaps
- I found no empirical evidence on how strongly co-located container CPU residuals are correlated in Google 2019 or Alibaba v2018. That correlation determines how much the joint-scenario approach gains over summed marginals, and it should be measured first as a pilot.
- I could not establish the actual guarantees for nested two-level ACI (workload and node). Each level's long-run guarantee holds on its own indicator, but their interaction has no established theory.
