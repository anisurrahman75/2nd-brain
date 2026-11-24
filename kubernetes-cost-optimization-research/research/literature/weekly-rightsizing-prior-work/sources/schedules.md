# Historical feedback and reservation schedules

## Has a system already adjusted per-workload headroom using historical errors?

### Takeaway

Google's Autopilot is a strong precedent for learning each workload's safety margin from prior over- and under-allocation. It also penalizes configuration changes. [Rządca et al., EuroSys 2020, §3.2](https://john.e-wilkes.com/papers/2020-EuroSys-Autopilot.pdf)

### Cited Findings

- Its Borg vertical recommender adjusts per-task CPU and memory limits. Its ensemble scores candidate models from observed overruns, underruns and limit changes with exponentially decayed costs. Selecting the lowest-cost model adapts the safety margin and decay rate. Real production outcomes complement offline trace tuning. [Autopilot, §§3.2 and 4](https://john.e-wilkes.com/papers/2020-EuroSys-Autopilot.pdf)
- Gibbs and Candès developed a general online method for adapting prediction sets under distribution shift. Long-run frequency results apply to their specified algorithm. [NeurIPS 2021](https://proceedings.neurips.cc/paper_files/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html)

### Inferences

- A credible study compares fixed versus empirically calibrated headroom on matched forecasts. It states exactly when calibration can use outcomes. Compare Autopilot conceptually as an online limit controller and use its change-count and shortfall tradeoffs to strengthen our request-schedule metrics. Empirical residual quantiles in a weekly report require independent coverage measurement.

### Gaps

- These sources do not establish that collecting errors in an operator report adds scientific novelty. Test forecast calibration and decision quality separately from presentation.

## Has a system already planned future resource reservations from seasonal history?

### Takeaway

ROS already converts recurring workload patterns into future reservations and corrects shortfalls online. The planning unit is a tenant's VM allocation demand across regions. [Shi et al., SoCC 2022, §6](https://shijiuchen.github.io/files/ROS.pdf)

### Cited Findings

- ROS studies four months of VM request traces for 20 large tenants. The previous week supplies the input to next-day CPU and memory curves per tenant and acceptable region group. Different models cover diurnal, persistent and irregular demand, and a live scheduler handles unplanned requests. [ROS, §§5–6](https://shijiuchen.github.io/files/ROS.pdf)
- The 2026 RSR arXiv paper explicitly evaluates day-ahead probabilistic forecasts for VM utilization with five-minute Azure average-vCPU measurements. Its final test period spans roughly a week in one setup. The authors state that memory time series were unavailable. [RSR, §§III–IV](https://arxiv.org/html/2607.24773v1)

### Inferences

- Distinguish the forecast horizon, age of observations and length of the evaluation period in any comparison table. A week of rolling day-ahead tests allows information unavailable when a seven-day schedule must be issued all at once. Compare a daily-refresh policy to quantify the operational price of a weekly cadence.

### Gaps

- These two studies supply no matched evaluation of pod RX/TX with per-container CPU and memory changes under a frozen seven-day request schedule. This is bounded to the programs and evaluations described here. The RSR arXiv source does not by itself establish peer review.

## Has staged prediction of traffic and resource demand already been tested?

### Takeaway

A 2026 private-cloud preprint predicts transaction rates and uses those forecasts to predict CPU, a direct precedent for two-stage modeling. [A Two-Stage Forecasting System for CPU Workload Prediction in Private Clouds](https://arxiv.org/abs/2609.03457)

### Cited Findings

- The study uses two XGBoost stages, application transactions per second, CPU traces from ten applications, expanding-window retraining and a 60-step analysis. It also evaluates over- and under-estimation separately. [Authors' paper, §§3–4](https://arxiv.org/abs/2609.03457)

### Inferences

- Include a two-stage forecast-then-regress baseline in addition to time-of-week percentiles. Compare transaction rate and byte rate where both exist. Forecasted bytes can vary with payload size even at constant request rate.

### Gaps

- A fixed physical duration for the reported 60 steps was not verified here. The arXiv version establishes preprint status; formal publication was not verified. The proposed experiment still needs fresh final-week data to say whether traffic adds information beyond calendar and resource seasonality.
