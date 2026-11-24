# Candidate paper titles

Choose the submission title after the held-out experiments, based on the finding the paper can best support.

| Candidate title | Best fit |
| --- | --- |
| **When Does Pod Traffic Help Right-Size Kubernetes Workloads a Week Ahead?** | Weekly-specific option if the main experiment identifies which workloads and forecast horizons benefit from traffic. |
| **Forecasting Weekly CPU and Memory Demand in Kubernetes from Pod Traffic and Resource History** | A descriptive title if the paper gives equal weight to the algorithm, telemetry, and evaluation. |
| **Can Last Week’s Forecast Errors Improve This Week’s Kubernetes Resource Requests?** | If comparing fixed and feedback-adjusted safety margins yields the clearest result. |
| **How Far Ahead Can We Right-Size a Kubernetes Workload?** | If the strongest finding is how recommendation quality changes from day one to day seven. |
| **Seven, Ten, or Thirty Days of History for a Week of Kubernetes Resource Requests?** | If comparing observation windows on the same future weeks becomes the central experiment. |
| **Weekly Kubernetes Rightsizing Under a Budget of Request Changes** | If the paper evaluates how much capacity operators can release with a limited number of scheduled changes. |
| **Reserved Capacity and Missed Peaks in Week-Ahead Kubernetes Rightsizing** | If the tradeoff between released core-hours or GiB-hours and the severity of demand shortfalls best explains the results. |

## Titles emphasizing compute cost

| Candidate title | Best fit |
| --- | --- |
| **Workload Forecasting for Kubernetes Cost Optimization** | Preferred working title for either cadence or both. |
| **Weekly or Monthly? Comparing Forecast Schedules for Kubernetes Cost Optimization** | If the main finding explains the value of weekly revisions relative to the frozen monthly plan. |
| **When Can Traffic-Aware Rightsizing Reduce Kubernetes Compute Costs?** | If the evaluation identifies when changing CPU and memory requests reduces billable capacity. |
| **From Pod Traffic to Cloud Bills: Evaluating Weekly Kubernetes Rightsizing** | If the paper traces recommendations through node-hour changes to measured cloud charges. |
