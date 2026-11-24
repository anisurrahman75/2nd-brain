# Review of traffic selection and forecast cadence

An external review discussed the proposal in two rounds. These are design suggestions awaiting experiments.

## Where apparent gains can come from

Selecting traffic separately for each workload, resource and lead time can fit random errors when few independent reports have closed. First test the incremental traffic signal with fixed margins. Use earlier periods for model development and selection, a later period for calibration and untouched future periods for evaluation. Report the distribution of paired differences across workloads. If using a pooled default, define when a workload earns its own rule before final testing.

Compare calendar and recent CPU/memory trends with the identical predictor plus forecast RX/TX. Repeat with whole-day blocks of traffic deviations reassigned across comparable days to disrupt workload alignment while preserving within-day patterns. Only use data available at issue time. A gain under this control warrants checking for shared seasonality, broad demand signals or leakage. Supplying measured future traffic in a separate diagnostic can reveal whether traffic prediction is the bottleneck. Throttling and failed requests can distort that diagnostic.

## Two comparisons

1. At the same issue time, give predictors identical history and score their forecasts over identical future hours. This tests the value of traffic.
2. Across a calendar month, score the frozen monthly plan and the sequence of weekly updates. This tests the operational value of revising advice with fresher evidence.

The review suggested a seven-day memory pilot with roughly 30 workloads and eight weeks per workload. Treat those figures as a feasibility sketch. Both CPU and memory are already study targets. Report them separately and assess request shortfalls independently of OOM incidents, which also depend on limits and node pressure. Eight weeks alone cannot validate repeated full-month forecasts with a 30-day lookback.

Before final evaluation choose the smallest meaningful reduction in reserved capacity and an acceptable shortfall frequency and severity. Compare paired held-out outcomes with workload-level uncertainty. Keep a simpler model if traffic adds little and investigate where the signal fails. Translate capacity into cost only when billed resources change.

## Follow-up evaluation of the revised proposal

In a second round, the review rated the research potential moderate and submission premature. Its main concern was data adequacy. Count eligible workload-weeks with aligned RX/TX, CPU, memory and contemporaneous requests before choosing the evaluation cohort. Record OOM-event coverage separately for service-impact analysis. Existing collection and CODEF measurements do not evaluate the proposed predictor.

The review proposed a low-cost pilot on one trace with a seven-day horizon, fixed margins and memory as the first target. Compare resource trends alone, trends plus forecast traffic, and trends plus day-block-shuffled traffic. Compare requested GiB-hours at a matched shortfall frequency and report severity alongside, or plot the full tradeoff. Report paired uncertainty and sensitivity to influential workloads. A gain indistinguishable from the shuffle control weakens the signal claim. Sparse data leaves the question unresolved. Test weekly refresh against a frozen month once full monthly holdouts are available. This pilot recommendation leaves CPU and memory in scope for the full study.
