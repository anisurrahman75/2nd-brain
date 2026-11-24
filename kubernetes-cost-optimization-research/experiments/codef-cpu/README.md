# CODEF CPU backtest

From the project root run python3 experiments/codef-cpu/backtest.py data/codef/19005332/raw/codef.tgz. Each eligible series contributes a chronological training and test partition. Compare the output with the [baseline](results/codef-19005332/result.md). The [manifest](../../data/codef/19005332/manifest.yaml) identifies the input.

This is the static headroom smoke test. Its worker-level samples cover only the CPU component of the workload forecast study.
