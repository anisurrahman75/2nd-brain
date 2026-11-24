# Predictive vertical rightsizing

## Which papers address the same decision?

### Takeaway

PreVA and Theta-Scan already predict CPU and memory for vertical scaling. Theta-Scan also selects time scales using previous forecasting performance and measures the duration and magnitude of shortfall or excess capacity. [PreVA](https://doi.org/10.22967/HCIS.2024.14.041) · [Theta-Scan, sections 3–4](https://upcommons.upc.edu/bitstreams/930b20d3-7eb2-4ef8-a22b-022d7eb3dd59/download)

### Cited Findings

- Jeon, Jeong and Jeong, *PreVA*, Human-centric Computing and Information Sciences (2024). The multi-bidirectional GRU takes features extracted from CPU and memory history. The system plans scaling commands for the coming ten minutes and updates its model with newly collected resource data. The article reports offline resource-allocation comparisons. [Publisher article](https://doi.org/10.22967/HCIS.2024.14.041)
- *Theta-Scan*, IEEE CLOUD (2021), detects recurring patterns in container CPU and memory history, fitting Theta models at multiple scales. Its model selection uses earlier prediction errors. Experiments use approximately 300 IBM Cloud executions lasting hours to weeks and compare alternative forecasters including nearest neighbours. The evaluation measures accumulated excess and deficit and time spent above or below demand. [Authors’ manuscript](https://upcommons.upc.edu/bitstreams/930b20d3-7eb2-4ef8-a22b-022d7eb3dd59/download)
- Bora, Kartsakli and Quiñones, *Temporal Fusion Transformer Based Vertical Scaling Management for Kubernetes*, IEEE CLOUD (2025). The authors use 25-second input and output windows, multiple quantiles and high-frequency memory measurements to resize memory for three small language models under simulated demand. [University record](https://hdl.handle.net/2117/456140) · [Method, section III](https://upcommons.upc.edu/server/api/core/bitstreams/c4e9f266-395b-4825-a6b0-56b5d1615b98/content)
- Rattihalli et al., *Exploring Potential for Non-Disruptive Vertical Auto Scaling and Resource Estimation in Kubernetes*, IEEE CLOUD (2019). RUBAS derives resource estimates from profiled demand with a median and a buffer for positive deviation, then checkpoints and migrates running containers. It evaluates scientific workloads against VPA. [Primary paper](https://par.nsf.gov/servlets/purl/10185523)

### Inferences

- Describe the paper as a test of the added value of traffic and residual calibration for schedules frozen a week in advance. A generic claim to invent forecasting, headroom, updating estimates, or seasonal vertical sizing would have direct counterexamples.

### Gaps

- The PreVA publisher's search-indexed text verified the ten-minute planning interval and update mechanism. Direct access to the paper was interrupted by its JavaScript access gate.

## Which traffic precedent strengthens the comparison?

### Takeaway

Prior work already studies application request volumes and CPU prediction in Kubernetes. [Fog et al., IEEE SOSE 2025](https://doi.org/10.1109/SOSE67019.2025.00022)

### Cited Findings

- Fog et al. evaluated 29 statistical and neural forecasters using a production FinTech workload. The authors frame their task as predicting CPU utilization from service request volumes and report strong performance from exponential smoothing. [Publisher paper](https://doi.org/10.1109/SOSE67019.2025.00022) · [Authors’ full text](https://oulurepo.oulu.fi/server/api/core/bitstreams/5f904de2-592f-4b16-a297-ad886fac94d4/content)

### Inferences

- Explicitly test whether pod receive/transmit byte rates add information after accounting for calendar and resource history. A useful stress test changes payload size and request-processing cost independently. Forecast traffic using only data available at the weekly issue time.

### Gaps

- Request counts and byte rates measure different phenomena. Fog et al.'s abstract alone cannot establish an incremental benefit of pod byte counters for memory requests or an operator's week-ahead schedule.

## What comparison would demonstrate a contribution?

### Takeaway

Use a strong seasonal resource-only forecaster alongside native VPA and simple baselines. Distinguish a fixed weekly decision from continuously updated online VPA decisions. [Theta-Scan](https://upcommons.upc.edu/bitstreams/930b20d3-7eb2-4ef8-a22b-022d7eb3dd59/download) · [Upstream VPA documentation](https://kubernetes.io/docs/concepts/workloads/autoscaling/vertical-pod-autoscale/)

### Cited Findings

- The Kubernetes VPA considers current and historical CPU/memory consumption and OOM events and produces current per-container recommendations. [Official VPA description](https://kubernetes.io/docs/concepts/workloads/autoscaling/vertical-pod-autoscale/)

### Inferences

- Fix a common cutoff, resource targets, horizon, schedule discretization and lookbacks. Cross traffic on/off with margins fixed/calibrated from prior *issued and completed* weeks. Match excess reservation against shortfall frequency and severity. A lab replay should measure actual application impact independently. An adapted Theta-based baseline identifies whether success is explained by ordinary seasonality.

### Gaps

- This targeted review cannot establish priority for the complete combination. None of these sources alone proves that a weekly schedule saves capacity or money in our environment.
