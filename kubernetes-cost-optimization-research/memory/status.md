# Research status

The [paper draft](../paper/draft.md) motivates the one-report CPU comparison. The custom collector and retrospective analyzer exist. The analyzer groups container samples by immediate controller and summarizes pod RX/TX deltas; the six-hour evidence refresh can screen requests. The predictor for weekly and monthly reports, stable workload-level feature table, report archive and error-feedback comparison remain to be implemented. Historical deployment notes are not a live health check.

**Next executable tasks** follow the [paper algorithm plan](../research/design/paper-algorithm-plan.md).

1. Review the resource settings and descriptive definitions in the [memory design](../research/design/memory-extension.md). After the running download is released, the maintainer can adopt the staged downloader and verify the corrected event projections. Existing funnel counts predate the joint binding.
2. Generate a fresh two-resource event funnel, fetch the union and audit the pilot cell separately for CPU and memory. Seal both audits with the [durable bundle workflow](../experiments/one-report-google2019/README.md#durable-cell-bundles) and verify against live inputs before considering manual eviction.
3. Run both isolated pilots, review their precision and bind the approved design and both pilot chains in one freeze. Keep confirmatory outcomes sealed until that gate passes.

The [CODEF result](../experiments/codef-cpu/results/codef-19005332/result.md) is a short worker-CPU baseline. The routing experiment is a network fixture. The [VM survey](../research/surveys/vm-and-server-datasets/review.md) preserves a possible Materna transfer experiment.
