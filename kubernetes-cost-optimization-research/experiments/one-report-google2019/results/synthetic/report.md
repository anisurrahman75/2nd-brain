# SYNTHETIC — not evidence

| Pilot output | Value |
|---|---|
| Methods scored (k=1) | Autopilot-style, E, E-fixedK, O, P, Q-cont, Q-grid, VPA-style, last-hour, last-winner, matched, p95, p99, peer3, refresh, related |
| Eligibility | week-2/3 dispositions {(2, 'closed'): 7, (2, 'abstain'): 1, (3, 'closed'): 6, (3, 'attrition'): 1}; 6 paired at day 28 |
| Exposure | 1008.000 instance-hours, 28.78309 normalized CPU-hours; 0.000 h running without accepted samples |
| Trace exceptions | {} |
| Selection | distinct schedules per job [(1, 7), (3, 7), (5, 7), (7, 7), (9, 7), (11, 7)]; crossings 21; cost rank reversals 3; E fallback 1/6 |
| E differs (fraction) | {'P': {'policy': 0.3333333333333333, 'schedule': 0.3333333333333333}, 'refresh': {'policy': 0.6666666666666666, 'schedule': 0.6666666666666666}, 'matched': {'policy': 0.3333333333333333, 'schedule': 0.3333333333333333}} |
| Reservation | E/P reduction -16.4838%; 95% bounds [-52.1189%, 0.0000%]; approximate MDE 37.23%; target 5% |
| Harms | frequency excess, V_E−1.10 V_P per h, changes: (-0.007936507936507936, -0.00012225595238095238, 5.0); one-sided bounds [0.0, -5.845734126984128e-05, 10.0]; limits .01, 0, 1 |
| Concentration | largest decile contributed -1.0020000 of -6.3804000 units change; reductions and harms after exclusion (-0.1436906899204915, -0.005952380952380952, -0.00012548333333333334, 2.8) |
| Matching | unrelated support 6/6; counts by (cell, donor) {('a', 5): 2, ('a', 3): 1, ('a', 9): 1, ('a', 11): 1, ('a', 13): 1}; squared distances [7.079, 0.7131, 0.7131, 0.1726, 0.11, 0.0763] |
