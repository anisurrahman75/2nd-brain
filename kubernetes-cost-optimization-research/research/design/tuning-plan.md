# Tuning before the freeze

**Status.** Proposed on 2026-11-30. The goal is the strongest method we can find before the protocol freeze, and a headline result that reviewers will accept.

**The rule.** Tune as hard as we like on development data. Freeze the winning configuration. Then run the sealed confirmation cells d–h once, and report whatever they show. The freeze is what turns a large tuned improvement into a publishable claim. If a reviewer can see that d–h influenced the configuration, the paper loses its main defence against "you overfit the trace".

## 1. Data available for tuning

| Data | Use |
|---|---|
| Cell a, even collection IDs | Search: try every configuration. |
| Cell a, odd collection IDs | Check: confirm the chosen configuration did not overfit the search half. |
| Cells b–c | Second check on other cells, and the final choice among the top few configurations. |
| Cells d–h | Sealed. Not opened until the freeze record is written. |

## 2. Knobs to tune

The **resource** column marks knobs that belong to one resource only.

| Knob | Registered now | Search range | Resource |
|---|---|---|---|
| Risk levels τ | CPU .80–.99; memory .95–1.0 | finer grids, e.g. CPU .70–.995 | both |
| Changes per day K | 1, 2, 4 | add 3, 6, 8 | CPU |
| Headroom h | 1.0, 1.1, 1.2 | 1.0–1.3 in steps of .05 | memory |
| Memory block length | 168 h | 168, 84, 24 h | memory |
| Shortfall target ε | CPU 5%; memory 1% | CPU 2–10%; memory 0.5–2% | both |
| Change penalty γ | .005 | 0–.02 | both |
| Prior strength n₀ | 2 | 0, 0.5, 1, 2, 4, 8 | both |
| Q tracker step η | 1.0 | 0.25–2 | both |
| Kernel bandwidth b | 1 | 0.5, 1, 2 | both |
| Recent-level shift | on | on, off, half-weight | both |
| Lookback | 7 days | 7 days fixed (the trace limits it) | both |
| Prior pooling | whole cell | whole cell, same user, same logical name | both |

## 3. How we pick the winner

**Objective.** Minimize E's absolute reserved unit-hours among trials that pass the one-sided frequency, excess-volume and change bounds against the registered pooled policy P and both freshness controls. Search on even IDs in a, then check the finalists on odd IDs in a and on b–c.

Fit registered P once per resource on the same development input and training split for the whole sweep. Before evaluating variants, fix the day-21 collection-weeks with a scored registered replay and known original trace requests throughout measured time. For a sweep containing joint trials, take the intersection across the two registered resources. Score each issued schedule on all the registered resource's matured peak observations, including pieces missing cache. Charge registered P for an unscorable collection-week or an inactive resource. A joint trial falls back on both resources if either cannot score the week.

Report absolute reservation for E, registered P and the original requests integrated over the same pieces, percentage reductions against both references, fallback weeks, missing exposure and harms. Rank by increasing reserved unit-hours, or CPU unit-hours + 0.5 × memory unit-hours for every entry in a sweep containing a joint trial. Use the settings digest to break exact ties. Keep the trial-specific E/P comparison for the personalization analysis.

**Search.** Use one stage per knob family, in this order:

1. τ, K and h, which shape the candidate schedules.
2. ε and γ.
3. n₀ and η.
4. Forecaster settings.

Keep the top 5 configurations after each stage, rather than a single winner.

**Overfitting check.** If the gain on the check halves falls below half of the search-half gain, prefer a simpler configuration that is closer to the registered one.

**Bookkeeping.** Log every configuration tried, its development numbers and the date. This log becomes a supplementary table in the paper: reviewers trust a reported tuning budget far more than an unreported one.

## 4. If gains stay small

Try these steps in this order, all before the freeze:

