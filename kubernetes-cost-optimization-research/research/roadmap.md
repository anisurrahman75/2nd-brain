# Roadmap for the workload prediction study

1. Build one aligned, timestamped workload series from pod RX/TX, container CPU and working set, requests and replica counts. Verify units, workload ownership across pod recreation, counter resets and coverage. Export dated snapshots for the longest lookback and multiple future calendar months.
2. Produce a frozen next-week forecast with the same-hour-last-week baseline. Compare a static headroom rule, a resource-history model and its traffic-aware variant on identical future weeks for the pilot, then repeat at calendar-month cutoffs. Score CPU and memory separately.
3. Generate the first operator report with timed increase, hold or reduction advice and an evidence record. Run weekly and monthly schedules together from the same telemetry. After each forecast period closes, score the issued forecast, record which actions were applied, and test feedback-calibrated headroom against fixed headroom.
4. Replay selected schedules, check workload performance and measure released core-hours and GiB-hours. Translate to monetary savings only with evidence of changed billable usage.
5. Write up reproducible comparisons, including workloads where traffic or feedback did not help. The [draft](../paper/draft.md) defines the questions and the [status](../memory/status.md) identifies the current task.
