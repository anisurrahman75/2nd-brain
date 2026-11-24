# Replay-validated cost recommendations

Earlier alternative paper proposal, superseded by the author’s weekly workload forecasting design. Reuse its chronological replay and frozen decisions to score forecasts against the next week. Its savings hypotheses and task list belong to the earlier proposal. See the [current paper design](../../paper/draft.md).

<details>
<summary>Original research notes and proposals from this search</summary>

**Backbone proposal: treat every cost recommendation as a forecast of the bill, and backtest the recommendation engine the way forecasters backtest models — freeze recommendations at each cutoff, replay them against the same future demand, and report four measured quantities (savings error, recommendation churn, interaction error, coverage calibration) across 7-, 10-, and 30-day windows for compute-only and compute-plus-flow variants.** The engine scores itself. This converts the documented weakness of every surveyed system — unvalidated savings projections — into the paper's central evaluation, and it unifies the three research questions already in the [draft](../../paper/draft.md). [Recommendation-mechanism survey](historical-traffic-cost-recommendations.md), [trace-driven methodology note](../surveys/trace-driven-workloads/review.md)

## The idea in one paragraph

At every cutoff, generate candidate actions from the lookback window: request right-sizing (percentile-plus-headroom, VPA-style), node consolidation (simulated rescheduling under real constraints), and traffic-aware actions that only measured directional flows can produce (co-locating a service with its top caller, same-zone routing, consolidation shaped by traffic). Score each candidate — and the candidate set jointly — against a bill model (node-hours × price plus each metered transfer leg × rate), under scheduling, availability and disruption constraints. Then replay: apply the frozen recommendations against the same future demand in simulation and in lab validation runs, and measure what actually happened. The headline result is the **savings error** distribution (modeled minus realized bill change) per window length and per recommendation type, plus how stable and how well-calibrated the recommendations were. No surveyed system computes this.

## Why this improves each surveyed mechanism

