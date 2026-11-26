# Weekly CPU request schedules after one workload report

**Status.** Proposed experimental protocol, 2026-11-25. No predictor, capacity or service outcome in this plan has been measured. This document governs the main paper. The [earlier forecasting design](weekly-prediction-algorithm.md) provides background for traffic and monthly extensions.

## 1. Question and claim

At the start of a week, a recommender chooses a CPU request for each time block of a workload’s next seven days. Can one completed weekly report help it reserve less CPU than a policy selected from other workloads, at comparable shortfall risk and change cost? The Google confirmatory result is at **k = 1** completed report. At cold start (k = 0), the proposed selector E must reproduce the pooled policy P exactly.

There are two possible explanations for an improvement. All workloads might benefit from fresher information, or this workload’s own mistakes might predict its future needs. Compare E with a refreshed pooled policy and a matched other-workload control before attributing an effect to personalization. The primary outcome is reserved capacity on observed trace exposure. Monetary savings require a separate change in billable resources.

## 2. Protocol register

These are author-chosen pilot defaults. Log any pilot-driven changes with their reasons. Date and freeze the entire table, extraction query, cohort rules, code revision and analysis script **after the pilot and before examining any confirmatory outcomes**. Estimate priors only from eligible development data available at the issue time. Keep pilot and confirmatory results separate.

| Choice | Primary value and interpretation |
|---|---|
| Cells and clock | Pilot a, development b–c, confirmation d–h. Day 0 begins at 600,000,000 µs; timestamp zero describes pre-trace state. Seven-day lookback and 168-hour horizon. Development issue day 7, close day 14. Confirmation issues days 14 and 21, closes days 21 and 28. |
| F0 observations and bandwidth | One historical observation per eligible instance-hour, its maximum observed five-minute mean CPU. Equal base weight per instance-hour. Calendar kernel bandwidth b = 1 in the distance units of §4. |
| Recent level | Median signed residual of the last 24 hours against a calendar-weighted median from the preceding six days (§4). Apply as a constant shift across the horizon. |
| Schedule grid | Quantile τ ∈ {0.80, 0.90, 0.95, 0.99}. K ∈ {1, 2, 4} equal blocks per trace day, aligned to trace midnight. Round block maxima up to 0.0001 normalized CPU units in Google. For Kubernetes replay use a separately documented cores mapping and round up to 1 millicore. |
| Decision cost and target | Shortfall target ε = 0.05 of observed instance-hours. Cost = normalized reservation + γ × changes, γ = 0.005. One extra schedule change costs the equivalent of 0.5% of that collection’s p95-based weekly capacity scale. |
| Prior, tracker, weighting | E prior strength n₀ = 2 workload-weeks. Q step η = 1.0. Pooled frequency and cost are arithmetic means of per-collection weekly scores, one vote per eligible collection. This prior describes a typical workload; the primary outcome separately measures fleet capacity. |
| Coverage and eligibility | At least 90% observed CPU duration over reconstructed running time per collection-week, for lookback and outcome separately. At least one observed instance-hour in each historical trace day, a positive usage scale, and a known common initial request at the first issue. Primary frequency uses every instance-hour with positive observed time. Recheck using only fully observed hours. |
| Success, E versus P | Capacity reduction point estimate ≥5%, two-sided 95% interval excludes zero on the beneficial side. Upper one-sided 95% bounds for E’s excess harms must be ≤1 percentage point in shortfall frequency, ≤0 for V_E − 1.10 V_P (aggregate shortfall volume), and ≤1 additional change per collection-week. |
| Personalization and equivalence | Require positive capacity benefit over each freshness control with the same harm limits for a personalization claim (§8). Q-grid versus E equivalence band ±2 percentage points of capacity reduction relative to P, with direct harm comparisons in both directions. |
| Reproduction | Deterministic tie order: higher τ, then smaller K for equal objective values. Fixed seed 20261124 for randomized analyses; 10,000 paired bootstrap draws. Save input hashes, thresholds and the exact cell assignment. |

