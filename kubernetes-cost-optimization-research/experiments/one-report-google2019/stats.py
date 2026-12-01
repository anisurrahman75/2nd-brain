"""Paired inference. The estimand gives a small cell the same vote as a large one."""
from collections import Counter, defaultdict
from dataclasses import asdict
from statistics import mean
from fractions import Fraction
from trace import HOUR
import hashlib
import json
import math
from pathlib import Path
import platform
import random

from policies import GRID
from resources import PROFILE
from trace import quantile

SEED = 20261124


def reservation(s):
    exact = getattr(s, "reservation_us", None)
    return Fraction(exact)/HOUR if exact is not None else Fraction(str(s.r))


def paired_vector(a,b):
    def volume(s):
        raw = getattr(s,"volume_cpu_us",None)
        return Fraction(raw)/HOUR if raw is not None else Fraction(str(s.v))
    observed = Fraction(a.observed_us,HOUR) if getattr(a,"observed_us",None) is not None else Fraction(str(a.time))
    return (reservation(a),reservation(b),a.hits-b.hits,a.count,volume(a),volume(b),observed,a.changes-b.changes,1)


def cell_stats(rows):
    if not rows:
        return (None,)*4
    columns = list(zip(*rows))
    for index in (0,1,4,5):
        columns[index] = [v if isinstance(v,Fraction) else Fraction(str(v)) for v in columns[index]]
    ra,rb,d,n,va,vb,h,changes,count,*denom = map(sum,columns)
    base = denom[0] if denom else rb
    return ((rb-ra)/base if base>0 else None,Fraction(d,n),(10*va-11*vb)/(10*Fraction(str(h))),changes/count)


def combine(cells):
    return tuple(mean(axis) if None not in axis else None for axis in zip(*cells))


def estimate(groups):
    return combine(cell_stats(v) for v in groups.values())


def interval(values):
    return [quantile(values,.025),quantile(values,.975)]


def gate_decision(point, interval, lower, upper, primary, profile=PROFILE):
    if interval is None:
        return "inconclusive"
    limits = tuple(Fraction(str(x)) for x in profile.harm_limits)
    if any(x>limit for x,limit in zip(lower,limits)):
        return "excess_harm"
    if point<=0 or primary and point<Fraction(str(profile.min_reduction)):
        return "point_criterion_unmet"
    if interval[0]<=0 or any(x>limit for x,limit in zip(upper,limits)):
        return "inconclusive"
    return "passed"


def compare(data, baseline, draws, method="E", denominator=None, family=False, fixed_cells=(), close_time=False, profile=PROFILE):
    groups = defaultdict(list)
    clusters = defaultdict(lambda:defaultdict(list))
    for c,i,r in data:
        scores = r.close_scores if close_time else r.result
        row=paired_vector(scores[method],scores[baseline])
        if denominator:
            row += (reservation(scores[denominator]),)
        groups[c].append(row)
        clusters[c][r.metrics["family"] if family else i].append(row)
    for cell in sorted(fixed_cells):
        groups.setdefault(cell,[])
        clusters.setdefault(cell,{})
    totals={c:dict(zip(("method_R","baseline_R","delta_hits","instance_hours","method_V",
                        "baseline_V","instance_time","delta_changes","jobs","denominator_R"),
                       map(sum,zip(*v)) if v else [0]*(9+bool(denominator)))) for c,v in groups.items()}
    per_cell={c:cell_stats(v) for c,v in groups.items()}
    point=combine(per_cell.values())
    rng = random.Random(SEED)
    units={c:list(by_id.values()) for c,by_id in clusters.items()}
    small_cells = {c:{} for c,v in units.items() if len(v)<=4}
    undefined=dict.fromkeys(groups,0)
    samples=[]
    for _ in range(draws):
        cells=[]
        for c,v in units.items():
            if c in small_cells:
                indices = tuple(rng.choices(range(len(v)),k=len(v)))
                cache = small_cells[c]
                if indices not in cache:
                    cache[indices] = cell_stats([row for i in indices for row in v[i]])
                draw = cache[indices]
            else:
                draw = cell_stats([row for cluster in rng.choices(v,k=len(v)) for row in cluster])
            undefined[c] += draw[0] is None
            cells.append(draw)
        samples.append(combine(cells))
    axes=list(zip(*samples))
    ci=interval(axes[0]) if None not in axes[0] and point[0] is not None else None
    upper=[quantile(x,.95) if None not in x else None for x in axes[1:]]
    lower=[quantile(x,.05) if None not in x else None for x in axes[1:]]
    decision=gate_decision(point[0],ci,lower,upper,baseline=="P",profile)
    individual=[(r[1]-r[0])/r[-1 if denominator else 1] for v in groups.values()
                for r in v if r[-1 if denominator else 1]>0]
    return dict(reduction_interval=ci,point=point, upper=upper,
        undefined_draws=undefined,undefined_pooled_draws=axes[0].count(None),totals=totals,
        gate_status=decision,lower_harm=lower,
        pass_gates=decision=="passed",
        per_cell=per_cell,
        leave_out={c:estimate({k:v for k,v in groups.items() if k!=c}) for c in groups if len(groups)>1},
        equal_collection_n=len(individual),equal_collection=mean(individual) if individual else None)


