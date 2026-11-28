From `paper/`, run `make funnel` to regenerate the per-cell table from the
eight checked-in event funnels under the Google 2019 experiment's
`results/funnel-local/`. Counts are transcribed by stage key. Running
intervals give upper bounds for eligibility until measured usage is joined.

`make figures` runs one script for each figure. Both read the experiment's
`results/confirm/summary.json`. To select a released confirmatory run in
another directory, use `make SUMMARY=/path/to/summary.json`. An absent file
produces a marked placeholder. A pilot or synthetic summary is rejected.

- `cells.py` reads the E versus P comparison, including the five cell
  estimates, equal-cell interval and equal-collection estimate. The summary
  supplies an interval only for the equal-cell estimate.
- `equivalence.py` reads the forward Q-grid versus E contrast normalized by P
  and plots its paired interval against the two-percentage-point margins.

Both scripts convert fractions to percent-axis units. All generated TeX goes
in `manuscript/.build/`. The default `make` target also builds the PDF.