1. **Narrow the headline population.** Use workloads that are over-provisioned by the human-set request. Define this from lookback data only, for example as the share of the request used at p95 below 50%. Report the full population alongside it.
2. **Make the headline the comparison against the human-set request** (the trace's original request). The E-vs-P comparison then becomes the secondary, method-isolating claim.
3. **Lower the success threshold.** The registered threshold is a 5% reduction against P. A 3% threshold, set before the freeze, is still a defensible effect for a fleet.
4. **Add a stronger method variant**, for example per-instance rather than per-collection requests, and register it as E2.

Each of these is legitimate before the freeze, and none is legitimate after it.

## 4a. Method changes that can save more

The maintainer allows changing anything before the freeze (2026-11-30). These are ranked by expected saving:

1. **Hourly CPU schedules.** Use K = 24, with the 168-hour forecast quantile per hour of the week instead of a block maximum. Block maxima waste capacity on every off-peak hour of the block.
2. **Per-instance requests.** Size each instance separately inside a collection, rather than giving every instance the collection-wide maximum.
3. **Memory without page cache.** Size memory to peak usage minus reclaimable page cache. Count a shortfall only against non-cache memory, and keep the OOM proxy as a check.
4. **Daily memory blocks with in-place resize.** These shrink memory overnight. Charge γ per change to cover restart risk.
5. **Pooling from similar workloads.** Draw E's prior from the same user or the same logical job name, rather than from the whole cell.
6. **Joint CPU and memory selection.** Minimize CPU + ρ × memory under both shortfall targets, so that a slightly looser CPU setting can pay for a tighter memory one.

Each variant runs through the same scorer and gates. A variant that wins on development data becomes E before the freeze, and the old E stays in the paper as an ablation.

### Sweep configuration and accounting

Supply a JSON array to `run.py --configs`. Each object configures the active CPU or memory replay. `{}` is the registered configuration. The following keys implement §§2 and 4a.

| Configuration key | Meaning and domain |
|---|---|
| `taus` | Increasing grid in (0, 1]. |
| `second` | CPU grid of integer K dividing 24, including 24 for hourly quantiles. Memory grid of positive headroom values. |
| `memory_block_hours` | 168 (registered), 84 or 24 hours per request block. |
| `eps`, `gamma` | Feasible risk fraction in [0, 1] and nonnegative charge per change. |
| `n0`, `eta` | Nonnegative shrinkage strength and tracker step. |
| `bandwidth`, `recent_shift` | Positive calendar exponent divisor and shift multiplier of 0, 0.5 or 1. Boolean false/true also toggle the shift. |
| `per_instance` | Boolean, default false. Use each replica's own seven-day history when observed every day, otherwise use the collection curve. |
| `observation` | Memory peak (default `"peak"`), `"complete_peak"` or `"without_cache"`. The latter two require audited paired peak/cache windows. |
| `prior_pool`, `min_collections` | `"cell"` (default), `"user"` or `"logical_name"`. A group needs at least this many distinct eligible training collections (positive integer, default 2). Use the cell mean otherwise. |
| `joint`, `cpu`, `memory` | Set `joint` to true and supply resource overrides in the two nested objects. Requires paired development inputs in a CPU sweep. |

For per-instance schedules, integrate reservation and positive excess against each instance's issued request. Count hits per observed instance-hour. Simultaneous changes across replicas count once per collection at each changed hour, including the fallback template. The single-resource objective retains collection-scale normalization. For joint selection, use reserved unit-hours plus γ per change for each resource, then minimize CPU cost + 0.5 × memory cost subject to both ε bounds. Separate constraints and a Cartesian policy grid make the two feasible component minima exact. At an infeasible update, both arms fall back to P. Pair development and feedback at their respective cutoffs and evaluate on common matured jobs.

Grouped priors use that cell's development reports and issue-time metadata. Keep P fixed and apply the same target prior to E and the freshness controls. Cache-adjusted selection uses the memory extension's complete-case denominator, unadjusted peak companion and descriptive OOM proxy. Each trial records its UTC date, settings digest, input and code digests, development split and gated comparisons in the append-only tuning log. The [experiment README](../../experiments/one-report-google2019/README.md#development-configuration-sweeps) gives the CLI, registered defaults, input requirements and output fields.

## 5. Cost

- **Compute.** Each configuration is one replay. Before searching, the replay scratch store has to be made compact. The exploratory preview showed that the current JSON-in-SQLite spool needs about 60 GB for 20% of cell a.
- **Paper.** The text says the configuration was tuned on development cells and fixed before confirmation. It reports the tuning log and the confirmation result as observed.
