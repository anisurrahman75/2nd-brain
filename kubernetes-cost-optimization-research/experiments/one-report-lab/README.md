# Matched weekly CPU replay

This implements the systems experiment in [§10 of the protocol](../../research/design/paper-algorithm-plan.md). One CPU-bound HTTP pod receives the same open-loop arrivals in every run. The controller replays P, Q-grid and E from the **issued** field of one [weekly ledger](../one-report-google2019/README.md). The default selects the synthetic cell a, collection 1, day-21 issue. It exercises real schedule differences but supplies no trace or service evidence.

## Offline

From the research project root:

```bash
cd experiments/one-report-lab
make check
make plan
```

Use Python 3.11+ and PyYAML 6. The check runs fake-clock/controller and analysis tests, decodes the YAML, checks links and uses kubectl's local client dry run when installed. The plan expands 168 hours and prints every run in execution order without contacting Kubernetes. Targets live in this experiment's [Makefile](Makefile).

## Local cluster

Use a local Linux Docker daemon with cgroup v2, kind v0.31 or later, kubectl 1.35 or 1.36, a free loopback port 18080, and at least two logical CPUs. Allow space for the node and Python images. Start on an idle, fixed host and record its hardware and other activity. Choose one logical CPU available to Docker for the worker. Keep this assignment and the same built service image throughout the matrix. Use a fresh cluster named one-report-lab. All Kubernetes commands select its private kubeconfig under the research project's .state/one-report-lab.

```bash
WORKER_CPU=1 make up
make smoke NAME=pilot
make analyze NAME=pilot-smoke
make run NAME=synthetic-week
make analyze NAME=synthetic-week
make down
```

The smoke target runs only the first randomized configuration and first trace hour. Use a fresh NAME for each matrix. The runner acquires a lab lock and creates its output directory exclusively. An interruption leaves partial data for diagnosis. Rerun under a fresh name. The down target removes this named cluster. Results stay in .state. For setup failure, use the down target before retrying up.

The [kind config](kind.yaml) pins both nodes by digest. The worker Docker container and its descendants share one logical CPU. Kubernetes can advertise a larger CPU capacity than this runtime restriction, which affects admission and the occurrence of deferred resizes. The plan records both the cpuset CPU and advertised capacity. The [stress deployment](stress.yaml) keeps two runnable burners on this worker, each requesting 100m and capped at one CPU. The [target](target.yaml) has one replica, fixed 96 MiB memory request and limit, a single HTTP worker and a fixed 20,000-iteration PBKDF2 operation per request. The host drives a loopback [NodePort](service.yaml). The client, network and control plane share host resources.

Each repetition independently shuffles all six method/arm pairs, using seed 20261124 by default. Both arms keep the burners. The Burstable arm sets only the CPU request. The Guaranteed arm starts with CPU limit equal to request and updates both together. Each run creates a fresh target at the issuing method's archived starting CPU, waits for readiness, sends a warm-up and waits two seconds. The controller skips adjacent equal mapped values. It uses strategic merge on the named container via pods/resize. Kubernetes reports effective CPU in the running container's status.resources. Both request and limit must match the arm, with the kubelet observing the patch generation. The controller polls at roughly one second plus API time and associates pending conditions by generation. Effective times are first observations and may lag application. Short-lived conditions between polls can be missed. [Kubernetes resize semantics](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/) · [Node image release](https://github.com/kubernetes-sigs/kind/releases/tag/v0.31.0)

## Freeze inputs and compression

For selected workload schedules, point the runner at a single issued collection-week. Use the raw issue timestamp from its ledger, in microseconds. Preserve the source label. A new experiment with four randomized repetitions, starting with the checked-in fixture, can be inspected as follows:

```bash
params='--ledger ../one-report-google2019/results/synthetic/ledger.ndjson --cell a --collection 1 --issue 1815000000000 --cores-per-unit 20 --shape load.csv --seconds-per-hour 15 --reps 4 --seed 20261124'
make plan ARGS="$params"
# After checking the frozen plan and starting the local cluster:
make run NAME=selected-week ARGS="$params"
make analyze NAME=selected-week > ../../.state/one-report-lab/selected-week/analysis.json
```

Choose the workload, conversion and load before comparing outcomes. The fixture uses 20 Kubernetes cores per normalized trace unit, a lab scale chosen to place the sample schedule in a fractional-core range on this host. Round up to a whole millicore after multiplication. A zero request is outside the supported two-arm design. Check the mapped starts and maxima against local capacity for other workloads. The [diurnal CSV](load.csv) contains integer **wall-clock** requests per second for hours 0–23. Repeat it for seven days. Arrivals are equally spaced within each compressed hour. Compression changes how long demand levels persist while keeping their offered intensity fixed. No recorded Google traffic is assumed.

At 15 wall seconds per trace hour, compression is 240×. A six-hour block lasts 90 seconds, a week lasts 42 minutes, and three repetitions of the six configurations take 12.6 hours plus setup and drain. The measured 1.25-second resize took 12.5% of the original smoke block. At the new default the same delay would take 8.3% of one compressed hour. Before freezing a service experiment, compare requested-to-effective delays and the fraction of each block elapsed before convergence against the shortest changed block. For example, aim for convergence within the first tenth of each block. If the pilot misses that target, lengthen seconds-per-hour and repeat the whole matched matrix. Record unresolved resizes, dispatch lag and client errors alongside successful delays. The one-hour smoke cannot calibrate a full week's block transitions.

## Results schema (version 1)

| Relative output | Fields and units |
|---|---|
| plan.json | Source label, cell, collection, issue, ledger/shape and implementation SHA-256 hashes, cores per unit, initial and 168 hourly millicore requests per method, rps by hour, replay hours, seconds per hour, seed, ordered (repetition, arm, method) triples, worker CPU, node inventory and versions. |
| run-NN/requests.csv | One row per planned arrival, in completion order. due_s, sent_s and end_s use a shared monotonic origin in wall seconds. sent_s precedes TCP connection. outcome is HTTP status, timeout (3 s), or transport-error. The response has an empty body. |
| run-NN/resize.ndjson | One row per changed target. hour, cpu_m, due_s, block_end_s, requested_s before the API call, generation on acceptance, effective_s when observed, conditions with observation offsets and Kubernetes fields (including Deferred/Infeasible), outcome, optional patch error and timestamped status read_errors. Missed, rejected and unresolved changes have null effective time. The next changed block or week end closes observation. |
| run-NN/complete.json | Written after arrival drain and controller completion. Target UID, runtime image ID, QoS, co-tenant identities and before/after container cgroup v2 cpu.stat snapshots. Counter deltas include drain and sampling overhead. |
| Analysis stdout | Per-run offered, successes, errors, successes completed inside the replay horizon per wall second, successful-request nearest-rank p99 latency, p99 dispatch lag, observed resize p95 delay, maximum elapsed fraction of a block before convergence, outcome and pending reason counts, nr_periods, nr_throttled and throttled_usec deltas. Missing counters and empty percentiles are null. |

Analysis checks the complete planned arrival sequence and requires every planned run's completion marker. Requests still outstanding at the horizon drain and contribute to latency and outcome counts. Compare dispatch lag with interarrival spacing to detect client saturation. The paired summary reports median within-repetition differences (E minus P and Q-grid minus P) separately in each arm, including the number of observed pairs. Keep individual runs visible with only 3–5 pairs. This experiment measures service effects on this host. The Google experiment separately estimates reservation and shortfall.