The margins express operator tradeoffs and carry no universal safety interpretation. Five percent means 50 units released per 1,000 reserved unit-hours. One percentage point permits ten additional shortfall hours per 1,000 observed instance-hours; 10% more volume permits one additional unit-hour when baseline shortfall is ten. Use pilot dispersion to estimate the minimum detectable capacity effect and attainable precision for each harm endpoint at the planned sample sizes. Show sensitivity to large collections and week-wide shocks. A single pilot cell cannot estimate independent cell or time variation reliably. If precision is inadequate, revise the scope before confirmation or report an inconclusive result.

## 3. Google extraction and audit gate

The source is eight Borg cells in May 2019. A workload is one job collection, and the schedule proposes a common per-instance request. CPU is in normalized trace units. Day boundaries and common issue times are measured from **t = 600 seconds**, Wednesday 1 May 2019 at 00:00 PDT. Timestamp zero initializes pre-trace state and contributes no observed duration. Convert an event at t microseconds to that civil instant plus (t − 600,000,000) microseconds. For F0's hour of day and Saturday/Sunday indicator, convert that instant to the documented local timezone: a/c/d use `America/New_York`, b/f `America/Chicago`, e `Europe/Helsinki`, g `Asia/Singapore`, and h `Europe/Brussels`. Repeat the feature calculation in PDT for all cells as a sensitivity check, keeping issue times and block boundaries identical. [Trace manual](https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view) · [Google trace description](https://github.com/google/cluster-data/blob/master/ClusterData2019.md) · [Schema](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto) · [Example queries](https://github.com/google/cluster-data/blob/master/clusterdata_analysis_colab.ipynb)

| Input | Extraction rule |
|---|---|
| Per-cell `collection_events` | Identify jobs from `collection_type`, exclude alloc-set records to avoid counting a reservation alongside its tasks. Retain job tasks running inside allocs and label their membership via `alloc_collection_id`. Preserve `vertical_scaling` as known at issue time for stratification, with unknown as its own category. |
| `instance_events` | Key instances by cell, `collection_id`, `instance_index`; use `time`, event type and `machine_id` to reconstruct running episodes, including eviction and reschedule. Reconstruct the last valid effective `resource_request.cpus` from request-bearing events available by cutoff. Handle missing-event flags and tied conflicting updates as unknown. At first issue require all running instances to have the same known request and at least one running instance. Report exclusions for heterogeneity and missing state. Subsequent simulated requests follow each method’s own path. |
| `instance_usage` | Join `collection_id`, `instance_index`, `machine_id` and overlapping running episode. Read `start_time`, `end_time`, `average_usage.cpus`. Preserve measured zeros, exclude null or invalid CPU. Deduplicate identical rows; quarantine conflicting overlaps. Primary analysis uses windows of exactly 300 seconds fully within a running episode. Split their duration at hour and schedule boundaries, assigning the window mean to each piece. Report excluded nonstandard windows and repeat using valid shorter windows with their actual duration. |
| Exposure | Denominator for coverage is reconstructed running duration, with gaps of unknown running state reported separately. Numerator is union duration of valid usage windows during that time. Apply eligibility at each issue using known history; record subsequent attrition separately. Use the same surviving paired cohort for method comparisons, and report its share of jobs and CPU exposure. |

