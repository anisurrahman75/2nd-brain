# Public-data CPU backtest

Source: [CODEF Kubernetes experiments, v1](https://doi.org/10.5281/zenodo.19005332).
This experiment uses worker CPU utilization calculated as 100 minus Idle.
It uses each eligible CSV's first 75% of time-ordered samples to calculate
a p95 threshold with 25% relative headroom, then tests the last 25%.
Eligible files have Time and Idle columns and at least 60 valid time points.
Median sampling intervals by eligible file range from 5 to 30 seconds.

- Eligible CSV series: 29.
- Held-out samples: 4581.
- Samples exceeding the threshold: 53 (1.16%).

Some source files may cover overlapping runs. These sample counts are descriptive.
This worker-level exercise measures headroom violations in short controlled runs.
It does not measure pod rightsizing, cloud savings, or 7-, 10-, and 30-day performance.
