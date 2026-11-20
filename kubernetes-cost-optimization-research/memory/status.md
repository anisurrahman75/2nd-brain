# Research status
The collector and six-hour analysis job are deployed on the original host. Use make report to check current coverage. The software screens workload resource requests and reports counter deltas. Flow attribution, cloud billing validation and VM importing remain open.

Next VM task: implement a Materna importer and verify Trace 3 member 01.csv yields 10,368 distinct five-minute samples. Compare 7-, 10-, and 30-day lookbacks at the February 3 cutoff. See [VM data survey](<../research/reports/VM and server workload datasets.md>).

Next Kubernetes task: extend the fixed-payload routing experiment with directional flow bytes and latency during endpoint removal. Baselines are indexed in [experiments](../experiments/README.md).
