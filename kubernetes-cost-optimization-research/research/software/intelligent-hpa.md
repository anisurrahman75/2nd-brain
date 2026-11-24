# CyberAgent Intelligent HPA

## Research relevance

Intelligent HPA forecasts a workload metric and feeds the prediction into Kubernetes replica scaling. Its Python fitting job uses Prophet. The estimator can shift predictions forward by the workload's readiness time, so replicas can start before a recurring peak. The generated HPA also considers observed load. The project documents both Datadog and Prometheus integration. These details describe the source at revision 8c95b746, without a deployment or benchmark in our lab. [Controller documentation](https://github.com/CyberAgent/intelligent-hpa/blob/8c95b746dffce7173e3c125e7f547a37d37c44ab/README.md) · [Forecast model](https://github.com/CyberAgent/intelligent-hpa/blob/8c95b746dffce7173e3c125e7f547a37d37c44ab/fittingjob/fittingjob/model.py)

## Public sample data

Six CSV files contain a timestamp and one metric value at five-minute intervals. The sample descriptions cover a 25-day square wave, four 30-day series, and a 40-day series with a sharp drop. They provide examples of seasonality, anomalies and changes in demand. The sample documentation leaves metric units and production provenance unspecified. The files lack pod and node identities, traffic destinations, billing rates and service outcomes. [Sample files and descriptions](https://github.com/CyberAgent/intelligent-hpa/tree/8c95b746dffce7173e3c125e7f547a37d37c44ab/fittingjob/sample)

## Forecasting fixture and optional replica-scaling comparison

Use the last seven days of the 40-day series as a common holdout. Fit each model on the preceding 7, 10 or 30 days. Compare a same-hour-last-week forecast with the upstream Prophet model at the same lead time. Record absolute forecast error and the magnitude of underprediction at peaks. This tests whether longer observation improves forecasts when demand changes.

As an optional replica-scaling extension, give reactive HPA and Intelligent HPA the same workload, resource requests, replica bounds and load target. Measure replica-hours, node-hours, latency and errors under the same replay. Price node-hours according to the test environment. A reduction in replica-hours yields a compute saving only when it changes billable capacity under that pricing model.
