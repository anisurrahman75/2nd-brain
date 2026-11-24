# Actuation and System Design for a Time-Varying CPU Request Planner (In-Place Resize + Node Freeing)

Scope: how in-place pod resize, kube-scheduler, and node autoscalers (Karpenter, Cluster Autoscaler, descheduler) interact. Covers the failure modes and a recommended control-loop architecture that answers the reviewer objection "in-place resize never moves pods, so how are nodes freed?" Sources were checked in November 2026. Where a page was truncated or only a secondary source was available, this is flagged.

## 1. In-place pod resize: exact semantics (KEP-1287, GA in v1.35)

### Takeaway
In-place resize is GA as of v1.35 (alpha v1.27, beta v1.33). A resize is a write to the pod's `resize` subresource, and the kubelet on the current node admits it asynchronously. If the node lacks room, the resize is marked `PodResizePending` with reason `Deferred` (retried later) or `Infeasible` (never re-evaluated). It never moves the pod. CPU changes with `NotRequired` are applied without a restart. Memory decreases are best-effort and can OOM. QoS class is frozen at creation. Static CPU or memory manager pods cannot be resized.

### Cited Findings
- Lifecycle: alpha v1.27, beta v1.33, stable (GA) v1.35. Blog post by Natasha Sarkar (Google), 19 Dec 2025. — [K8s blog: v1.35 In-Place Pod Resize GA](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga/)
- The docs page says "Stable since Kubernetes v1.35". The `InPlacePodVerticalScaling` gate is locked: setting it is ignored. Using `kubectl --subresource=resize` requires kubectl v1.32 or later. — [Resize CPU and Memory Resources assigned to Containers](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Data model: `spec.containers[*].resources` holds the *desired* values and is mutable for CPU and memory. `status.containerStatuses[*].resources` holds the *actual* configured values. `status.containerStatuses[*].allocatedResources` holds the values "confirmed by the Kubelet, primarily used for internal scheduling logic." — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Resizes are triggered by updating requests or limits through the `resize` subresource: "When the desired resources don't match the allocated resources, the Kubelet will attempt to resize the container." — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- `resizePolicy` values:
  - `NotRequired` is the default and applies the change without a restart.
  - `RestartContainer` restarts the container to apply the change ("often necessary for memory changes").
  - If a pod's `restartPolicy` is `Never`, every resize policy must be `NotRequired`.
  - If CPU uses `NotRequired` and memory uses `RestartContainer`, a combined CPU+memory change restarts the container.
  — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Conditions:
  - `PodResizePending` with reason `Infeasible`: "impossible on the current node (for example, requesting more resources than the node has)."
  - `PodResizePending` with reason `Deferred`: "currently not possible, but might become feasible later (for example if another pod is removed). The Kubelet will retry."
  - `PodResizeInProgress`: "accepted the resize and allocated resources, but the changes are still being applied." Actuation errors appear with `reason: Error`.
  — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Kubelet admission (KEP-1287): the kubelet sums the allocated requests of all other pods, adds the new desired requests, and compares the total against node allocatable. If it fits, the resize is accepted and `PodResizeInProgress` is set. If it can never fit, the result is `Infeasible`. If it fits but the capacity is currently in use, the result is `Deferred`. Resizes are atomic across all containers in the request. — [KEP-1287 README](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md)
- Causes of `Infeasible` listed in the KEP: the request exceeds node total capacity, the pod is a static pod, swap is enabled, or a Guaranteed pod is under the static CPU or memory manager policy. Infeasible resizes are **not re-evaluated**. — [KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md)
- Retry order for deferred resizes:
  - In the KEP: (1) resizes that do not increase requests, (2) higher PriorityClass, (3) Guaranteed before Burstable, (4) longest pending.
  - Retries happen after pod updates, removals or cleanups, after another resize completes, and periodically.
  - "A higher priority resize being marked as pending will not block the remaining pending resizes."
  - The docs list the same order without item (1).
  — [KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md); [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Actuation: after a successful CRI resize, the pod is marked for resync. A failed CRI resize is retried on every pod sync until it succeeds or the container terminates. After a kubelet restart, the kubelet re-admits existing pods from its checkpoint before it handles pending resizes. — [KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md)
- Memory decreases with `NotRequired`: "the kubelet will make a best-effort attempt to prevent oom-kills ... if memory usage exceeds the requested limit, the resize will be skipped and the status will remain in an 'In Progress' state." The check is subject to a race. The KEP adds that on cgroup v2 the decrease can cause an OOM kill. — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/); [KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md)
- QoS rules: the class "is determined at creation and **cannot** be changed by a resize."
  - Guaranteed pods must keep requests equal to limits.
  - Burstable pods cannot make requests equal limits for both CPU and memory.
  - BestEffort pods cannot gain requests or limits.
  — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Limitations listed "for Kubernetes 1.37":
  - Only CPU and memory can be resized.
  - Ephemeral containers cannot be resized. Sidecar containers can.
  - Requests and limits cannot be removed entirely once set.
  - Windows is not supported.
  - Pods under static CPU or memory manager policies cannot be resized in place.
  - Pods using swap need `RestartContainer` to resize memory.
  — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- `status.observedGeneration` and `conditions[].observedGeneration` let a controller tell which resize generation the kubelet has processed. This is the hook for a controller to confirm actuation. — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- Pod-level resources resize: alpha in v1.35, beta in v1.36. — [K8s blog v1.36](https://kubernetes.io/blog/2026/04/30/kubernetes-v1-36-inplace-pod-level-resources-beta/)
- Measured resize latency:
  - Kubernetes v1.27 alpha on a kind cluster (8 cores, 10 GB), measured from the patch call to the `cpu.max` cgroup change. Fine-grained upscale to 1000m averaged **56.44 ms (sd 8.53 ms)**. Upscale stayed under 1 s. Downscaling a CPU-stressed container "took up to 3.95 seconds." Under CPU stress, small-step upscales were 2.9–6.8× slower than idle. — [Towards Serverless Optimization with In-place Scaling, arXiv 2311.09526](https://arxiv.org/html/2311.09526)
  - k3s v1.35.0: "the new weight took effect within about 5 s". The same study reports 120 in-place resizes of running MPI solvers with zero restarts. — [Rank-Aware CPU Reservation and In-Place Adjustment for MPI CFD on Kubernetes, arXiv 2603.22691](https://arxiv.org/html/2603.22691)

### Inferences
- End-to-end CPU resize latency ranges from sub-second to a few seconds. At an hourly or 15-minute planning granularity this is negligible, so the planner can treat actuation as near-instant. It must still verify completion through the conditions and `observedGeneration`, not assume it.
- The planner should only touch Burstable or Guaranteed pods whose CPU `resizePolicy` is `NotRequired`, on non-static-CPU-manager nodes. Guaranteed pods must move requests and limits together. CPU-only plans avoid the memory-decrease OOM hazard entirely, which is a strong argument for scoping the paper to CPU.
- If the planner keeps CPU limits unset (requests only), resizing requests changes only `cpu.weight` (shares) and the scheduling footprint, not the throttling quota. This is lower risk than resizing limits.

### Gaps
- The full GA blog body was truncated in fetch, so the exact list of beta-to-GA changes is not verified here. Beyond the KEP text, I did not verify whether GA allowed memory-limit decreases.
- No published measurement at scale (hundreds of concurrent resizes per node or cluster), and no apiserver or kubelet throughput numbers for bulk resizes, were found.
- Note an internal inconsistency in the docs: the gate is described both as "locked" and as "must be enabled".

## 2. Does the scheduler account for resizes? How are Deferred or Infeasible resize-ups resolved?

### Takeaway
The scheduler, and ResourceQuota, account for a pod at max(desired, allocated, actual) requests, excluding the desired value when the resize is Infeasible. A pending resize-up therefore reserves room against new placements, and a resize-down frees room only after the kubelet actuates it. Until v1.37 a Deferred resize-up could wait indefinitely. v1.37 added alpha scheduler preemption (KEP-5836), which evicts lower-priority pods **on the same node only** and does not coordinate with node autoscalers. VPA's `InPlaceOrRecreate` falls back to eviction (recreate elsewhere) on Infeasible, after 5 minutes of Deferred, or after 1 hour in progress.

### Cited Findings
- "the scheduler uses the _maximum_ of a container's desired requests, allocated requests, and actual requests from the status." — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/). The KEP adds that desired is excluded when the resize is Infeasible, and that ResourceQuota uses the same max logic. — [KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md)
- KEP-5836 problem statement: before v1.37, "a Pod's in-place resize scale-up request could become permanently blocked if the node was heavily utilized." — [K8s blog v1.37 (search snippet; full page truncated in fetch)](https://kubernetes.io/blog/2026/09/10/kubernetes-v1-37-scheduler-preemption-for-in-place-pod-resize-alpha/)
- KEP-5836 design:
  - The scheduler "actively creates space for resize requests by preempting lower-priority pods" with the existing DefaultPreemption logic.
  - "The search for preemption victims is isolated exclusively to the deferred pod's active node."
  - PDBs are "supported, but not guaranteed".
  - During the reprieve phase, victims are counted at max(allocated, actual).
  - Only the NodeName, NodeResourcesFit, DeferredPodScheduling and DefaultPreemption plugins run, so affinity, anti-affinity and topology spread are skipped.
  - A node can opt out with `spec.podPreemptionPolicy.disableResizePreemption`.
  — [KEP-5836 page](https://www.kubernetes.dev/resources/keps/5836/)
- KEP-5836 non-goals:
  - Running the full scheduling cycle: "the Scheduler should trigger preemption and nothing more."
  - "Coordinate with higher-level autoscalers such as VPA or CA on the preemption decision."
  - Preempted victims re-enter the scheduling queue, which may trigger autoscalers to add capacity.
  - Milestones: alpha v1.37, beta v1.38 (planned), behind feature gate `InPlacePodVerticalScalingSchedulerPreemption` (disabled by default in v1.37).
  — [KEP-5836 page](https://www.kubernetes.dev/resources/keps/5836/); [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)
- VPA `InPlaceOrRecreate` triggers and fallbacks:
  - VPA "will first attempt to apply updates in-place, if in-place update fails, VPA will fall back to pod recreation."
  - Fallback happens when the resize is Infeasible, is "deferred for more than 5 minutes", is "in progress for more than 1 hour", would change QoS, or needs a memory-limit downscale under PreferNoRestart.
  - Updates are attempted when requests fall outside the recommended bounds, after a quick OOM, or for pods running more than 12 h whose recommendation differs by more than 10%.
  - Feature history: alpha in VPA 1.4.0, beta in 1.5.0 (enabled by default), GA in 1.6.0. The gate was removed in 1.7.0.
  - VPA 1.7.0 added an alpha `InPlace` mode that never evicts and only defers and retries.
  - `--in-place-skip-disruption-budget` (default false) lets in-place updates skip PDB checks when the resize policy is NotRequired.
  — [VPA features.md](https://raw.githubusercontent.com/kubernetes/autoscaler/master/vertical-pod-autoscaler/docs/features.md)
- The VPA known-limitations doc still says recreation happens on every update and that recommendations may "exceed available resources" and leave pods pending. It is stale with respect to in-place updates. — [VPA known-limitations.md](https://raw.githubusercontent.com/kubernetes/autoscaler/master/vertical-pod-autoscaler/docs/known-limitations.md)

### Inferences
- **Failure mode, stuck resize-up:**
  - A Deferred resize-up never appears as an unschedulable pod.
  - Cluster Autoscaler and Karpenter react only to pending pods, so they will not add a node for it.
  - The only automatic resolutions are: (a) another pod on the node shrinks or leaves, (b) v1.37+ alpha preemption of lower-priority pods on that node, or (c) an external actor such as VPA's fallback or the planner itself evicts the pod so it is rescheduled at its new size.
  - This conclusion follows from the cited KEP non-goals and the CA and Karpenter triggers. No source states it in these exact words.
- **Failure mode, phantom reservation:** because desired counts in scheduling, an unactuated Deferred resize-up blocks new pods from that node even though its cgroups are unchanged. Conversely, a resize-down frees room in the scheduler and consolidator view only after the kubelet updates allocated and actual.
- **Infeasible is terminal.** The planner must never request more than node allocatable minus DaemonSet and system overhead. If it needs more, it must recreate the pod (evict) rather than resize.

### Gaps
- The scheduler preemption feature was not tested here. Its v1.38 beta status (expected around Dec 2026) is not yet verifiable.
- No source found on whether Karpenter or CA simulations read `allocatedResources` or the max() rule. Karpenter's docs do not mention in-place resize at all (see section 3).

## 3. How nodes actually get freed (Karpenter, Cluster Autoscaler, descheduler)

### Takeaway
Lowering requests does not move pods. Nodes are freed only when a node-level consolidator simulates repacking from **pod requests**, finds that a node's pods fit elsewhere (or on a cheaper replacement), and then evicts them through the Eviction API, respecting PDBs. That consolidator is Karpenter consolidation, Cluster Autoscaler scale-down, or the descheduler HighNodeUtilization plugin paired with a MostAllocated scheduler and an autoscaler. Lowered requests are the *input* that makes those simulations succeed. This is the direct answer to the reviewer objection.

### Cited Findings
- **Karpenter consolidation** — [karpenter.sh Disruption](https://karpenter.sh/docs/concepts/disruption/):
  - Methods run in this order:
    1. Empty-node consolidation ("Delete any entirely empty nodes in parallel").
    2. Multi-node consolidation (removes 2 or more nodes, possibly adding one cheaper replacement; uses a heuristic).
    3. Single-node consolidation.
  - Policies: `WhenEmpty`, `WhenEmptyOrUnderutilized` (the default), and a newer `Balanced` option that "skips actions where savings don't justify the pod disruption". `Balanced` comes from the fetched page summary, so verify the exact field name.
  - Decision: a node can be deleted if its pods "can run on free capacity elsewhere", or replaced if they fit on free capacity plus one cheaper node. The check runs as a "scheduling simulation with the pods on the node". Tie-breaks favor fewer pods, soon-expiring nodes, lower-priority pods, and lower `disruption-cost`.
  - `consolidateAfter`: "Karpenter resets this timer whenever a pod is added to or removed from the node". `Never` disables consolidation.
  - Disruption budgets: `nodes` as a count or percentage (default `10%`). `reasons` can be Drifted, Underutilized, Empty or Unhealthy. Budgets can take a cron `schedule` plus `duration`, always in UTC, and the most restrictive budget wins.
  - The pod or node annotation `karpenter.sh/do-not-disrupt` blocks consolidation.
  - "Pods with blocking PDBs will not be evicted ... or be considered for voluntary disruption actions". Eviction uses the Eviction API.
- **Cluster Autoscaler scale-down** — [CA FAQ](https://raw.githubusercontent.com/kubernetes/autoscaler/master/cluster-autoscaler/FAQ.md):
  - A node is a removal candidate when the sum of its pods' CPU and memory requests is below `--scale-down-utilization-threshold` (default 0.5) of allocatable, and all its pods can move.
  - "If a node is unneeded for more than 10 minutes, it will be terminated" (`--scale-down-unneeded-time`).
  - There is a `--scale-down-delay-after-add` (10 min).
  - Non-empty nodes are removed one at a time. Empty nodes can be removed in bulk.
  - Scale-down is blocked by restrictive PDBs, pods not backed by a controller, local storage, `safe-to-evict: "false"`, unmovable kube-system pods, and pods with scheduling constraints that fit nowhere else.
- **Descheduler** — [descheduler README](https://raw.githubusercontent.com/kubernetes-sigs/descheduler/master/README.md):
  - `HighNodeUtilization` evicts pods from nodes below `thresholds` so they are "scheduled compactly into fewer nodes". It is "intended to help trigger down scaling of under utilized nodes" and must be paired with the scheduler's `MostAllocated` scoring strategy. It is requests-based only ("metrics-based descheduling is currently TODO").
  - `LowNodeUtilization` spreads load. It is requests-based by default ("determined by the requests and limits of pods, not actual usage"), with an optional `metricsUtilization`.
  - Evictions use the eviction subresource, so PDBs are respected. Bare pods, DaemonSet pods, local-storage pods and critical pods are not evicted by default. `nodeFit: true` evicts only if the pod fits elsewhere.

### Inferences
- **Causal chain to put in the paper:**
  1. The planner lowers CPU requests in place.
  2. The kubelet updates allocated and actual values.
  3. The scheduler and consolidator view of the node shows lower requested utilization.
  4. Karpenter's simulation (or CA's below-50% check) finds that the node's pods fit elsewhere.
  5. The pods are evicted (Eviction API, PDB-respecting) and recreated elsewhere at their *current* spec requests.
  6. The node is drained and terminated.
- Node freeing therefore *does* move pods, but via eviction plus rescheduling performed by the consolidator, not by resize. The paper must count these evictions as a disruption cost.
- Recreated pods use the controller's pod template, which the planner did not change, unless the planner or a VPA-style admission webhook rewrites requests at admission. **This is a key design requirement:** the planner needs a mutating admission component, as VPA has, or it must re-apply the resize right after reschedule. Otherwise evicted pods return at template-sized requests, and the freed capacity is lost.
- Karpenter's `consolidateAfter` timer resets on pod add or remove, but per the docs not on resize. Resized nodes can therefore become candidates quickly, while nodes receiving evicted pods restart their timers. This is inferred from the docs, which are silent on resizes.
- CA is coarser: its 50% threshold and serial non-empty scale-down make it free nodes more slowly than Karpenter. HighNodeUtilization plus MostAllocated is the CA-friendly bin-packing route.
- Disruption budgets with cron `schedule` let the planner restrict consolidation to the night trough and forbid it during the morning ramp.

### Gaps
- Karpenter docs do not say whether its simulation uses `spec` requests, `allocatedResources`, or the max rule for pods with pending resizes. This needs a code check (karpenter `pkg/utils/resources`) or an experiment.
- No published quantification found of eviction cost (cold start, cache warm-up) under consolidation.

## 4. Resize-up headroom: guaranteeing morning resize-ups succeed

### Takeaway
The standard industry mechanism is overprovisioning with low-priority "pause"/placeholder pods, which reserve capacity and are preempted when real demand needs it, triggering autoscaler scale-up. In a resize-aware design, the placeholder pods are sized per node to the expected resize-up delta and scaled up *ahead* of the morning ramp. v1.37 resize preemption (alpha) can preempt placeholders on the same node. Neither Karpenter nor CA ships native time-scheduled capacity: Karpenter's cron schedules apply to disruption budgets, not provisioning.

### Cited Findings
- CA overprovisioning: a low-priority deployment of pause pods reserves capacity. "Priority -10 will be reserved for overprovisioning pods". When real pods preempt the pause pods, the pause pods become unschedulable and trigger scale-up. The pause-pod count can be adjusted with the Horizontal Cluster Proportional Autoscaler. — [CA FAQ](https://raw.githubusercontent.com/kubernetes/autoscaler/master/cluster-autoscaler/FAQ.md)
- Pods below `--expendable-pods-priority-cutoff` (default -10) "don't prevent scale-downs", so placeholders do not block consolidation unless their priority is at or above the cutoff. — [CA FAQ](https://raw.githubusercontent.com/kubernetes/autoscaler/master/cluster-autoscaler/FAQ.md)
- Karpenter disruption budgets support cron `schedule` and `duration` (UTC). — [karpenter.sh Disruption](https://karpenter.sh/docs/concepts/disruption/)
- Resize preemption (v1.37 alpha) evicts lower-priority pods only on the deferred pod's node. — [KEP-5836](https://www.kubernetes.dev/resources/keps/5836/)
- Deferred-resize retry favors higher PriorityClass and then Guaranteed QoS. — [docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)

### Inferences
- **Recommended "capacity-first, resize-second" ordering for ramps:**
  1. At T minus lead time, where lead time is at least node provisioning time (minutes), raise placeholder replicas or sizes so the autoscaler provisions nodes.
  2. Only then issue the resize-ups, scheduling the largest first or the ones on the fullest nodes.
  3. Detect `Deferred` per pod. Resolve it by preempting the on-node placeholder (natively with KEP-5836, or by the planner deleting the co-located placeholder pod), or by evicting and recreating the target pod with its new size onto fresh capacity.
- **Per-node headroom invariant (planner constraint):** for every node n and future slot t, the sum over pods on n of planned request(t) must be at most allocatable(n). Equivalently, keep a per-node placeholder reservation of at least max over t in the horizon of planned growth on n. This turns "resize never moves pods" into a bin-packing constraint the optimizer can enforce.
- Placeholder priority must be below workload priority (so they get preempted) and, for CA, at or above -10 if they should keep nodes alive. Otherwise CA treats them as expendable and may remove the reserved node. Karpenter treats low-priority pods as cheaper to disrupt but still schedules them.
- During the night trough, set placeholders to zero, or let consolidation evict them, so headroom does not erase savings. Savings are then the integral of (nodes without the plan minus nodes with the plan).

### Gaps
- I found no authoritative public description of how commercial tools (CAST AI, Kubex/Densify, StormForge, ScaleOps) guarantee resize-up headroom. Vendor blogs were not fetched in this session.
- I found no primary source for Karpenter scheduled or predictive provisioning. A GKE or EKS "scheduled scaling" equivalent was not verified.

## 5. Interaction with HPA and VPA

### Takeaway
HPA CPU *utilization* targets divide usage by the pod's CPU request. Changing requests in place therefore changes HPA's measured utilization and can trigger replica changes. The VPA project's own guidance is not to run VPA and HPA on the same CPU or memory metric. The planner must either own the requests and switch HPA to AverageValue or custom metrics, or exclude HPA-managed CPU workloads.

### Cited Findings
- HPA: "the controller calculates the utilization value as a percentage of the equivalent resource request on the containers in each Pod". If any container lacks a request, "CPU utilization for the Pod will not be defined and the autoscaler will not take any action". desiredReplicas = ceil(currentReplicas × current/desired). — [HPA docs](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)
- "Vertical Pod Autoscaler should not be used with the Horizontal Pod Autoscaler" on the same resource metric. They can be combined on separate metrics, for example VPA on memory and HPA on CPU. — [VPA known-limitations.md](https://raw.githubusercontent.com/kubernetes/autoscaler/master/vertical-pod-autoscaler/docs/known-limitations.md)

### Inferences
- Lowering requests at night raises measured utilization, which can make HPA scale *out* and undo the savings. Raising requests in the morning lowers measured utilization, which can make HPA scale *in* exactly when load rises. This is a positive-feedback conflict.
- Options for the paper:
  - (a) Convert HPA targets to `AverageValue` in absolute millicores, which is request-independent.
  - (b) Jointly plan replicas and per-pod requests (the "joint request planner"), and own both decisions.
  - (c) Exclude HPA-on-CPU workloads.
- The planner must also disable VPA for managed workloads (VPA mode `Off`, or use only VPA's recommender as input) to avoid two writers on `resize`.

### Gaps
- The HPA docs page was truncated, so I did not verify the exact text on ContainerResource metrics or any official in-place-resize/HPA guidance.

## 6. Comparable system architectures and the standard control loop

### Takeaway
Published systems use a recommend → actuate → observe loop with safety margins. Vertical-scaling papers on in-place resize (Sponge, Themis/"Tale of Two Scales", PRISM) target latency SLOs, not node freeing. Production systems such as Google Autopilot pair a per-job recommender with cluster-level bin-packing. I found no primary source describing a published system that explicitly couples time-varying in-place request plans with node consolidation. That gap is the paper's opportunity, but it must be stated cautiously.

### Cited Findings
- Sponge (Razavi, Ghafouri, Mühlhäuser, Jamshidi, Wang; arXiv 2404.00704, DOI 10.1145/3642970.3655833): combines in-place vertical scaling, dynamic batching and request reordering. Uses an integer programming model of latency versus batch versus resources to meet dynamic SLOs. Preliminary prototype. — [arXiv 2404.00704](https://arxiv.org/abs/2404.00704)
- Themis / "A Tale of Two Scales" (arXiv 2407.14843): uses in-place vertical scaling as the first response to surges, then horizontal scaling. Seen in search snippets only. — [arXiv 2407.14843](https://arxiv.org/html/2407.14843)
- PRISM (arXiv 2608.21910): predictive runtime in-place CPU scaling for edge microservices. Seen in search snippet only. — [arXiv 2608.21910](https://arxiv.org/pdf/2608.21910)
- MPI CFD controller: an online controller performed 120 in-place resizes with zero restarts on k3s v1.35. — [arXiv 2603.22691](https://arxiv.org/html/2603.22691)

### Inferences
- **Recommended architecture for the paper (synthesis):**
  1. **Forecaster/Planner (offline, periodic):** produces per-workload, per-slot CPU request plans, subject to a per-node headroom constraint and an HPA-consistency constraint.
  2. **Actuator controller (online, reconcile loop every slot):** patches `pods/resize` (CPU only, `NotRequired`) in a fixed order: decreases first, then increases. Waits on `observedGeneration`, `PodResizeInProgress` cleared, and `status.resources` matching. Is rate-limited per node and per namespace.
  3. **Admission webhook:** rewrites requests for newly created or rescheduled pods to the current slot's plan, so consolidation evictions don't revert savings (VPA-admission pattern).
  4. **Headroom manager:** keeps placeholder (pause) pods per NodePool and scales them ahead of planned ramps by at least the provisioning lead time. Uses priority below workloads, set relative to CA's expendable cutoff as discussed.
  5. **Consolidator (existing):** Karpenter with `WhenEmptyOrUnderutilized` and budgets whose cron schedules allow disruption only in the trough, or CA plus descheduler HighNodeUtilization with MostAllocated.
  6. **Safety guards:**
     - Deferred watchdog: after k seconds Deferred, preempt the on-node placeholder, else evict and recreate at the new size (mirrors VPA's 5-minute fallback).
     - Infeasible guard: never plan above node allocatable.
     - Usage floor: never set a request below p-quantile observed usage plus a margin.
     - Throttling and PSI feedback: revert to the previous plan on SLO violation.
     - PDB-aware disruption accounting.
     - Kill switch: freeze the plan and restore the template requests.
- Evaluation metrics to report: node-hours saved, number of consolidation evictions, Deferred/Infeasible counts and durations, resize latency distribution, and SLO violations during ramps.

### Gaps
- **Not verified in this session (prior knowledge only, must check before citing):**
  - Google Autopilot (Rzadca et al., EuroSys 2020): moving-window and ML recommenders for limits; reported reduction of slack. Exact numbers not re-verified.
  - SHOWAR (Baarzi and Kesidis, SoCC 2021): vertical sizing from usage variance plus horizontal control-theoretic scaling plus scheduler affinity hints. Details not re-verified.
  - CAST AI, Kubex (Densify), StormForge and ScaleOps architecture descriptions: vendor pages were not fetched.
- KEP-5836's full README path on GitHub returned 404 at the guessed URL. Details came from the kubernetes.dev KEP page.
