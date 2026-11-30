"""Input-only eligibility and measurement accounting for every exported job."""
from collections import Counter

from resources import PROFILE
from policies import Forecast, GRID, ZONES
from trace import ORIGIN, frequency_hours, identities, initial, matured_outcome, time_at, week


def scaling(job, cutoff):
    values = [(r[0], r[4]) for r in job.meta if r[0] <= cutoff and r[4] is not None]
    if values:
        latest = max(t for t, _ in values)
        modes = {v for t, v in values if t == latest}
        if len(modes) == 1:
            return modes.pop()
    return None


def outside_closes(job):
    counts = Counter()
    for instance in job.instances():
        for after, through in ((-2**63, ORIGIN-1), (time_at(4), 2**63-1)):
            for window in job.readings(instance, after, through):
                start, end = window[:2]
                copies = job.multiplicities.get((instance, window), 1)
                counts["input_rows"] += copies
                counts["input_us"] += copies * max(0, end-start)
                if start < time_at(4) < end:
                    counts["before_final_close_us"] += time_at(4)-start
    return dict(counts)


def inspect_job(job, development, zone, shorter, full_hours):
    issues = {}
    weeks = []
    closed = paired = dev_closed = False
    for t in range(4):
        w = week(job, t, shorter=shorter)
        hours = len(frequency_hours(w)) if full_hours else len(w.peaks)
        feedback_eligible = w.covered and hours > 0
        primary = matured_outcome(job,w,shorter) if t >= 2 and not development else w
        primary_hours = len(frequency_hours(primary)) if full_hours else len(primary.peaks)
        evaluable = primary.covered and primary_hours > 0
        disposition = "lookback"
        if t in issues:
            eligible = issues[t]["eligible"]
            disposition = "closed" if eligible and evaluable else "lost" if eligible else "abstained"
            if t == 1:
                dev_closed = eligible and evaluable
            elif t == 2:
                closed = eligible and feedback_eligible
            else:
                paired = eligible and evaluable
        weeks.append(dict(running_us=w.running_us, observed_us=w.observed_us,
                          instance_hours=len(w.peaks), frequency_hours=hours,
                          outcome_observed_us=primary.observed_us,
                          excluded_at_close_us=primary.observed_us-w.observed_us,
                          **{f'{PROFILE.exposure_metric}_hours':sum(float(x)*d for _,_,x,d in primary.pieces)},
                          disposition=disposition, audit=dict(w.audit)))
        issue = t+1
        if issue not in ((1,) if development else (2, 3)):
            continue
        cutoff = time_at(issue)
        eligible = w.usable and (closed if issue == 3 else initial(job, cutoff) is not None)
        distinct = 0
        if eligible:
            forecast = Forecast(w, cutoff, zone)
            distinct = len({forecast.schedule(p) for p in GRID})
        issues[issue] = dict(eligible=eligible, distinct=distinct, vertical_scaling=scaling(job, cutoff))
    return dict(development=development, development_closed=dev_closed, closed=closed,
                update=issues.get(3, {}).get("eligible", False), paired=paired,
                outside_closes=outside_closes(job), weeks=weeks, issues=issues)


def diagnostics(items, cells, pilot=False, shorter=False, full_hours=False, pdt=False):
    output = {}
    for cell in cells:
        ids = identities(items(cell, metadata=True), cell, time_at(3))
        zone = "America/Los_Angeles" if pdt else ZONES[cell]
        jobs = {i:inspect_job(job, cell in "bc" or (pilot and i%2 == 0), zone, shorter, full_hours)
                for (_, i), job in items(cell)}
        known = [i for i, r in jobs.items() if r["closed"] and ids[i][0]]
        families = Counter(ids[i][1] for i in known)
        logical = Counter(ids[i][0] for i in known)
        for i, r in jobs.items():
            key, family = ids[i]
            r.update(related=logical[key]-int(r["closed"]) if key else 0,
                     unrelated=len(known)-families[family] if key else 0)
        population = [r for r in jobs.values() if not r["development"]]
        metric = PROFILE.exposure_metric
        exposure = sum(r["weeks"][3][f"{metric}_hours"] for r in population)
        used = sum(r["weeks"][3][f"{metric}_hours"] for r in population if r["paired"])
        paired = sum(r["paired"] for r in population)
        totals = []
        for t in range(4):
            counts = Counter()
            for r in jobs.values():
                counts.update(r["weeks"][t]["audit"])
            totals.append(dict(counts))
        output[cell] = dict(resource=PROFILE.name, unit=PROFILE.unit, jobs=jobs, audit_by_week=totals,
                            development_eligible=sum(r["development_closed"] for r in jobs.values()),
                            paired_jobs=paired, total_jobs=len(population), eligible_jobs=sum(r['issues'].get(2,{}).get('eligible',False) for r in population),
                             paired_job_share=paired/len(population) if population else None,
                            **{f"paired_{metric}_hours":used, f"total_{metric}_hours":exposure,
                               f"candidate_paired_{metric}_share":used/exposure if exposure else None,
                               f"paired_{metric}_share":None})
    return output
