# Publication plan

Paper: "History-Aware CPU and Memory Cost Optimization for Cloud Workloads" — a Google ClusterData2019 replay study, written in ACM sigconf, about 12 pages.

Checked on 2026-11-26. Dates marked **verified** come from the official call. Dates marked **estimate** come from the previous year or an aggregator, so check the call before planning around them.

## What limits the choice

- **No results yet.** BigQuery access is pending. The eligibility funnel, pilot, confirmation run and matched replay all still have to run. Assume the first real numbers arrive in late December 2026 at the earliest.
- **Travel.** Every conference below requires an author to present in person, with no hybrid option. Self-funded registration and a Schengen, Japanese or US visa from Bangladesh can take 6–10 weeks and cost USD 1,500–3,000 in total. Journals avoid this entirely.
- **Review style.** This is a careful empirical study with a precise question and a pre-registered analysis. It is not a new system, so it fits venues that publish measurement and evaluation work: Middleware's Experimentation and Deployment category, ICPE and journals. SoCC, EuroSys and NSDI expect a systems contribution and are long shots.

## Options

### A. Short paper first (early 2027)

| Venue | Deadline | Format | Fit | Notes |
|---|---|---|---|---|
| HotCloudPerf 2027 (workshop at ICPE) | abstract Jan 25, paper **Feb 1, 2027** (verified) | 5 pages + 1, single-anonymous, ACM | Good: cloud performance and resource management | In-person in Gothenburg, May 24–25, 2027. Workshops have the highest acceptance rates here. |
| ICPE 2027 Emerging Research | **Feb 1, 2027** (verified) | ≤6 pages, "(Work In Progress Paper)" in the title, double-anonymous | Good if only the pilot is done | Fully in person in Gothenburg, May 2027 |
| CCGrid 2027 workshops (CCGridW, e.g. CIC²) | ~Feb 15, 2027 (estimate, aggregator) | Workshop length, IEEE format | Fair | Dallas–Fort Worth, May 2027; US visa |

A short paper with pilot results stakes the idea early. It does not stop a later full version, provided the full paper adds the confirmation run and the matched replay and cites the workshop paper.

### B. Main conference (mid-2027)

| Venue | Deadline | Format | Fit | Notes |
|---|---|---|---|---|
| **Middleware 2027, summer cycle** | abstract May 28, paper **Jun 4, 2027** (verified) | 12 pages + refs, ACM, double-anonymous; Experimentation and Deployment category | **Best fit.** The format matches the manuscript as it is. | Kyoto, Dec 13–17, 2027, in person. Rebuttal Aug 18–22, notification Sep 13. A preprint on arXiv is allowed during review. |
| IEEE IC2E 2027 | ~Apr 16, 2027 (estimate, aggregator) | IEEE format | Good, more applied | Hannover, Sep 2027 |
| ACM SoCC 2027 | ~mid-July 2027 (estimate) | ACM | Moderate: needs a stronger systems angle | Call not yet posted |
| USENIX ATC 2027 | ~Jun 10, 2027 (estimate, aggregator) | USENIX | Moderate | Check that ATC still runs in 2027 |
| EuroSys 2028 | ~May 14 or ~Sep 24, 2027 (estimate) | ACM | Long shot | Tier-1 bar |

Out of reach: Middleware 2027 winter (paper Dec 4, 2026), CCGrid 2027 (Dec 8, 2026) and ICPE 2027 research (closed Nov 23, 2026). None leaves time to get results.

### C. Journal (no travel, slower)

| Journal | Speed and bar | Cost |
|---|---|---|
| Software: Practice and Experience (Wiley) | Medium bar; empirical work is welcome | Free on the subscription route; Wiley waives open-access fees for Bangladesh-based authors (check when submitting) |
| Concurrency and Computation: Practice and Experience (Wiley) | Lower bar, faster | Same Wiley waiver |
| Journal of Cloud Computing (Springer, open access) | Medium bar | Fee up to USD 1,890; waiver policy exists, but check whether Bangladesh qualifies |
| Future Generation Computer Systems (Elsevier) | Higher bar, several months of review | Free on the subscription route (unverified) |
| IEEE Transactions on Cloud Computing | High bar, slow | Free on the subscription route (unverified) |
| Journal of Systems and Software (Elsevier) | Medium; an empirical-methods focus helps | Free on the subscription route (unverified) |

A journal fits best if travel is not fundable. Expect 4–9 months from submission to decision. Journals accept a longer version, so the sensitivity analyses can go back into the main text.

### D. Preprint (any time, alongside the above)

- arXiv cs.DC. A first-time submitter may need an endorsement from someone with cs.DC submissions, so line one up early.
- Put the replay code and derived tables on Zenodo with a DOI. Artifact badges help at ACM venues.
- Middleware allows a preprint during review if the arXiv title differs and the preprint is not widely advertised. Check each target venue's policy before posting.

## Recommended path

1. **Dec 2026 – Jan 2027:** run the funnel, extraction audit and pilot once BigQuery access arrives. Freeze the confirmation protocol with a date stamp.
2. **Feb 1, 2027, optional:** submit a 5-page HotCloudPerf paper from the pilot results, but only if the trip to Gothenburg in May can be funded. Otherwise skip it.
3. **Feb – Apr 2027:** run the confirmation, the matched replay and the lab validation. Fill every `\pending{}` cell. Get one outside reader for a pre-submission review.
4. **~May 2027:** post arXiv v1 with a different title, and publish the Zenodo artifact.
5. **Jun 4, 2027:** submit the full paper to **Middleware 2027 (Experimentation and Deployment)** if Kyoto in December is fundable. Otherwise submit to **Software: Practice and Experience**.
6. **If rejected (Sep 2027):** revise from the reviews, then submit to a journal (SPE, then JoCC or FGCS), or to CCGrid 2028 (~Dec 2027, estimate).

Why this is the easiest route: Middleware's category and its 12-page ACM format match the manuscript, so it needs no reformatting. The journal fallback removes the travel risk, and the arXiv preprint and artifact give a public, citable record whatever happens.

## Before any submission

- Run Google Scholar and Semantic Scholar "cited by" checks for 2023–2027 on Autopilot, VPA history and empirical-Bayes shrinkage, so that no newer competitor surprises reviewers.
- Do the anonymity pass: no repository URLs, names or company details, and an anonymized artifact link.
- Check the page count against the venue template, including any required AI-use and ethics sections. Middleware requires both.
- Reproduce every figure and table from the scripts in a clean checkout.

## Sources

- [Middleware 2027 call for papers](https://middleware-conf.github.io/2027/call-for-papers/)
- [HotCloudPerf 2027](https://hotcloudperf.spec.org/)
- [ICPE 2027 important dates](https://icpe2027.spec.org/important-dates/) and [call for contributions](https://icpe2027.spec.org/call-for-contributions/)
- [CCGrid 2027 call for papers](https://hpcclab.org/ccgrid27-call-for-papers/), [CCGridW 2027 (aggregator)](https://allconferencecfpalerts.com/cfp/view.php?eno=68951)
- [IC2E 2027 (aggregator)](https://www.myhuiban.com/conference/1355)
- [Systems deadline aggregator (EuroSys, ATC estimates)](https://sslab.skku.edu/deadlines.html)
- [Journal of Cloud Computing on DOAJ](https://www.doaj.org/toc/2192-113X), [Springer Nature APC waivers](https://www.springernature.com/gp/open-science/policies/journal-policies/apc-waiver-countries)
- Earlier venue analysis: [Kubernetes rightsizing paper novelty](reports/Kubernetes%20rightsizing%20paper%20novelty.md)
