# Synthetic validation of one-report CPU shrinkage

This offline experiment asks whether one closed workload report helps select next week's CPU schedule, and whether an equally fresh report from another workload gives the same benefit. All inputs and outcomes are synthetic.

## Reproduce the study

From this directory, run with Python 3 and the standard library. The host needs timezone data for America/Los_Angeles.

```sh
python3 -m unittest
python3 run.py
python3 run.py --config large
```

The default uses 8 independent seeds, 6 development workloads and 6 evaluation workloads per seed, and 2,000 bootstrap draws. The larger configuration uses 48 seeds, 24 workloads per cohort, and 10,000 draws. Both start at seed 20261124. Use `--first-seed` to change the seed range and `--heterogeneity` to set the maximum strength from 0 to 1. Each run writes one JSON file under `results/`. It includes the settings, source and generated-input hashes, individual seed estimates, and bootstrap summaries. The reference resource profile must be CPU (the default).

## Generator and known ground truth

Each workload has one fully observed replica. Its generated hourly CPU peak also represents a constant demand over that hour for the volume calculation. The weekly baseline is 0.45 normalized CPU with a small random weekly offset. Demand includes a diurnal cosine peaking at 14:00 Pacific, a weekday increment, hourly noise, and independent burst opportunities (12% per hour, adding 0.07–0.27 CPU). Development and evaluation have separate random streams. Scenarios reuse the same draws where possible so differences between trend strengths can be paired.

| Scenario | What the generator makes predictable |
|---|---|
| Homogeneous | All identities have the same demand law. Independent sampled weeks can still have different hindsight winners. |
| Heterogeneous | Half the identities rise and half fall by 0.055 CPU × strength each week. The sign persists into the evaluation week. The study compares zero, half, and full configured strength. |
| Freshness only | Every workload in a cohort receives exactly the same shocks. After the development period the level falls by 0.065 CPU per week. Closed reports can reveal fleet drift. Identity contains zero incremental information. |
| Nonstationary own history | The heterogeneous fleet follows its original trends through the first report. In the scored week each trend reverses one step. |

The trend sign and shared-shock structure are known by construction. As a separate diagnostic, the evaluator scores all 12 candidates on the realized held-out week and records each workload's hindsight winner and whether it differs from P. A sampled winner depends on bursts and noise as well as the trend.

## Issuing, scoring, and uncertainty

Development uses week 0 to forecast week 1 and gives each workload's closed score vector equal weight in P. Evaluation uses week 1 to forecast week 2 with a common starting request of 0.5. Every method starts at P. The harness checks exact equality of E and P's policy, hourly schedule, and full closed score. Only after week 2 closes does the selector use its report to issue week 3. Changes include the transition from the previous schedule's last request. Results below refer to week 3.

The local harness adapts generated arrays to the reference `Week` type and mirrors the cold-start assignment embedded in the reference replay loop. It imports F0, the 4 quantiles × 3 block counts, the score and pooled selection functions, and the replay's `decide` routine. This gives E its registered two-report prior, 5% shortfall target and change penalty of 0.005. Q-grid and Q-cont both use step size 1. Pooled-refresh uses all closed evaluation reports. Matched-unrelated uses one other known family chosen on pre-report size and exposure, with ties resolved by ID. All exposures are 168 hours, so only size can distinguish donors.

For each independent seed we aggregate paired outcomes across its evaluation fleet. Capacity reduction is the difference in reserved CPU-hours divided by the comparator's reserved CPU-hours. The harm measures are the difference in shortfall frequency, the margin (method volume − 1.10 × comparator volume) per observed instance-hour, and extra schedule changes per workload-week. A negative volume margin is compatible with identical positive shortfall volumes. The JSON reports these contrasts for every method versus P and for E versus each freshness control.

The estimates are equal-weight means across seeds. Two-sided 95% percentile intervals resample whole fleets by seed with replacement, preserving all workload, method and scenario pairings. The JSON also gives one-sided 95% upper bounds for comparison with the paper's harm limits (+1 percentage point, zero volume margin, +1 change). The 5% shortfall target applies to estimated risk at selection time. Held-out frequency is measured separately.

## Synthetic results from the default run

E and P agreed exactly at cold start in all 240 workload-scenario evaluations. After one report, E and both freshness controls had identical outcomes on every shared-drift seed. Relative to P, all three reserved 1.89% more capacity on average and reduced shortfall by 0.52 percentage points. This control detected no false personalization benefit.

Each entry below is a mean [two-sided 95% bootstrap interval]. The volume column is scaled by 1,000 for readability.

| Scenario | E capacity reduction vs P (%) | E shortfall (%) | Excess shortfall vs P (pp) | Volume margin × 1,000 | Extra changes |
|---|---:|---:|---:|---:|---:|
| Homogeneous | -0.30 [-1.97, 1.33] | 3.08 [2.38, 3.65] | 0.14 [-0.35, 0.78] | -0.07 [-0.31, 0.23] | 0.04 [0.00, 0.12] |
| Heterogeneous, half strength | -1.53 [-2.86, -0.23] | 2.99 [2.29, 3.63] | -0.36 [-0.79, -0.02] | -0.32 [-0.56, -0.15] | 0.04 [0.00, 0.12] |
| Heterogeneous, full strength | -1.10 [-2.88, 0.79] | 2.64 [2.13, 3.26] | -0.73 [-1.25, -0.24] | -0.56 [-0.89, -0.28] | 0.00 [-0.12, 0.12] |
| Freshness only | -1.89 [-5.66, 0.00] | 1.26 [0.15, 3.05] | -0.52 [-1.56, 0.00] | -0.31 [-0.84, -0.00] | -0.25 [-0.75, 0.00] |
| Reversed trend | -1.10 [-2.88, 0.79] | 3.86 [3.22, 4.34] | 0.42 [-0.14, 1.28] | 0.09 [-0.30, 0.69] | 0.00 [-0.12, 0.12] |

The predicted increase in capacity gain with heterogeneity did not appear. The paired full-strength minus homogeneous difference was −0.80 percentage points [−1.90, +0.38]. Realized hindsight disagreement with P was 54%, 46%, and 63% at zero, half, and full strength. Even independent workloads with the same demand law often had different realized best settings.

E's mean shortfall ranged from 1.26% to 3.86%, below the 5% target throughout, with the widest gap under shared downward drift. Reversal left capacity unchanged relative to the persistent-trend scenario because the issued schedules and exposure were identical. It changed the excess shortfall from −0.73 to +0.42 percentage points. Its one-sided upper bounds exceeded both the frequency limit (+1.18 pp) and the volume limit (+0.000606 normalized CPU per observed hour).

None of these simulated fleets met the paper's 5% capacity-reduction criterion. The intervals describe variation across eight synthetic seeds under these demand laws. The shared-shock case checks exact cancellation in a restrictive null, and the burst process and trend strengths limit generalization.

[Default synthetic results, including Q-grid, Q-cont and both freshness comparisons](results/small-h1-s20261124.json)