**First gate — per-cell eligibility funnel.** With BigQuery access, first reproduce van Loo et al.’s counts under their single-cell population and duration rules (48 jobs spanning their analyzed trace and 85.3% in the 0–1,000 s bin). Record any disagreement and the filter or denominator responsible before applying our rules. For every cell publish total jobs, observed spans ≥28 days with censoring flags, jobs eligible over days 7–28, distinct identifiable job families and unknown-family jobs, observed instance-hours and normalized CPU usage integrated over those hours. Count available family donors and unrelated donors at issue, and distinct rounded schedules among the 12 candidates on lookback data. A job can qualify for days 7–28 without spanning 28 days. Release only eligibility and input diagnostics from confirmatory cells before protocol freeze. Keep policy outcomes sealed. [One-cell characterization](https://doi.org/10.5220/0011080300003200)

**Second gate — extraction audit.** On the pilot cell, inspect the actual table schemas, tied events, null fields, interval lengths, duplicates, migrations and active-request distributions. Manually trace one rescheduled instance. Reconcile distinct instance time before and after the join; coverage above 100% or unexplained many-to-many expansion blocks the pilot. Publish counts excluded at each rule and counts with a full lookback and evaluable week. Missingness can selectively hide shortfalls; include a coverage sensitivity. Absence of linked traffic, latency or actual billing fields limits the public-trace claims.

## 4. Fixed resource forecaster and request schedule

At issue time t, form H from the previous 168 hours only. For instance j and hour a, let x(j,a) be the maximum valid interval mean CPU in that instance-hour. For target hour h define d(h,a) as circular hour-of-day distance divided by 12 plus 1 when their local weekday/weekend types differ. Each observation receives weight exp(−d/b). Define Qτ(h,S) as the smallest observed x whose cumulative normalized weight in set S reaches τ; this also specifies ties. Multiple observed replicas contribute separate samples because the target is one shared request across instance-hours.

Let B be the first 144 hours of H and D the final 24. For each observed (j,a) in D, compute x(j,a) − Q₀.₅(a,B). The unweighted median of those residuals is δ (mean of the two middle values for even counts). The F0 recommendation for h is max(0, Qτ(h,H) + δ). Abstain and log when history is ineligible; retain the current request. For each policy π=(τ,K), take the largest hourly recommendation in each block and round up. Count actual changes, including the boundary from the previously issued request. K counts blocks, so identical adjacent blocks incur no change. Archive all 12 schedules, their issue time and the exact starting state before observing outcomes.

**Extension.** Compare F0 with a traffic-deviation variant only on aligned traces with enough history. Freeze both forecasts at issue time. Fit any traffic-to-CPU mapping on earlier data and compare against F0’s existing seasonal and recent-level terms. Collector RX/TX, Alibaba call rates, CPU requests and memory usage have different meanings. Memory, traffic and calendar-month reports remain secondary studies.

## 5. Closed-report scoring

For observed interval pieces i, let uᵢ be the measured CPU, rᵢ the issued per-instance request and Δtᵢ the observed duration in hours. Score alternatives from the issuing learner’s archived starting request.

| Quantity | Definition |
|---|---|
| Reserved R | Σ rᵢ Δtᵢ across observed instances |
| Frequency f | Fraction of observed instance-hours containing any uᵢ > rᵢ |
| Volume V | Σ max(0,uᵢ − rᵢ) Δtᵢ. Also report conditional p95 excess on intervals with excess. |
| Cost c | R/s + γ × changes. Scale s = unweighted empirical p95 of lookback x × total observed instance-time in the scored week. A zero scale makes the score ineligible. Requests and schedules are frozen before this outcome-dependent exposure is known. |

**Weekly cutoff.** Primary outcomes mature when valid measurements arrive. Split a window crossing the cutoff between the two weeks and score all 300 seconds against each week's issued request for R, f, V, exposure and conditional excess. Report close-time-only scores alongside the primary, with the duration excluded at close. Freeze forecasts, development priors, feedback vectors, shrinkage updates and schedules using only measurements available at their cutoff.

**Worked exposure example.** In one hour, collection A has two instances observed throughout, each using 0.4 with a 0.5 request. B has one instance observed for only six five-minute intervals, each using 0.6 with a 0.5 request. A contributes R=1.00, f=0, V=0. B contributes R=0.25, f=1, V=0.05. The two-collection mean f is 50%; pooling the three observed instance-hours would give 33⅓%. Total reservation is 1.25 unit-hours. The example illustrates one hour; eligibility is evaluated over a week.

For fixed p>1, r+p(y−r)₊ equals y plus p times pinball loss at quantile 1−1/p. That identity motivates separating reservation, frequency, integrated severity and changes. It supplies no guarantee for E.

## 6. Decision rules and controls

From the development issue, compute f_pool(π) and c_pool(π) for each policy using the weighting in §2. Select the feasible policy with lowest estimated cost, breaking ties in the stated grid order. P’s feasible set uses f_pool ≤ ε. If empty, choose lowest pooled frequency, then lowest cost, then grid order. Call the result π_P.

For E with k completed eligible reports, estimate each policy’s frequency and cost separately using (n₀ × pooled estimate + sum of own closed-report scores)/(n₀+k). Choose lowest estimated cost among policies with estimated frequency ≤ ε; fall back to π_P if none qualify. Log all fallbacks and achieved risk. Record which candidates actually give distinct schedules after rounding. Every policy used in a decision must have a prior and a valid score on the same feedback cohort.

| Method | First issue and update |
|---|---|
| P | Use π_P throughout. The fixed setting still produces fresh forecasts each week. |
| E; E-fixedK | Initialize at π_P. Apply the shrinkage rule over the full grid, or over τ with K fixed to P’s choice. E=P at cold start is a harness assertion. |
| Pooled-refresh | Initialize at π_P. For the update replace each own score in E with that week’s equal-collection mean score from closed reports in the same cell, retaining n₀ and all other rules. Issue one shared setting per cell. Use all reports eligible when they close, without filtering for future survival. |
| Matched unrelated collection | Initialize at π_P. For each target use a different collection’s score vector from the same cell and closed week in E’s update. Match on pre-update-week log lookback p95 CPU and log observed instance-time. Standardize both using development means and standard deviations, omit zero-variance dimensions, minimize squared distance, break ties by smallest collection ID. Match with replacement among eligible donors from known, different families, excluding self, siblings and ambiguous identities. Record distance and reuse. If none exists use π_P and log. This gives equally recent, workload-specific evidence from a different workload. |
| Related execution | Use the most recent eligible closed score vector from a different collection ID in the same cell with the same known user and logical job name. At equal closing time prefer the nearest pre-week size/exposure match, then lowest ID. A common non-sentinel parent identifies related siblings for exclusion but alone does not establish the same logical job. Record score age and repeat on same-week donors for equal freshness. |
| Small matched-peer pool | Apply the unrelated donor rule and distance above; take the equal-weight mean score vector of the nearest three eligible distinct families, one nearest donor per family. If fewer exist use those available and record the count. |
| Last week’s feasible winner | Initialize at π_P, then use E with n₀=0 on completed reports. This isolates shrinkage from simply picking last week’s winner. |
| Q-grid; Q-cont | Initialize a continuous internal state q at P’s τ and keep P’s K. Update q ← clip(q + η(f_issued−ε), 0.80, 0.99) after each eligible week. Q-cont issues q; Q-grid issues the nearest grid quantile, breaking midpoint ties upward. Both retain their own **unrounded** state and observe their own issued frequency. |
| External references | Same-hour-last-week (repeat last week’s hourly median across instances), static lookback p95 and p99, VPA-style target captured at issue, and the Autopilot-style moving-window selector. The implemented comparison uses the same one-week budget as the other methods. The separate cost-based Autopilot model discussed below uses an ensemble. Use identical cutoffs, exposure and initial requests. Pin versions, parameters, normalized-unit mapping and deviations from upstream before comparison. Label adaptations. |
| O | Retrospective reference: select the best fixed feasible grid policy for each collection over the entire common scored interval by mean weekly scores, replaying each candidate’s own path. Use P’s ordering for an empty feasible set. An adaptive policy can outperform O. |

**Identity at issue time.** Own history means an earlier closed report of the same (cell, collection ID). A prior execution has a different ID even when the program name matches. Use only `collection_events` metadata and completed reports available at issue. Within a cell, group collections linked by the same nonmissing (`user`, `collection_logical_name`) or by a documented parent/child or shared non-sentinel `parent_collection_id`. Count connected groups as family proxies and report missing or conflicting keys separately. Apply the same shrinkage and feasibility rule to each substituted donor vector. With no eligible donor use π_P and log the fallback. Report results on the full paired cohort and on the subset with donor support. Repeat inference with job families as resampling units to assess dependence.

The two primary freshness controls and E evaluate feedback from the same first issued policy in the confirmatory comparison. In longer runs, preserve the issuing policy’s actual starting state in each score archive. Current decisions see only reports whose outcome windows have closed. Record how much gain comes from the largest collections.

## 7. Splits, clocks and collection

| Stage | Information available |
|---|---|
| Pilot | Use only cell a outcomes for iteration. For an internal dry run split its collections by stable ID parity into provisional development and pilot cohorts. Keep the production day-14/day-21 clock. Never include a pilot result in a confirmatory estimate. |
| Confirmatory | Compute priors from b–c reports issued day 7 and closed day 14. On d–h, issue at day 14 with k=0. When that week closes on day 21, update and issue with k=1. Day 28 closes the sole confirmatory personalization outcome. All cells share issue instants; seasonal features use local civil time. |
| Retrospective cross-cell transfer | Separately label any day-7/14/21 analysis at k=0,1,2 using transferred development priors whose source outcomes had not yet closed at the first test cutoff. Report overlap explicitly. Restrict alternative n₀ and η values to this exploratory analysis. |
| Other evidence | Alibaba v2018 (8 days) and microservices v2022 (13 days) cannot provide a seven-day lookback plus a complete seven-day test. On collector data verify raw retention and continuity before adding successive weekly or calendar-month evaluations. Keep parallel monthly plans frozen when weekly advice is refreshed. |

## 8. Confirmatory estimands and inference

The target is performance **conditional on the five named confirmatory cells and this test week**. Treat a cell as one deployment environment. For method X compute in each cell the ratio of total X reservation to total P reservation over the paired eligible collections. Average the five ratios with equal cell weights. The primary reduction is one minus that average. Report cell-level effects, a leave-one-cell-out range, the equal-collection mean as secondary, and each cell’s share of exposure.

For harms, first compute cell-level frequency from total shortfall hours / total observed instance-hours, volume as total V divided by total observed instance-time, and changes as mean changes per collection-week. Average each quantity equally across cells. This standardizes volume across differently sized cells; publish raw integrated totals alongside it. Bootstrap paired collections within each fixed cell, keeping method vectors together and recomputing ratios. Use percentile intervals; state that they describe variation across collections conditional on realized fits, controls, cells and week. Donor reuse and shared history induce dependence. Repeat the matched-control analysis with alternative nearby donors and show per-cell results. A narrow interval cannot establish performance in an unseen week.

1. **Primary, k=1.** Test E versus P using the joint success criteria in §2. Require every harm gate to pass; if any interval is too wide, report the decision as inconclusive.
2. **Personalization, fixed sequence.** Only after primary success, test E versus pooled-refresh, then E versus matched-other, stopping confirmatory inference at the first failed gate. For each contrast replace P by that comparator in the capacity ratio and harm tests. Require the beneficial lower endpoint of the two-sided 95% capacity interval to exceed zero. Attribute improvement to own-history feedback only if both pass.
3. **Mechanism and secondary analyses.** Compare E with the last-week winner, Q-grid versus E-fixedK, E-fixedK versus E, and Q-cont versus Q-grid. Compare the related-execution and three-peer rules on matched exposure and report family support and donor age. For descriptive equivalence, require the two-sided 95% interval for their difference in capacity reduction relative to P to fall inside ±2 points, and the direct one-sided harm bounds in both directions to pass. Prespecify any further inferential family before testing. Other methods, ε/γ sweeps, shortfall curves, scale sensitivities and memory are descriptive. If reporting recovery against O, use a common interval and cost metric, publish numerator and denominator, and suppress unstable ratios.

## 9. Pilot deliverable and decision gate

Produce this table for the isolated pilot before fitting anything to confirmation. Archive counts even when gain is zero.

| Pilot output | Decision it informs |
|---|---|
| Eligible collections and observed unit-/instance-hours, gaps, event exclusions, survival across issues | Is the cohort measurable and representative enough for the claim? |
| Distinct schedules after rounding, feasibility crossings, cost-rank reversals, fallback rate | Can one closed week actually change a choice with n₀=2? |
| Fraction changing policy and fraction changing the actual request schedule: E vs P, pooled-refresh and matched-other | Is the signal workload-specific or shared drift? |
| Paired capacity, frequency, volume, change count and uncertainty; detectable effect versus the chosen margins | Can the design distinguish a useful gain from noise at tolerable risk? |
| Contribution of largest collections, estimates after removing the largest 10% by prior exposure, donor distances/reuse | Is the result driven by scale outliers or poor matches? |

If schedules collapse after rounding or intervals cannot resolve the operational margins, document the issue and adjust the design on the pilot or narrow the claim. A failed threshold on confirmatory data stays a reported result.

## 10. Systems validation and threats

Replay identical offered arrivals under selected P, Q and E schedules on kind or k3s. Randomize run order; repeat 3–5 times per configuration. Pin replicas, node capacity, stress and resource limits. Compare contended request-only runs with no CPU limit and a separate limit-equals-request arm. Record requested and effective resize times, failures, throughput, throttling, p99 latency and errors. Report any time compression and its relation to resize latency.

Borg requests generally acted as runtime limits, with occasional CPU bursting. For a lower candidate request, recorded usage reveals measured excess below the historical cap and a lower bound on total excess. For a higher request, suppressed demand above the old cap is unobserved, so replay cannot establish the benefit of raising it. Reservation arithmetic is observable in either direction; service impact requires the matched replay. Stratify collections by available vertical-scaling setting. Report survivor bias, partial sampling, load skew across instances and the discrepancy between shared Borg requests and Kubernetes container settings. The main trace contains one post-update test week; workload bootstrap intervals cannot measure calendar-time uncertainty. More calendar periods, a prospective workload, and service replay strengthen different claims. Converting reservations to a bill requires changed billed capacity. Joint node planning, drift resets and routing remain outside the main study.

## 11. Prior work, artifact and milestones

E adapts Gupta and Kallus’s Shrunken-SAA to a constrained discrete policy set: mix fleet and own closed-report cost and frequency estimates, then select a feasible schedule. Autopilot is the closest systems predecessor; it already scores alternative resource limits from each job’s historical allocation costs. The contribution under test is the controlled comparison of own versus equally fresh peer evidence. The [prior-work and feasibility review](../literature/one-report-personalization-prior-work/review.md) records the sources checked for each baseline. Gupta and Kallus appeared in Management Science 68(3), 1595–1615. The archived IEEE paper prints the Theta-Scan DOI, 10.1109/CLOUD53861.2021.00054. [Shrunken-SAA manuscript](https://arxiv.org/abs/1906.00255) · [Autopilot](https://research.google/pubs/autopilot-workload-autoscaling-at-google-scale/)

Release extraction SQL, schema snapshot, data-access instructions, eligibility funnel, protocol manifest, seeds, environment versions, hashes, schedule and action ledgers, and scripts to reproduce the primary table. Include a redistributable fixture covering partial hours, migration, sparse events and ties. Test the as-of join, interval conservation, no future-data use, E=P at k=0, own-path change counts and matched-control exclusions. Preserve measured and proposed results separately.

Order of work: eligibility funnel, extraction audit, harness, isolated pilot, dated freeze, confirmation, matched service replay, then venue decision. Middleware 2027 Experimentation and Deployment is a conditional target. Its summer cycle lists abstract registration on **May 28, 2027**, and full submission on **June 4, 2027**. [Official call](https://middleware-conf.github.io/2027/call-for-papers/)
