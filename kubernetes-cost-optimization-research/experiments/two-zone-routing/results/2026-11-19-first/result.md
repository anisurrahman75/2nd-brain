# Two-zone routing experiment

Local Kubernetes 1.36 kind cluster with two nodes labeled as logical zones.
A client in lab-a made 100 requests per case. Successful responses carry a zone
marker and a fixed 32 KiB payload. Counts are application response-body bytes.

| Case | Requests | Errors | Remote responses | Remote response-body bytes |
| --- | ---: | ---: | ---: | ---: |
| default | 100 | 0 | 54 | 1769796 |
| prefer | 100 | 0 | 0 | 0 |
| fallback | 100 | 0 | 100 | 3277400 |

The fallback case scales the local endpoint to zero and waits for remote routing
before sampling. The experiment measures healthy-path behavior and post-convergence
fallback, with no estimate of failure transition time, provider-metered bytes,
latency impact, or cloud bill savings.

Request-level observations are in [requests.csv](requests.csv).
