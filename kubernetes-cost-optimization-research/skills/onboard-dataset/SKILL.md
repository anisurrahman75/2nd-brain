---
name: onboard-dataset
description: Assess a trace for weekly and monthly workload forecasting from pod traffic, CPU and memory.
---
Check the publisher's version, license and citation. Use data/<dataset>/<release>/manifest.yaml for URLs and checksums, raw/ for original bytes and README.md for units and coverage. Inspect real rows before mapping units. Check gaps per identity and whether node, peer, and zone IDs exist. Add the release to data/README.md and record investigation notes under the relevant research/surveys/<topic>/sources/ directory.

Record the join key, timestamp convention, replica and request fields, counter semantics and continuous weeks per workload. State which of the resource-only, traffic-aware and feedback comparisons the release supports.
