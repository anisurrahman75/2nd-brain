# First experiment for traffic and placement cost

Historical source notes from the **Public datasets for Kubernetes cost** search. Dataset observations and access caveats are retained here. The [current study](../../../../paper/draft.md) evaluates weekly and monthly CPU and memory forecasts with pod traffic and prior-report feedback.

## What can we test first?

### Takeaway

Run a paired test of whether directional bytes change the preferred routing or placement under equivalent availability constraints. Use two logical zones locally for engineering evidence and validate the bill estimate later on a real cloud cluster.

### Cited Findings

- Kubernetes supports a same-zone routing preference with fallback when there is no local endpoint. Its docs identify the possibility of overload when local capacity is insufficient. Pod topology spread constraints can enforce replica distribution. [Kubernetes Service proxy behavior](https://kubernetes.io/docs/reference/networking/virtual-ips/), [Topology spread constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- Kubernetes node provisioning and consolidation use workload requests and scheduling constraints. Disruption budgets constrain voluntary evictions such as some node removals. [Kubernetes node autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/), [Pod disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- DeathStarBench Hotel Reservation includes Kubernetes instructions and a wrk2 workload generator with a configurable request rate. A smaller service allows easier metering first. [DeathStarBench Hotel Reservation README](https://github.com/delimitrou/DeathStarBench/blob/master/hotelReservation/README.md)
- Istio documents HTTP body size histograms, TCP byte counters, source and destination workload labels, and source and destination reporter labels. Application-level byte measurements need calibration or billing reconciliation before claims of accurate dollar amounts. [Istio metrics](https://istio.io/latest/docs/reference/config/metrics/), [Istio recording rules for HTTP byte sums](https://istio.io/latest/docs/ops/best-practices/observability/), [AWS transfer cost modeling](https://docs.aws.amazon.com/wellarchitected/latest/framework/cost04-bp02.html)

### Inferences

- Start with clients and a replicated HTTP service spread across two worker nodes labeled as logical zones. Fix resource requests, replica counts, offered request rates, and payloads per matched run. Alternate default routing and PreferSameZone on supported versions. Force new connections or drain existing connections before measurement, since connection reuse affects sampling. Test balanced load, asymmetric load, a burst, and loss of a same-zone endpoint. Keep topology fixed for the routing comparison and record randomized order, warm-up, versions, and seeds.
- Add a capacity comparison with two or more options that differ in node capacity or zone occupancy. Use the same feasibility rules and options for compute-only and combined-cost ranking. Check required affinity, allocatable resources, topology spread and disruption budgets before ranking. A same-capacity test isolates network savings at fixed compute cost. A strict rank reversal needs two options with unequal compute costs and network differences that exceed the compute premium.
- Export timestamped source and destination workloads and zones, directed bytes, byte semantics, coverage, and unknown traffic. Select one observation point for each direction. Compare results against known request and response payloads. Detect resets before aggregation and verify infrastructure measurements or provider billing in a future cloud run. [Prometheus counter functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- Freeze ranking decisions before a shared future holdout per cutoff. Report rank reversal frequency, selected candidate cost regret relative to the best feasible replay candidate, cross-zone bytes, p95 latency, error rate, availability during endpoint loss, restarts, CPU and memory pressure, and overhead. Set performance thresholds before testing and repeat in randomized block order.
- An implementable first milestone is a scripted A/B comparison with known payloads, test cases for a zero transfer rate, a ranking reversal and a rejected topology constraint, and one report artifact. A short run can calibrate measurement and verify the decision logic before the 7-, 10-, and 30-day experiments.

### Gaps

- A single-node Kind run can verify local instrumentation. Cross-zone behavior needs additional workers and distinct zone labels. Kind logical zones cannot establish cloud billing or real inter-zone latency and failure characteristics.
- Cloud validation needs a named region, specific network path, billing exports, and sufficient traffic for attribution. Quantify contamination from unrelated traffic before interpreting billing.

## How should costs be estimated?

### Takeaway

Estimate costs from node-hours and provider-specific metered transfer. Treat freed CPU and memory as capacity until a change affects billed node-hours or instance types.

### Cited Findings

- AWS Cost and Usage Reports identify direct inter-AZ transfer within a region with a regional transfer usage type. AWS documents inbound and outbound line items for applicable in-region transfer and says charges depend on service and source region. EKS guidance illustrates a path priced at USD 0.01/GB each way. [AWS Data Exports transfer charges](https://docs.aws.amazon.com/cur/latest/userguide/cur-data-transfers-charges.html), [AWS EKS networking cost guidance](https://docs.aws.amazon.com/prescriptive-guidance/latest/eks-cost-optimization/network-cost-reduction.html)
- OpenCost documents capacity and price metrics, including zone egress in USD/GiB. Use consistent byte-to-billing-unit conversions before comparing outputs. [OpenCost metrics](https://opencost.io/docs/integrations/metrics/), [OpenCost specification](https://opencost.io/docs/specification/)

### Inferences

- For one window, add billed node-hours times price, unique directed bytes converted into tariff units times each applicable metered rate, and incremental collection or inference overhead. Record a flow once at the measurement layer and apply each metered charge once at the billing layer. A request and response are distinct traffic, while source and destination observations of a single directed flow are measurement duplicates. Billing semantics can legitimately assign more than one charge per uniquely measured byte.
- Hypothetical check. A placement with USD 12/day compute plus USD 4/day network costs more overall than a placement with USD 14/day compute plus USD 1/day network. This reverses the compute-only ranking. Repeat with a zero network tariff and confirm the original rank.
- Keep same-zone direct traffic, cross-zone direct traffic, load balancers, NAT and egress as separate inputs. Start with direct paths and classify other paths and missing attribution separately. Vary tariffs and byte uncertainty to determine when the rank is robust.

### Gaps

- Realized savings depend on demand, scaling behavior, discounts, and the relation between observed and billable bytes. Verification with an actual billing export is pending.

## Which contribution remains defensible?

### Takeaway

Measured traffic has already been used to estimate network and instance costs and rank placements. Frame the paper as an evaluation of operator-reviewed recommendations under explicit constraints and quantify how the observation windows affect results.

### Cited Findings

- Rac and Brorsson’s *Cost-aware service placement and scheduling in the Edge-Cloud Continuum* describes a Kubernetes scoring plugin that uses a traffic exporter, historical communication and estimates of network and instance costs to rank candidate nodes. The model includes communications between pods and with external users. [Primary paper, section 4.4.2](https://orbilu.uni.lu/bitstream/10993/59936/1/3640823.pdf)
- Kubernetes SIG Scheduling maintains network-aware scheduling plugins. Default Kubernetes scheduling with the relevant placement and topology constraints is an independent comparison to the compute-only version of the study’s model. [Kubernetes scheduler-plugins](https://github.com/kubernetes-sigs/scheduler-plugins), [Kubernetes scheduler configuration](https://kubernetes.io/docs/reference/scheduling/config/)
- Cast AI documents cross-zone cost reporting and an AI assistant that can explain recommendations. [Cast Radar](https://cast.ai/platform/cast-radar/), [CastPilot](https://docs.cast.ai/docs/castpilot-assistant)

### Inferences

- Test whether independently validated directional byte observations change the rank and replay performance of operator-reviewed changes. Estimate uncertainty across observation windows and tariff choices. Use the same structured evidence for template and AI-generated reports if assessing decision accuracy, time, and unsupported statements. Keep feasibility checks and cost computations deterministic.
- Use public microservice call graphs to define edge structure and replay load. Treat byte sizes assigned to call counts as assumptions, and calibrate them with live measurement before inferring cost.

### Gaps

- These sources establish close overlap. A broader review should distinguish deployment-time placement, live rescheduling, routing, and operator recommendations before making a novelty claim.