def writejson(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,default=float)+"\n")


def report(out,p,records,cover,draws,synth,fingerprint,phase,archived=False, development=None, variants=None, input_audit=None, journals=None):
    data=[(c,i,r) for t,c,i,r in records if t==3]
    cells = {c for c,i,r in data}
    if not data or (phase=="confirm" and cells!=set("defgh")):
        raise ValueError("No matching cohort for required fixed cells")
    out.mkdir(parents=True,exist_ok=True)
    title="SYNTHETIC — not evidence" if synth else f"Observed {phase} cohort"
    common = dict(label=title,resource=PROFILE.name,seed=SEED,input_sha256=fingerprint,bootstrap_draws=draws,phase=phase)
    results={m:compare(data,m,draws) for m in ("P","refresh","matched")}
    close_data = [(c,i,r) for c,i,r in data if r.close_scores]
    excluded = sum(r.excluded_us for c,i,r in data)
    common["primary_accounting"] = "matured"
    common["close_time_only"] = dict(excluded_us=excluded, jobs=len(close_data),
        comparisons={m:compare(close_data,m,draws,fixed_cells=cells,close_time=True) for m in results})
    secondary={}
    for a,b in [("E","last-winner"),("Q-grid","E-fixedK"),("E-fixedK","E"),
                ("Q-cont","Q-grid"),("E","related"),("E","peer3"),("E","matched-next")]:
        secondary[a+"/"+b]=compare(data,b,draws,a)
    forward=compare(data,"E",draws,"Q-grid",denominator="P")
    reverse=compare(data,"Q-grid",draws,"E",denominator="P")
    band=forward["reduction_interval"]
    equivalent=bool(band and band[0]>=Fraction(-1,50) and band[1]<=Fraction(1,50) and all(
        u<=Fraction(str(limit)) for contrast in (forward,reverse) for u,limit in zip(contrast["upper"],PROFILE.harm_limits)))
    supported={}
    for m in ("matched","related","peer3","matched-next"):
        subset=[entry for entry in data if entry[2].metrics.get(m)]
        supported[m]=dict(n=len(subset),per_cell=dict(Counter(c for c,i,r in subset)),
                          contrast=compare(subset,m,draws,fixed_cells=cells))
    family={m:compare(data,m,draws,family=True) for m in results}
    formal = True
    for m,values in results.items():
        if phase=="confirm":
            values["descriptive_status"] = values["gate_status"]
            values.update(gate_reached=False,gate_status="awaiting_joint_sequence",pass_gates=False)
            continue
        values["gate_reached"]=formal
        if not formal:
            values.update(gate_status="not_reached",pass_gates=False)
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
    subset=compare(pool_without,"P",draws,fixed_cells=cells)
    common["largest_decile_excluded"]=subset
    effects=results["P"]
    ci=effects["reduction_interval"]
    losses = [r for c,i,r in data]
    observed=sum(r.actual.exposure for r in losses)
    used=sum(r.used for r in losses)
    # Conditional normal approximation using 95% width and 80% power for detectability.
    mde=(1.96+.84)*(ci[1]-ci[0])/(2*1.96) if ci else None
    percent=lambda x: "undefined" if x is None else format(float(x),".3%")
    section_methods = sorted(set.intersection(*(set(r.result) for r in losses)))
    sections=[
      ("Methods scored (k=1)", ", ".join(section_methods)),
      ("Eligibility",f"week-2/3 dispositions {dict(Counter((t,status) for c,i,t,status,_,_ in cover))}; {len(data)} paired at day 28"),
      ("Matured exposure",f"{observed:.3f} instance-hours, {used:.5f} {PROFILE.unit}-hours; {sum(r.actual.running for r in losses)-observed:.3f} h running without accepted samples"),
      ("Close-time sensitivity (k=1)",f"{len(close_data)} jobs; {excluded} µs excluded; E/P reduction {percent(common['close_time_only']['comparisons']['P']['point'][0])}"),
      ("Input audit", "Counts and microseconds by cell, week and collection in diagnostics.json"
       if input_audit is not None else "Input population audit unavailable for this in-memory report"),
      ("Selection",f"distinct schedules per job {[(i,r.metrics['distinct']) for c,i,r in data]}; crossings {key('crossings')}; cost rank reversals {key('rank_reversals')}; E fallback {key('E_fallback')}/{len(data)}"),
      ("E differs (fraction)",str(ratios)),
      ("Reservation",f"E/P reduction {percent(effects['point'][0])}; 95% bounds {ci}; approximate MDE {percent(mde)}; target {percent(PROFILE.min_reduction)}"),
      ("Fixed-sequence decisions",", ".join(f"{m}: {v['gate_status']}" for m,v in results.items())),
      ("Harms",f"frequency excess, V_E−1.10 V_P per h, changes: {effects['point'][1:]}; one-sided bounds {effects['upper']}; limits {', '.join(map(str, PROFILE.harm_limits))}"),
      ("Concentration",f"largest decile contributed {top:.7f} of {tot:.7f} units change; reductions and harms after exclusion {subset and subset['point']}"),
      ("Matching",f"unrelated support {len(dists)}/{len(data)}; counts by (cell, donor) {dict(donors)}; squared distances {[round(d,4) for c,j,d in dists]}")]
    rows=[]
    for c,i,r in data:
        for m,s in r.result.items():
            rows.append(dict(cell=c,id=i,model=m,score=asdict(s),
                             close_time_score=asdict(r.close_scores[m]) if m in r.close_scores else None))
    (out/"report.md").write_text("# "+title+"\n\nIntervals condition on the realized fits, controls, cells (five in confirmation), and week.\n\n| Pilot output | Value |\n|---|---|\n"+
        "".join(f"| {a} | {b} |\n" for a,b in sections))
    writejson(out/"summary.json",dict(**common,pooled=p,comparisons=results,metrics=rows,
        development=development,variants=variants,secondary=secondary,supported=supported,
        family_bootstrap=family,input_audit=input_audit,journals=journals,equivalence=dict(forward=forward,reverse=reverse,passes=equivalent),
        cell_exposure_share={c:sum(r.actual.exposure for cell,i,r in data if cell==c)/observed for c in cells},
        environment=platform.python_version(),dose=f"7d lookback; eps {float(PROFILE.eps):g}; n0=2; gamma={PROFILE.gamma:g}"))
    if not archived:
        with (out/"ledger.ndjson").open("w") as ledger:
            for t,c,i,r in records:
                print(json.dumps(ledger_entry(c,i,r,synth,phase)),file=ledger)


def transitions(values):
    return [[i,x] for i,x in enumerate(values) if not i or values[i-1]!=x]


def ledger_entry(cell, ident, rec, synth, phase):
    return dict(resource=PROFILE.name, unit=PROFILE.unit, issue=rec.metrics["issue"], label="SYNTHETIC — not evidence" if synth else f"Observed {phase} cohort",
                cell=cell, id=ident, disposition="closed" if rec.result else "attrition",
                oracle=asdict(rec.result["O"]) if "O" in rec.result else None, policy=rec.policy, issued_scores={m:asdict(rec.result[m]) for m in rec.sched if m in rec.result},
                close_time_scores={m:asdict(s) for m,s in rec.close_scores.items() if m!="O"},
                excluded_at_close_us=rec.excluded_us,
                scores={str(k):[float(v[0]),v[1]] for k,v in rec.vector.items()},
                audit=rec.metrics, grid={str(p):transitions(rec.forecast.schedule(p)) for p in GRID},
                issued={m:transitions(v) for m,v in rec.sched.items()})
