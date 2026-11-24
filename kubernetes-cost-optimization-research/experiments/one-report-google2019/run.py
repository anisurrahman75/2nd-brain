#!/usr/bin/env python3
"""Replay P and all selectable baselines. JSON schedules remain untouched after issue."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
from math import log
from hashlib import sha256
import json
from statistics import pstdev
from pathlib import Path
from types import MappingProxyType

from policies import (GRID, EPS, ZONES, Forecast, average, choose, external, score, shrink,
                      snap, track)
from trace import identities, initial, load_rows, time_at, week

METHODS = ("P","E","E-fixedK","last-winner","refresh","matched","related","peer3",
           "Q-grid","Q-cont","p95","p99","last-hour","Autopilot-style","VPA-style")


@dataclass
class Closed:
    start: float
    feature: tuple
    policy: dict
    sched: dict
    result: dict
    vector: dict
    forecast: Forecast
    actual: object
    metrics: dict


def audit_grid(fc, initial_request, truth):
    return {p:score(fc.schedule(p),initial_request,truth,fc.scale)
            for p in GRID}


def three_peers(candidates, families):
    seen = set()
    chosen = []
    for dist,j in candidates:
        fam = families[j][1]
        if fam not in seen:
            chosen.append((dist,j))
            seen.add(fam)
        if len(chosen)==3:
            break
    return chosen


def decide(i, prev, prior, p, pool, ids, spread, priors):
    policy = dict.fromkeys(METHODS, p)
    info = {}
    rec = prev[i]
    xy = rec.feature
    source = {m:rec.vector for m in ("E","E-fixedK","last-winner")}
    source["refresh"] = pool
    matches = []
    if ids[i][0]:
        for j in prev:
            if i==j or not ids[j][0]:
                continue
            d = sum(((a-b)/s)**2 for a,b,s in zip(xy,prev[j].feature,spread) if s)
            matches.append((d,j))
    matches.sort()
    unrelated = [v for v in matches if ids[i][1]!=ids[v[1]][1]]
    peers = three_peers(unrelated,ids)
    relatives = [v for v in matches if ids[i][0]==ids[v[1]][0]]
    for m, chosen in (("matched",unrelated[:1]),("peer3",peers),("related",relatives[:1])):
        info[m] = [(j,d) for d,j in chosen]
        if chosen:
            source[m] = average([prev[j].vector for _,j in chosen])
        else:
            info[m+"_fallback"] = True
    for m,v in source.items():
        scorevec = shrink(prior,v,0 if m=="last-winner" else 2)
        grid = tuple(a for a in GRID if m!="E-fixedK" or a[1]==p[1])
        policy[m],info[m+"_fallback"] = choose(scorevec,p,grid)
        if m=="E":
            info["crossings"] = sum((scorevec[a][0]<=EPS)!=(prior[a][0]<=EPS) for a in GRID)
            info["rank_reversals"] = sum((prior[a][1]-prior[b][1])*(scorevec[a][1]-scorevec[b][1])<0
                                          for idx,a in enumerate(GRID) for b in GRID[:idx])
    for m in ("Q-grid","Q-cont"):
        q = track(priors[m],rec.result[m].pair[0])
        priors[m] = q
        policy[m] = (snap(q) if m=="Q-grid" else q,p[1])
    return policy,info


def score_hindsight(rec, prevrec):
    """The readout has access to outcomes. It owns no request history."""
    fc, f = rec.forecast, rec.actual
    # Each fixed candidate reaches t=3 on its own previous value.
    costs = {}
    candidate = {}
    for a in GRID:
        old = prevrec.vector[a]
        start = prevrec.forecast.schedule(a)[-1]
        new = score(fc.schedule(a),start,f,fc.scale)
        candidate[a] = new
        costs[a] = tuple((v+w)/2 for v,w in zip(old,new.pair))
    best,_ = choose(costs)
    rec.result["O"] = candidate[best]
    rec.policy["O"] = best
    rec.metrics["O_start"] = prevrec.forecast.schedule(best)[-1]


def replay(jobs, pilot=True):
    def collect(key, t):
        return week(jobs[key],t)

    # Each entry is closed before it can count toward a policy decision.
    dev, xs = [], []
    for (cell,i),job in jobs.items():
        if (cell=="a" and i%2==0) if pilot else (cell in "bc"):
            h = collect((cell,i),0)
            start = initial(job,time_at(1))
            if not h.usable or start is None:
                continue
            f = Forecast(h,time_at(1),ZONES[cell])
            t = collect((cell,i),1)
            if t.covered:
                dev.append({p:s.pair for p,s in audit_grid(f,start,t).items()})
                xs.append((log(h.scale),log(h.exposure)))
    if not dev:
        raise ValueError("No evaluable monolithic development week")
    prior = average(dev)
    pooled,_ = choose(prior)
    spread = [pstdev(a) for a in zip(*xs)]
    records = []
    coverage = []
    for cell in ("a" if pilot else "defgh"):
        prev = {}
        qs = defaultdict(lambda:dict.fromkeys(("Q-grid","Q-cont"),pooled[0]))
        rr = []
        for t in (2,3):
            ids = identities(jobs,cell,time_at(t))
            pool = average([r.vector for r in prev.values()]) if prev else None
            today = {}
            for (c,i),job in sorted(jobs.items()):
                if c != cell or (pilot and i%2==0) or not job.events:
                    continue
                if t==3 and i not in prev:
                    continue
                h = collect((cell,i),t-1)
                s = initial(job,time_at(t)) if t==2 else prev[i].sched["E"][-1]
                if s is None or not h.usable:
                    coverage.append((cell,i,t,"abstain",h.running,h.exposure))
                    continue
                fc = Forecast(h,time_at(t),ZONES[cell])
                selected,meta = decide(i,prev,prior,pooled,pool,ids,spread,qs[i]) if t==3 else (
                    dict.fromkeys(METHODS,pooled),{})
                starts = {m:(s if t==2 else prev[i].sched[m][-1]) for m in METHODS}
                schedules = {m:(external(m,fc,starts[m]) if m in fc.external else fc.schedule(selected[m]))
                             for m in METHODS}
                if t==2:
                    assert schedules["E"]==schedules["P"]
                # No method is passed current outcome: only now can the evaluator open its window.
                f = collect((cell,i),t)
                coverage.append((cell,i,t,"closed" if f.covered else "attrition",f.running,f.exposure))
                if not f.covered:
                    continue
                choices = audit_grid(fc,starts["E"],f)
                vector = {p:v.pair for p,v in choices.items()}
                result = {m:score(schedules[m],starts[m],f,fc.scale) for m in METHODS}
                rec = Closed(s,(log(h.scale),log(h.exposure)),selected,
                    MappingProxyType(schedules),result,vector,fc,f,meta)
                rec.metrics.update(starts=starts,issue=time_at(t),
                    distinct=len({fc.schedule(a) for a in GRID}), prior_exposure=h.exposure)
                for name in fc.external:
                    rec.policy.pop(name)  # A flat or historical rule is independent of P.
                today[i] = rec
                if t==3:
                    score_hindsight(rec, prev[i])
                rr.append((t,cell,i,rec))
            prev = today
        records.extend(rr)
    return pooled,records,coverage


def main():
    from stats import report
    from synthetic import rows
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic",action="store_true")
    g.add_argument("--input", nargs="+",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--phase",choices=["pilot","confirm"], default="pilot")
    p.add_argument("--draws",type=int,default=10000)
    a = p.parse_args()
    if a.synthetic and a.phase!="pilot":
        p.error("the fixture is pilot-only")
    def source():
        if a.synthetic:
            yield from rows()
        else:
            for path in a.input:
                with path.open() as f:
                    for line in f:
                        yield json.loads(line)
    digest = sha256()
    def hashing():
        for r in source():
            digest.update(json.dumps(r,sort_keys=True, separators=(",",":")).encode()+b"\n")
            yield r
    jobs = load_rows(hashing())
    p,rec,cover = replay(jobs,a.phase=="pilot")
    report(a.out,p,rec,cover,a.draws,a.synthetic,digest.hexdigest(),a.phase)


if __name__=="__main__":
    main()