| Surveyed mechanism | Documented weakness (evidence from the survey) | The replay improvement |
| --- | --- | --- |
| Vendor percentile recommenders ([VPA](https://github.com/kubernetes/autoscaler/tree/master/vertical-pod-autoscaler), [GKE](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/optimize-workload-resource-utilization), [Cast AI](https://docs.cast.ai/docs/workload-autoscaling-configuration), [Kubecost](https://www.ibm.com/docs/en/kubecost/self-hosted/2.x?topic=savings-container-request-right-sizing-recommendations)) | Savings are projections from request-cost arithmetic; GKE's docs explicitly say they are not guarantees; no system measures whether savings materialize | Every recommendation carries an empirically measured savings error against a common future holdout |
| VPA confidence multipliers | Confidence widens only with sample count; [open VPA issue #10022](https://github.com/kubernetes/autoscaler/issues/10022) reports ~30% CPU-target oscillation on completely stable workloads, with [long-standing instability reports](https://github.com/kubernetes/autoscaler/issues/5426) in recommendation-only mode | Confidence additionally reflects window length and metric/flow coverage, and it is calibrated on holdouts: does "high confidence" actually realize savings more often? |
| Compute-only scope (all vendor recommenders) | Network cost lives in separate dashboards, never in the recommendation objective | Traffic-derived actions are first-class candidates scored by the same bill model with metered legs counted once |
| Independent ranking (all vendor recommenders) | Recommendations are ranked and their savings summed independently, although actions interact (right-sizing a caller, moving its callee, and consolidating nodes change each other's effect) | Joint evaluation of the candidate set before totals; the gap between summed and joint estimates is itself reported as **interaction error** |
| Host-network joint optimizers (Mahout, Rac and Brorsson, Aceso) | Optimize placement once at scheduling or deployment time; no operator-facing report, no savings accountability | Recommendations are periodic, evidence-carrying, and validated; the optimizer's output is checked against realized demand |
| Fixed lookback windows (industry convention) | Minute-scale in the forecasting literature, 7–30 days by vendor convention; nobody compares windows on one holdout for recommendations (as opposed to forecast MAPE) | The window comparison is the studied variable: accuracy, stability and lag are reported per window |

## The continuous-agent framing

The intended product is an agent that runs continuously in the cluster and generates reports. That framing adds three research objects that only exist for *reporting* agents, and none of them appear in the surveyed literature:

1. **Churn-aware reporting policy.** A controller that oscillates can be damped, but a reporting agent that flips its advice between cycles destroys operator trust. The agent needs an explicit policy for *when its recommendation set is stable enough to re-report*, measured by the churn metric below. The VPA oscillation issue (#10022) is the motivating failure; no surveyed system defines a stability rule for advice.
2. **Cadence versus window.** Report frequency and lookback window interact: a 7-day window reported hourly churns differently from a 30-day window reported daily. The replay harness measures this jointly instead of treating cadence as a product default.
3. **Grounded report generation.** The LLM or template that renders the report consumes the same decision records; the measured outcome is the unsupported-claim rate plus reviewer decision accuracy and time. This bounds the AI-agent claim to something evaluable.

Report-only scope is the right call: the surveyed gap is in validated advice, not actuation, and a read-only agent avoids the safety surface of an acting one.

## The four measured quantities

1. **Savings error** — modeled bill delta of an applied recommendation minus its realized bill delta on the same future demand. Reported as a distribution per recommendation type and window. This is the paper's headline metric and, in this survey, nobody's.
2. **Recommendation churn** — how much the recommendation set changes between cutoffs: Jaccard overlap of the top-k sets plus the magnitude of request changes. Motivated by the documented VPA oscillation; formalizes the stability claim already in the draft's abstract.
3. **Interaction error** — the sum of individually estimated savings minus the jointly evaluated savings of the candidate set. Positive values quantify the overestimation that independent ranking produces.
4. **Coverage calibration** — recommendations carry confidence from window length and metric/flow coverage; the replay tests whether higher confidence correlates with smaller savings error (a calibration curve, in the spirit of conformal prediction but applied to bills rather than demand).

## Testable hypotheses, mapped to the draft's research questions

- **H1 (RQ1):** adding measured flow data changes which actions are feasible or top-ranked, relative to compute-only analysis. Measured as rank changes and as actions only flow data unlocks (co-location of measured talkers, same-zone routing).
- **H2 (RQ2):** savings error and churn vary with window length, with a measurable trade-off: longer windows suppress churn but lag demand shifts (drift). This turns "which window?" from a convention into an answered question.
- **H3:** independent ranking overestimates total savings; the interaction error is materially positive on workloads with measured cross-service traffic.
- **H4:** coverage-based confidence is predictive of realized savings accuracy (calibration), so operators can trust recommendations proportionally to their measurement quality.
- **RQ3 (AI report versus template)** stays as drafted, using identical recommendation records from this engine.

## Evaluation mapping to assets we already have

| Asset | Role in the backbone |
| --- | --- |
| CODEF (done), Materna, KubeWatch, CERIT-SC, Athena | Compute-only replay backtests: baselines (VPA-config, Cast AI-config, resource-only ranking) scored per window on common holdouts. Materna's 36 uninterrupted days are the first full 7/10/30 comparison |
| 30-day lab evidence with flows and zones | The full engine: traffic-aware candidates, joint scoring, interaction error, coverage calibration |
| Two-zone routing lab | Realizes and validates the network actions (same-zone routing, endpoint removal) |
| FOCUS sample plus provider rate tables | Unit-tests the bill model before any cloud spend; billing reconciliation stays the separate future step the draft already defines |
| Collector coverage records | Inputs to coverage-aware confidence |
| SAP Cloud Infrastructure Dataset (Uhlig et al. 2025, surfaced in the novelty search) | A later addition candidate for production-scale container replay; unverified, catalog before use |

## Novelty check results

Adjacent work exists and must be cited: conformal-prediction demand intervals for right-sizing ([Majd et al., WI-IAT 2025](https://arxiv.org/abs/2607.24773)) — uncertainty for demand, not bills, no traffic, no operator recommendations; thesis-level closed-loop EC2 validation frameworks that check post-change outcomes but not across windows or recommendation types; stability-aware autoscaling papers that damp controller oscillation rather than measure recommendation churn; host-network joint optimization as an optimizer, never as recommendation accounting; and vendor savings projections that are explicitly unvalidated. In this survey we found no system that computes savings error, churn, or interaction error for operator-facing cost recommendations, and none that scores traffic-aware versus compute-only recommendations on a common holdout. The claim should therefore be phrased as "we did not find" with a broader review before submission, as the draft already requires.

## Risks and existing mitigations

- **Replay is not a real bill.** Mitigation: the bill model is validated against FOCUS records and rate cards, and selected recommendations are applied in the lab (draft evaluation step 3) so at least some realized values are measured, not simulated. Billing reconciliation remains the stated separate step.
- **Replay assumes workload continuity.** Mitigation: demand drift between windows is measured and reported as part of H2 rather than assumed away.
- **Scale of the lab.** Mitigation: public-trace backtests carry the window comparisons; the lab carries the flow-dependent quantities on a documented topology.
- **Novelty risk.** Mitigation: the claim is the combination plus the measured quantities; each ingredient cites its nearest prior art honestly.

## Next executable steps

1. Extend the analysis runner with the replay harness: at each cutoff, freeze recommendations, apply to the future window, emit savings error per mechanism. First on CODEF and Materna (compute-only), then the lab.
2. Specify churn concretely (top-k Jaccard plus request-change magnitude) in the experiments README before implementing.
3. Design the interaction-error experiment on the lab: a consolidation candidate plus a same-zone routing candidate whose individual estimates exceed their joint effect.
4. On acceptance: fold this into the draft's abstract, system and evaluation sections, and record the decision in memory/decisions.md.

Verification status: the surveyed weaknesses cited here come from the recommendation-mechanism survey note and its sources; the VPA oscillation issue number was confirmed through search listings this session (the issue threads themselves were not fetched), and the conformal-prediction paper and SAP dataset rest on their abstracts and listings (the dataset pages were not fetched); the four measured quantities and hypotheses are this project's own design and have no external source to verify.

</details>
