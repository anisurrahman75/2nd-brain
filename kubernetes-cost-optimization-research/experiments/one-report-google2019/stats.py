"""Paired inference. The estimand gives a small cell the same vote as a large one."""
from collections import Counter, defaultdict
from dataclasses import asdict
from statistics import mean
import hashlib
import json
import math
from pathlib import Path
import platform
import random

from policies import GRID
from trace import quantile

SEED = 20261124


def paired_vector(a,b):
    return (a.r,b.r,a.hits-b.hits,a.count,a.v,b.v,a.time,a.changes-b.changes,1)


def cell_stats(rows):
    ra,rb,d,n,va,vb,h,changes,count = map(sum,zip(*rows))
    if rb<=0:
        raise ValueError("Zero comparator reservation")
    return (1-ra/rb,d/n,(va-1.1*vb)/h,changes/count)


def estimate(groups):
    return tuple(map(mean,zip(*(cell_stats(v) for v in groups.values()))))


def interval(values):
    return [quantile(values,.025),quantile(values,.975)]


def compare(data, baseline, draws):
    groups = defaultdict(list)
    for c,i,r in data:
        groups[c].append(paired_vector(r.result["E"],r.result[baseline]))
    rng = random.Random(SEED)
    samples = [estimate({c:rng.choices(v,k=len(v)) for c,v in groups.items()}) for n in range(draws)]
    axes=list(zip(*samples))
    point=estimate(groups)
    ci=interval(axes[0])
    upper=[quantile(x,.95) for x in axes[1:]]
    enough=point[0]>=.05 if baseline=="P" else True
    return dict(reduction_interval=ci,point=point, upper=upper,
        pass_gates=enough and ci[0]>0 and all(a<=b for a,b in zip(upper,(.01,0,1))),
        per_cell={c:cell_stats(v) for c,v in groups.items()},
        leave_out={c:estimate({k:v for k,v in groups.items() if k!=c}) for c in groups if len(groups)>1},
        equal_collection=mean(1-row[0]/row[1] for rows in groups.values() for row in rows if row[1]>0))


def writejson(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")


def report(out,p,records,cover,draws,synth,fingerprint,phase,archived=False):
    data=[(c,i,r) for t,c,i,r in records if t==3]
    cells = {c for c,i,r in data}
    if not data or (phase=="confirm" and cells!=set("defgh")):
        raise ValueError("No matching cohort for required fixed cells")
    out.mkdir(parents=True,exist_ok=True)
    title="SYNTHETIC — not evidence" if synth else f"Observed {phase} cohort"
    common = dict(label=title,seed=SEED,input_sha256=fingerprint,bootstrap_draws=draws,phase=phase)
    results={m:compare(data,m,draws) for m in ("P","refresh","matched")}
    formal = True
    for m,values in results.items():
        values["gate_reached"]=formal
        formal &= values["pass_gates"]
    common["code_sha256"] = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")}
    key = lambda k: sum(r.metrics.get(k,0) for c,i,r in data)
    ratios={}
    for m in ("P","refresh","matched"):
        ratios[m]=dict(policy=mean(r.policy["E"]!=r.policy[m] for c,i,r in data),
            schedule=mean(r.differs[m] for c,i,r in data))
    dists = [(c,j,d) for c,i,r in data for j,d in r.metrics["matched"]]
    donors=Counter((c,j) for c,j,d in dists)
    selected=defaultdict(list)
    for c,i,r in data:
        selected[c].append((r.metrics["prior_exposure"],i,r))
    pool_without=[]
    top=tot=0
    for c,group in selected.items():
        ordered=sorted(group,key=lambda t:(-t[0],t[1]))
        total_remove=math.ceil(.1*len(group))
        for rank,(_,i,r) in enumerate(ordered):
            d=r.result["P"].r-r.result["E"].r
            tot+=d
            if rank<total_remove:
                top+=d
            else:
                pool_without.append((c,i,r))
    subset=compare(pool_without,"P",draws)["point"] if len({c for c,i,r in pool_without})==len(cells) else None
    effects=results["P"]
    ci=effects["reduction_interval"]
    losses = [r for c,i,r in data]
    observed=sum(r.actual.exposure for r in losses)
    used=sum(r.used for r in losses)
    # Conditional normal approximation using 95% width and 80% power for detectability.
    mde=(1.96+.84)*(ci[1]-ci[0])/(2*1.96)
    section_methods = sorted(set.intersection(*(set(r.result) for r in losses)))
    sections=[
      ("Methods scored (k=1)", ", ".join(section_methods)),
      ("Eligibility",f"week-2/3 dispositions {dict(Counter((t,status) for c,i,t,status,_,_ in cover))}; {len(data)} paired at day 28"),
      ("Exposure",f"{observed:.3f} instance-hours, {used:.5f} normalized CPU-hours; {sum(r.actual.running for r in losses)-observed:.3f} h running without accepted samples"),
      ("Trace exceptions",str(dict(sum((r.actual.audit for t,c,i,r in records),Counter())))),
      ("Selection",f"distinct schedules per job {[(i,r.metrics['distinct']) for c,i,r in data]}; crossings {key('crossings')}; cost rank reversals {key('rank_reversals')}; E fallback {key('E_fallback')}/{len(data)}"),
      ("E differs (fraction)",str(ratios)),
      ("Reservation",f"E/P reduction {effects['point'][0]:.4%}; 95% bounds [{ci[0]:.4%}, {ci[1]:.4%}]; approximate MDE {mde:.2%}; target 5%"),
      ("Harms",f"frequency excess, V_E−1.10 V_P per h, changes: {effects['point'][1:]}; one-sided bounds {effects['upper']}; limits .01, 0, 1"),
      ("Concentration",f"largest decile contributed {top:.7f} of {tot:.7f} units change; reductions and harms after exclusion {subset}"),
      ("Matching",f"unrelated support {len(dists)}/{len(data)}; counts by (cell, donor) {dict(donors)}; squared distances {[round(d,4) for c,j,d in dists]}")]
    rows=[]
    for c,i,r in data:
        for m,s in r.result.items():
            rows.append(dict(cell=c,id=i,model=m,score=asdict(s)))
    (out/"report.md").write_text("# "+title+"\n\n| Pilot output | Value |\n|---|---|\n"+
        "".join(f"| {a} | {b} |\n" for a,b in sections))
    writejson(out/"summary.json",dict(**common,pooled=p,comparisons=results,metrics=rows,
        environment=platform.python_version(),dose="7d lookback; eps .05; n0=2; gamma=.005"))
    if not archived:
        with (out/"ledger.ndjson").open("w") as ledger:
            for t,c,i,r in records:
                print(json.dumps(ledger_entry(c,i,r,synth,phase)),file=ledger)


def ledger_entry(cell, ident, rec, synth, phase):
    def transitions(values):
        return [[i,x] for i,x in enumerate(values) if not i or values[i-1]!=x]
    return dict(issue=rec.metrics["issue"], label="SYNTHETIC — not evidence" if synth else f"Observed {phase} cohort",
                cell=cell, id=ident, disposition="closed" if rec.actual.covered else "attrition",
                policy=rec.policy, issued_scores={m:asdict(rec.result[m]) for m in rec.sched if m in rec.result},
                scores={str(k):list(v) for k,v in rec.vector.items()},
                audit=rec.metrics, grid={str(p):transitions(rec.forecast.schedule(p)) for p in GRID},
                issued={m:transitions(v) for m,v in rec.sched.items()})
