---
name: run-backtest
description: Evaluate weekly and monthly CPU and memory forecasts and request schedules against later workload observations.
---
Read experiments/README.md and the selected experiment's instructions. Verify the release checksum. For a window comparison freeze one decision time and a common later holdout. Record the command, parameters, coverage and source revision or digest beside selected results. Compare the CODEF baseline using the command in experiments/codef-cpu/README.md. Keep short-run findings scoped to the measured workload.

Freeze each weekly and calendar-month report independently before observing its outcomes. Compare resource-only and traffic-aware variants on matched workload-hours within each cadence and across each shared evaluation month. Calibrate from earlier completed reports only, and compare with fixed headroom. Report missed peaks and excess reservations separately for CPU and memory.
