# Kubernetes collector

From the project root, run make collector or make image. The collector/collector binary uses its in-cluster service account. Deployment, certificate settings, storage and VM lab setup are described in the [project guide](../README.md).

The predictor needs time-aligned pod traffic and container CPU and memory grouped by workload. Preserve timestamped exports and replica history for replay. A six-hour summary loses the order of peaks within each window.
