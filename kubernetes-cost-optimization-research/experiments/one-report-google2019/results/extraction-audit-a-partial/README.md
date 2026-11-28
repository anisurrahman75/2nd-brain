# Partial extraction audit, cell a

The snapshot covers finished usage shards 000000000000 through 000000000044. The download was still running. The 5,183,134 source rows include 417,241 outside the extraction start-time range. All 4,765,893 retained rows belong to candidate job tasks with explicit zero alloc ID. The full event histories provide the running-time denominator. Repeat the audit on the completed download before interpreting coverage or pilot eligibility. [Shard hashes and counts](usage-shards.csv) · [Population](population.csv) · [Schema](schema.txt) · [Snapshot](snapshot.json)

| Check | Partial result |
|---|---|
| Clock | Day zero begins at 600,000,000 µs, May 1 2019 at 07:00 UTC or 03:00 in New York. Hour one begins at 4,200,000,000 µs. The day-seven issue is at 605,400,000,000 µs. |
| Multiplicity and overlap | Eight extra copies left 4,765,885 distinct windows. Both sides of an overlap were quarantined, affecting 308 distinct windows. |
| Interval conservation | The distinct windows cover 1,208,924,205,000,000 µs before and after splitting, summed across windows. All 3,668,700 accepted windows had contiguous pieces, and their integrated CPU agreed within the per-window tolerance. |
| Request join | All 4,765,885 distinct windows had a preceding or simultaneous event. The effective request was known at the start of 4,638,434 (97.33%). Across the whole interval, 128,762 (2.70%) had some unknown request duration. |
| Zero requests | 33,256 distinct windows from 40 tasks included a known zero request. These account for 352,769,000,000 µs in the distinct input windows. |
| Coverage | The snapshot supplied 1,100,511,300,000,000 accepted µs within days 0–27, or 0.3501% of 314,380,010,541,034,497 proxy running µs. No instance-day exceeded its denominator. The reconstructed denominator matched the saved candidate funnel exposure in all four weeks. |

Coverage clips the five-minute final validation guard at day 28. The request and exclusion counts include the guard. CPU-hours in the integral check cover whole accepted windows. [Window dispositions](counts.csv) · [Duration and CPU conservation](integrals.csv) · [Daily coverage](days.csv) · [Independent weekly denominator check](proxy-check.csv)

**Reschedule spot check.** Collection 104019651467, instance 0, had conflicting request values at time zero. Its window at 118,800,000,000 µs on machine 20732904 had unknown request and failed placement validation. After eviction at 146,677,938,301 µs, a new submit supplied 0.015838623046875 CPU and a schedule placed the task on machine 2059698355 at 146,678,109,169 µs. Its window at 176,100,000,000 µs joined that machine and request. After another eviction and reschedule, the window at 608,400,000,000 µs joined machine 50809672067 with the same request.

The replay smoke test read all three record kinds for this collection through SQLite and reconstructed four weeks. Of its 25 windows, 24 contributed 7,200,000,000 µs. The smoke path exits before schedule selection and scoring. [Smoke record](input-smoke.json)
