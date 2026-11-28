# Matched weekly Kubernetes replay

Run from this directory with Python 3.10+ on Linux. A trial uses one CPU-bound HTTP service replica and a continuously runnable competitor on the same kind worker, constrained to one logical CPU. The host generates deterministic open-loop arrivals through a loopback NodePort. The control plane and client should have other idle CPUs available. Keep the host, CPU affinity, images and load fixed throughout the experiment.

## Offline validation and freeze

The following commands read the checked-in synthetic ledger and render both resource arms locally. They are sufficient for a rehearsal of the inputs and require only Python and Bash.

```bash
export PYTHONDONTWRITEBYTECODE=1
bash -n setup.sh
python3 -m unittest -v test_replay
python3 render.py cluster
python3 render.py request-only
python3 render.py limit-equals-request
python3 plan.py ../one-report-google2019/results/synthetic/ledger.ndjson a 9 1815000000000 \
  --cores-per-unit 5 --rps 20 --repeats 3 --seed 20261124 > /tmp/weekly-replay-plan.json
```

For a study run, substitute the preselected ledger, cell, collection ID and issue timestamp. Freeze the output before service measurements. The example is synthetic. The plan embeds the ledger SHA-256, selected collection-week, cores per normalized unit, prior request for each method, rounded requests, arrival rate, seed and actual trial order. Each repeat contains a shuffled full set of six configurations. Choose 3, 4 or 5 repeats. Q uses the ledger's Q-grid series. The converter multiplies each value by cores per unit and rounds upward to the next whole millicore, retaining an exact integer unchanged. It rejects zero and unknown requests because the CPU-capped arm requires a positive quota. Distinct normalized values that produce the same request cause no resize.

## Live execution on a fresh dedicated cluster

Run the following **only when a live experiment is intended**. Use a local Linux Docker engine with cgroup v2, private container cgroup namespaces, kind with Kubernetes 1.34 support, kubectl 1.34 and cached images `kindest/node:v1.34.0` and `python:3.12.8-slim`. Reserve TCP port 32189. Choose one available logical CPU for the worker, for example CPU 2. The host must have enough allocatable CPU for the largest rounded request plus the 500m stress request and system pods. The Docker cpuset enforces physical worker capacity independently of kubelet-advertised capacity.

```bash
export WORKER_CPU=2
./setup.sh
python3 run.py /tmp/weekly-replay-plan.json
```

Setup creates only the named cluster `weekly-cpu-replay`. It uses an exclusive state directory, a dedicated kubeconfig and a namespace UID recorded at creation. The driver supplies both kubeconfig and context on every command. Each run starts from a fresh Deployment with the method's recorded previous request. The two arms share fixed work per request (100,000 PBKDF2-HMAC-SHA256 iterations), replica count, worker, 500m uncapped competitor and load. The request-only service has no CPU limit. The second arm sets its CPU limit equal to each requested value.

Each of 168 trace hours lasts 15 wall seconds (240× compression). A six-hour block lasts 90 seconds and each week lasts 42 minutes. Measured load time is **12 h 36 min, 16 h 48 min or 21 h** for three, four or five repeats respectively. Allow extra time for cluster setup, readiness, request drain (five-second timeout) and replacement between runs.

After archiving results, a live operator can remove this specific cluster with the same private kubeconfig. The state directory is retained.

```bash
KUBECONFIG="$PWD/../../.state/k8s-replay/kubeconfig" KIND_EXPERIMENTAL_PROVIDER=docker \
  kind delete cluster --name weekly-cpu-replay
```

## Reading results

`../../.state/k8s-replay/results/results.csv` has one row per completed trial, keyed by run order, repeat, method and arm. It records offered requests, successful responses per scheduled wall second (including successful drains), success-only nearest-rank p99 in milliseconds from the planned arrival, errors and maximum dispatch lag. Inspect dispatch lag to detect generator overload. The service admits four simultaneous CPU jobs. Excess arrivals receive HTTP 503, recorded in the arrival log and counted as errors. Errors also include refused connections, incomplete bodies and timeouts during rollouts. Each run directory preserves individual arrival outcomes and its monotonic clock origin mapped to Unix seconds.

Once per second the client reads the service container's cgroup v2 cpu.stat through a separate HTTP endpoint. The table sums throttled microseconds over adjacent valid samples with the same service process ID. Its coverage column counts such intervals divided by scheduled seconds. Cross-restart and failed intervals contribute no estimate. Blank throttling means no usable intervals, and partial coverage gives an observed subtotal. Preserve the raw readings, particularly around rollouts. The stress stability flag checks competitor readiness and container identity at both ends of the trial.

`resizes.ndjson` logs one entry per changed request. Scheduled, requested and first observed effective times use seconds relative to trial start. The driver patches the Pod resize subresource and polls kubelet-reported container status resources. Rejection or failure to observe matching resources within 12 seconds triggers a Recreate rollout with a unique template annotation. Rollout confirmation requires a ready replacement carrying that annotation and matching kubelet-reported resources when available. If a replacement omits resource status, the journal labels the ready replacement spec as the evidence for its initial allocation. The independent load clock continues through both paths. Delay includes fallback time and observation lag. Its fraction divides by the original policy block duration (6, 12 or 24 hours compressed), even if the next block repeats the request. Failed attempts and unresolved transitions remain in the journal, with missing effective time when observation expires. Interpret service outcomes alongside these records and counter coverage.

The results directory also retains input plan, source digests and node metadata. Setup retains image inspection records and the worker CPU index. A failed driver run leaves its raw files for inspection and refuses to append a new experiment to the same results directory. Archive the dedicated state and recreate the experiment on a fresh cluster for a new campaign.
