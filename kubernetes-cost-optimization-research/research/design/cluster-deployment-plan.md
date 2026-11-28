# Running the recommender in a real cluster

**Status.** Future plan, recorded 2026-11-28. Nothing here is built yet. The paper evaluates the method offline on the Google trace plus a small kind/k3s replay. This note records how the same method should later run in a real Kubernetes cluster.

The recommender is plain statistics (calendar-weighted quantiles, a 12-schedule grid and empirical-Bayes shrinkage), so it needs no GPU, model training or LLM tokens. One workload's weekly recommendation takes milliseconds of CPU. Keep the core deterministic. An LLM may only be an optional layer that explains the report in plain language.

## Phase 1: weekly Kubernetes Job (report only)

A `CronJob` runs once a week, at the same weekly issue time the paper uses.

1. Read the last 7 days of per-pod CPU usage from Prometheus (`container_cpu_usage_seconds_total`) or metrics-server, and current requests from the API server.
2. Group pods by owner (Deployment, StatefulSet), which plays the role of the trace's collection.
3. Score last week's 12 candidate schedules on what actually happened, then run the selector E (fleet prior plus own history).
4. Write the report: recommended CPU request per time block, expected reserved CPU-hours saved, estimated shortfall risk and the number of changes. Store it as a ConfigMap or JSON in object storage, and optionally expose Prometheus metrics for a Grafana dashboard.
5. Store each week's scores (ConfigMap, PVC or a small database) so next week's run has the workload's own history and the fleet prior.

The operator reads the report and applies requests by hand. This needs read-only RBAC, matches the paper's "operator acts on the weekly report" framing, and makes a good paper artifact and demo.

## Phase 2: operator with a CRD

A controller replaces the Job. Users configure it per workload or namespace through a custom resource. Draft spec:

```yaml
apiVersion: rightsizing.example.io/v1alpha1
kind: RightsizingPolicy
metadata:
  name: payments-api
  namespace: payments
spec:
  targetRef:                      # or a label selector for many workloads
    apiVersion: apps/v1
    kind: Deployment
    name: payments-api
  containers: ["api"]             # default: all containers
  mode: Recommend                 # Recommend | Apply | DryRun
  schedule:
    issueCron: "0 0 * * 3"        # weekly issue time
    timeZone: UTC                 # calendar for hour-of-day and weekend features
    lookbackDays: 7
  policy:
    shortfallTarget: 0.05         # ε: allowed share of instance-hours above request
    quantiles: [0.80, 0.90, 0.95, 0.99]
    blocksPerDay: [1, 2, 4]
    changePenalty: 0.005          # γ
    priorStrength: 2              # n₀ workload-weeks of fleet evidence
    fleetScope: Namespace         # Namespace | Cluster | LabelSelector
  bounds:
    minCPU: 100m
    maxCPU: "4"
    maxStepPercent: 50            # largest single change
    maxChangesPerWeek: 8
  apply:
    method: InPlaceResize         # InPlaceResize | Rollout
    rollbackOnShortfallAbove: 0.10
  metricsSource:
    prometheus:
      url: http://prometheus.monitoring:9090
status:
  lastIssued: "2026-12-02T00:00:00Z"
  selectedPolicy: {quantile: 0.95, blocksPerDay: 2}
  weeklySchedule: [{from: "00:00", to: "12:00", cpu: 800m}, {from: "12:00", to: "24:00", cpu: 1200m}]
  lastWeek: {reservedCPUHours: 151.2, shortfallFraction: 0.031, changes: 2}
  conditions: [...]
```

Controller duties:

- Reconcile each policy on its issue time, and apply the block schedule at each block boundary.
- Apply with Kubernetes in-place pod resize (`resize` subresource; beta and on by default since 1.33) so per-block requests change without restarts, or fall back to a rollout.
- Guardrails: start in `DryRun`, enforce bounds and the change cap, roll back when realized shortfall exceeds the limit, and never fight HPA or VPA on the same resource. Detect them and refuse, or document how they coexist.
- Status and events per week, plus Prometheus metrics for savings and shortfall.

## Order of work

1. Finish the paper's offline evaluation and the kind/k3s replay.
2. Build the Phase 1 CronJob as the released artifact.
3. Build the Phase 2 operator (kubebuilder) after the paper, possibly as a follow-up paper on enforcement.

Related: [paper algorithm plan](paper-algorithm-plan.md), §10 systems validation.
