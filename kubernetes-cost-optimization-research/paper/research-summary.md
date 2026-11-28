# History-Aware CPU Cost Optimization for Cloud Workloads

A short summary for sharing by email. Last updated 2026-11-28.

## Problem

Cloud operators pay for the CPU they reserve, not the CPU they use. Most services reserve far more than they need, so a weekly rightsizing report that tells an operator what to request next week can cut cost directly. The open question is what evidence that report should trust. A workload's own history is specific to it, but after one week there is very little of it. Evidence pooled across the rest of the fleet is plentiful, but it may not fit this workload.

## Question

After a workload has completed a single weekly report, can its own history choose a cheaper CPU request schedule than a policy learned from other workloads, without more shortfalls or more request changes? If it can, is the gain truly personal, or would any equally fresh evidence give the same saving?

## Approach

- A selector scores twelve candidate weekly request schedules against the workload's last week. It combines those scores with a fleet prior, an empirical-Bayes shrinkage, and picks the cheapest schedule that meets a 5% shortfall target. At cold start it reduces exactly to the pooled fleet policy.
- **Cost** is reserved CPU-hours plus a penalty for each request change. Shortfall frequency, shortfall volume and change count are separate safety bounds.
- **Controls** separate personalization from freshness: a refreshed fleet policy and a matched other-workload policy see equally recent evidence.
- **Data:** the public Google Borg trace (ClusterData2019, eight cells, May 2019). Cell a is the pilot, cells b and c are for development, and cells d to h are held out for confirmation.
- **Rigor:** the protocol, thresholds and analysis code are frozen and hashed after the pilot and before any confirmatory outcome is seen, so the main result cannot be tuned after the fact.
- A matched Kubernetes replay will then test what enacting the recommended requests does in a live cluster.

## Progress so far

- The trace has been downloaded and verified locally. All event tables are complete for all eight cells, and CPU usage for the pilot cell is nearly complete.
- An eligibility funnel has run on every cell. It finds about 38,000 candidate jobs, of which roughly 31,000 stay eligible over trace days 7 to 28.
- Borg records how each job's requests were set. In the pilot cell, only about 17% of candidate jobs have human-set requests; the rest are managed by Borg's Autopilot. That gives a production comparison point alongside the human baseline.
- The replay, audit tooling and a full manuscript draft (ACM format) are in place. Policy results are still to come.

## Planned venue

Middleware 2027 (Experimentation and Deployment category, June 2027), with a journal such as *Software: Practice and Experience* as the alternative.
