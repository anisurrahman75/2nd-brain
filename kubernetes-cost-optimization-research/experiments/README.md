# Experiments

The next experiment is a weekly CPU and memory forecast evaluated with and without pod traffic, followed by a rolling comparison of fixed and feedback-calibrated headroom at both weekly and monthly cutoffs. The [roadmap](../research/roadmap.md) describes the work. The existing experiments below provide supporting measurements.

- [Collection lab](collection-lab/README.md) supplies synthetic demand for continuous sampling.
- [CODEF CPU](codef-cpu/README.md) evaluates a headroom rule on public data.
- [Two-zone routing](two-zone-routing/README.md) tests locality and post-convergence fallback.
