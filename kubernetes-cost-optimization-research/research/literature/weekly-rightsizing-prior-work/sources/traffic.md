# Traffic signals and microservice resource forecasts

## Who already predicts both CPU and memory using traffic?

### Takeaway

Al Qassem et al. give a direct prior example of using network input and output with historical CPU and memory to drive container autoscaling. [IEEE Access article](https://doi.org/10.1109/ACCESS.2023.3234021)

### Cited Findings

- *Proactive Random-Forest Autoscaler for Microservice Resource Allocation*, IEEE Access 11 (2023), 2570–2585. The forest takes CPU and memory usage plus input and output throughput for network and disk. Algorithm 1 samples every five seconds for one minute, predicts near-future CPU and memory, then chooses replica count from CPU and a vertical memory limit from predicted memory. The authors select a 15% memory safety margin in an experimental sweep. The training and validation workload included Bitbrains VM traces, and the container prototype runs on Docker. The monitoring cycle and the trace sampling interval are different. [Article and bibliographic record](https://khazna.ku.ac.ae/en/publications/proactive-random-forest-autoscaler-for-microservice-resource-allo/) · [Authors’ article text, sections III–V](https://www.researchgate.net/publication/366841998_Proactive_Random-Forest_Autoscaler_for_Microservice_Resource_Allocation)

### Inferences

- Predicting CPU and memory from RX/TX is established. Our comparison can test the value of a traffic forecast available at a weekly issue time, separate quantiles for request recommendations and headroom updated from completed reports. Preserve CPU-driven replica count and memory-limit outputs when describing their system. A horizon-adapted forest would be a newly configured baseline.

### Gaps

- The minute control cycle is explicit. A held-out evaluation of 168-hour schedules or calibration from frozen weekly predictions was not identified in this paper. These observations apply only to this source.

## What does application-level traffic reveal about sizing?

### Takeaway

Taheri et al. model CPU and memory as functions of a controlled load variable and show how to build comparable pod-level measurements. This study treats network RX/TX as prediction targets. [UCC paper](https://doi.org/10.1145/3603166.3632166)

### Cited Findings

- *Using Machine Learning to Predict the Exact Resource Usage of Microservice Chains*, IEEE/ACM UCC 2023. In Google Online Boutique on Kubernetes, Locust supplied a configured user count. Each per-pod model takes user count and estimates one response variable, including CPU, memory, network received or network transmitted. Training density varies by the increment in user count. The evaluated task is response under a load scenario. [Author-deposited full paper, sections 3.2–3.3 and 4](https://www.diva-portal.org/smash/get/diva2%3A1869851/FULLTEXT01.pdf)

### Inferences

- Use controlled concurrency as a demand reference in replay. Alter payload size and processing intensity separately. This identifies conditions where bytes alone predict poorly. Score the learned weekly traffic profile separately from the resource model.

### Gaps

- User count is supplied by the experiment. Accuracy at a given user count does not establish whether next week's load can be forecast.

## Is correction after a bad forecast already studied?

### Takeaway

An earlier system couples forecasts to a faster corrective loop for network-driven VM counts. A feedback claim needs the exact feedback rule and decision horizon. [Sensors paper](https://www.mdpi.com/1424-8220/23/23/9436)

### Cited Findings

- *An Autoscaling System Based on Predicting the Demand for Resources and Responding to Failure in Forecasting*, Sensors 23 (2023), 9436. The system generates predictions on a five-minute cycle. Between predictions it compares received network throughput to VM throughput capacity at minute intervals and can recalculate the number of VMs. [Full paper, sections 3.1–3.4](https://www.mdpi.com/1424-8220/23/23/9436)

### Inferences

- Their feedback is a within-cycle corrective action. Our planned feedback estimates next report's resource-specific margin from archived forecast errors and issues an operator-reviewed schedule. Compare with fixed-margin and no-traffic controls.

### Gaps

- These focused primary sources cannot establish priority across the entire rightsizing literature.
