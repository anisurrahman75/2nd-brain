# Research status

The [paper draft](../paper/draft.md) motivates the one-report CPU comparison. The custom collector and retrospective analyzer exist. The analyzer groups container samples by immediate controller and summarizes pod RX/TX deltas; the six-hour evidence refresh can screen requests. The predictor for weekly and monthly reports, stable workload-level feature table, report archive and error-feedback comparison remain to be implemented. Historical deployment notes are not a live health check.

**Next executable tasks** follow the [paper algorithm plan](../research/design/paper-algorithm-plan.md).

1. The [offline funnel](../experiments/one-report-google2019/README.md#offline-eligibility-funnel) has counted candidates in all eight cells using reconstructed running intervals. With cell-a instance usage, check measured coverage and positive CPU scale against those proxy counts, then measure CPU exposure and distinct schedules. The published single-cell reproduction is still pending. Keep confirmatory policy outcomes sealed.
2. Audit extraction on the pilot cell. Verify the trace origin, local calendar, event-to-usage joins, effective requests, interval conservation and coverage.
3. Build the replay harness. Freeze weekly schedules, maintain per-method histories, check the cold-start equality, and compare own evidence with pooled and matched-peer evidence. Run the isolated pilot before freezing the confirmatory protocol.

The [CODEF result](../experiments/codef-cpu/results/codef-19005332/result.md) is a short worker-CPU baseline. The routing experiment is a network fixture. The [VM survey](../research/surveys/vm-and-server-datasets/review.md) preserves a possible Materna transfer experiment.
