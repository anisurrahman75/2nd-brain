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

**Objective.** Pick the configuration with the largest capacity reduction of E against P, among configurations that meet every harm gate. Score it on cell a even IDs, then confirm it on cell a odd IDs and cells b–c. Writing this objective down before the search keeps the choice from drifting toward whichever metric happens to look best.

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

## 5. Cost

- **Compute.** Each configuration is one replay. Before searching, the replay scratch store has to be made compact. The exploratory preview showed that the current JSON-in-SQLite spool needs about 60 GB for 20% of cell a.
- **Paper.** The text says the configuration was tuned on development cells and fixed before confirmation. It reports the tuning log and the confirmation result as observed.
