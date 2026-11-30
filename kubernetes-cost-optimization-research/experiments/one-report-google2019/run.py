#!/usr/bin/env python3
"""Replay P and all selectable baselines. JSON schedules remain untouched after issue."""
import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from contextlib import closing, contextmanager
from tempfile import TemporaryDirectory
from spool import Spool
from diagnostics import diagnostics, scaling
from stats import transitions
from math import log
from hashlib import sha256
import json
from statistics import pstdev
from pathlib import Path
from types import MappingProxyType

from policies import (GRID, EPS, ZONES, Forecast, average, choose, external, score, shrink,
                      snap, track)
from resources import PROFILE
from trace import HOUR, frequency_hours, identities, initial, load_rows, time_at, week, matured_outcome

METHODS = ("P","E","E-fixedK","last-winner","refresh","matched","related","peer3",
           "matched-next","Q-grid","Q-cont","p95","p99","last-hour","Autopilot-style","VPA-style")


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
    close_scores: dict = field(default_factory=dict)
    outcome_vector: dict = field(default_factory=dict)
    excluded_us: int = 0
    ends: dict = field(default_factory=dict)
    grid_ends: dict = field(default_factory=dict)
    differs: dict = field(default_factory=dict)
    used: float = 0.


def audit_grid(fc, initial_request, truth):
    return {p:score(fc.schedule(p),initial_request,truth,fc.scale)
            for p in GRID}


def issued_scores(truth, fc, schedules, starts):
    if not truth.covered or not truth.peaks:
        return {}, {}
    cache = {}
    def evaluate(schedule, start):
        key = schedule, start
        if key not in cache:
            cache[key] = score(schedule, start, truth, fc.scale)
        return cache[key]
    return ({p:evaluate(fc.schedule(p), starts["E"]).pair for p in GRID},
            {m:evaluate(schedules[m], starts[m]) for m in METHODS})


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
    info = {"refresh_frequency":{str(a):float(pool[a][0]) for a in GRID},
            "refresh_reports":len(prev)}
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
    for m, chosen in (("matched",unrelated[:1]),("matched-next",unrelated[1:2]),("peer3",peers),("related",relatives[:1])):
        info[m] = [(j,d) for d,j in chosen]
        if chosen:
            source[m] = average([prev[j].vector for _,j in chosen])
        else:
            info[m+"_fallback"] = True
    info.update(family=ids[i][1], unrelated_count=len(unrelated), related_count=len(relatives),
                donor_age_hours={m:0 for m in ("matched","matched-next","related","peer3") if info[m]})
    for m,v in source.items():
        scorevec = shrink(prior,v,0 if m=="last-winner" else 2)
        grid = tuple(a for a in GRID if m!="E-fixedK" or a[1]==p[1])
        policy[m],info[m+"_fallback"] = choose(scorevec,p,grid)
        if m=="E":
            info["crossings"] = sum((scorevec[a][0]<=EPS)!=(prior[a][0]<=EPS) for a in GRID)
            info["rank_reversals"] = sum((prior[a][1]-prior[b][1])*(scorevec[a][1]-scorevec[b][1])<0
                                          for idx,a in enumerate(GRID) for b in GRID[:idx])
    for m in ("Q-grid","Q-cont"):
        q = track(priors[m],rec.close_scores[m].pair[0])
        priors[m] = q
        policy[m] = (snap(q) if m=="Q-grid" else q,p[1])
    return policy,info


def score_hindsight(rec, prevrec, closed):
    """The readout has access to outcomes. It owns no request history."""
    for truth, old_vector, results in (
            (rec.actual, prevrec.outcome_vector, rec.result),
            (closed, prevrec.vector, rec.close_scores)):
        if not results or not old_vector:
            continue
        # Reservation and shortfall do not depend on the start, but changes do.
        candidates = {p:score(rec.forecast.schedule(p),prevrec.grid_ends[p],truth,rec.forecast.scale)
                      for p in GRID}
        costs = {p:tuple((a+b)/2 for a,b in zip(old_vector[p],s.pair))
                 for p,s in candidates.items()}
        best,_ = choose(costs)
        results["O"] = candidates[best]
        if results is rec.result:
            rec.policy["O"] = best
            rec.metrics["O_start"] = prevrec.grid_ends[best]
            rec.metrics["O_path_starts"] = [prevrec.start, prevrec.grid_ends[best]]


def replay(jobs, pilot=True, archive=None, issue_archive=None, manifest=None,
           development=None, pdt=False, shorter=False, full_hours=False):
    if not pilot:
        if not isinstance(jobs, Spool):
            raise ValueError("confirmation requires a verified export manifest")
        jobs.verify(manifest)

    def history(job, t):
        return week(job,t,shorter=shorter)

    def outcome(job,t):
        w = history(job,t)
        if full_hours:
            w.peaks = frequency_hours(w)
        return w
    def items(cell, metadata=False, include=None):
        if isinstance(jobs, Spool):
            return jobs.items_for(cell, metadata, include)
        return ((key, jobs[key]) for key in sorted(jobs) if key[0] == cell and (include is None or include(key[1])))

    dev, xs = [], []
    counts = {}
    for cell in ("a" if pilot else "bc"):
        counts[cell] = 0
        for (_, i), job in items(cell, include=(lambda i: i%2 == 0) if pilot else None):
            h = history(job, 0)
            start = initial(job,time_at(1))
            if not h.usable or start is None:
                continue
            f = Forecast(h,time_at(1),"America/Los_Angeles" if pdt else ZONES[cell])
            t = outcome(job,1)
            if t.covered and t.peaks:
                counts[cell] += 1
                dev.append({p:s.pair for p,s in audit_grid(f,start,t).items()})
                xs.append((log(h.scale),log(h.exposure)))
    if development is not None:
        development.update(counts)
    if not pilot and not all(counts.values()):
        raise ValueError(f"Empty required development stratum {counts}; record a protocol decision")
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
            ids = identities(items(cell, metadata=True),cell,time_at(t)) if t == 3 else {}
            pool = average([r.vector for r in prev.values()]) if prev else None
            today = {}
            include = prev.__contains__ if t == 3 else (lambda i: not pilot or i%2 == 1)
            for (c,i),job in items(cell, include=include):
                h = history(job,t-1)
                s = initial(job,time_at(t)) if t==2 else prev[i].ends["E"]
                starts = {m:(s if t==2 else prev[i].ends[m]) for m in METHODS}
                issue = dict(cell=cell,id=i,issue=time_at(t),starts=starts,vertical_scaling=scaling(job,time_at(t)))
                if s is None or not h.usable:
                    if issue_archive:
                        issue_archive(dict(**issue,action="abstain",retained=starts))
                    coverage.append((cell,i,t,"abstain",h.running,h.exposure))
                    continue
                fc = Forecast(h,time_at(t),"America/Los_Angeles" if pdt else ZONES[cell])
                selected,meta = decide(i,prev,prior,pooled,pool,ids,spread,qs[i]) if t==3 else (
                    dict.fromkeys(METHODS,pooled),{})
                schedules = {m:(external(m,fc,starts[m]) if m in fc.external else fc.schedule(selected[m]))
                             for m in METHODS}
                if t==2:
                    assert schedules["E"]==schedules["P"]
                # No method is passed current outcome: only now can the evaluator open its window.
                if issue_archive:
                    issue_archive(dict(**issue,action="issue",
                        grid_start=starts["E"],policy={m:p for m,p in selected.items() if m not in fc.external},
                        grid={str(p):transitions(fc.schedule(p)) for p in GRID},
                        issued={m:transitions(v) for m,v in schedules.items()}))
                closed = history(job,t)
                f = matured_outcome(job,closed,shorter)
                if full_hours:
                    closed.peaks = frequency_hours(closed)
                    if f is not closed:
                        f.peaks = frequency_hours(f)
                vector, close_scores = issued_scores(closed,fc,schedules,starts)
                if f is closed:
                    primary, result = vector, close_scores.copy()
                else:
                    primary, result = issued_scores(f,fc,schedules,starts)
                evaluable = bool(result)
                coverage.append((cell,i,t,"closed" if evaluable else "attrition",f.running,f.exposure))
                rec = Closed(s,(log(h.scale),log(h.exposure)),selected,
                    MappingProxyType(schedules),result,vector,fc,f,meta,close_scores=close_scores,
                    outcome_vector=primary,excluded_us=f.observed_us-closed.observed_us)
                rec.metrics.update(vertical_scaling=issue["vertical_scaling"],starts=starts,issue=time_at(t),
                    distinct=len({fc.schedule(a) for a in GRID}), prior_exposure=h.exposure)
                # A job can use an alloc without sharing its logical job identity.
                rec.metrics["seen_in_alloc"] = any(row[0] <= time_at(t) and row[5]
                                                   for row in job.meta if len(row) > 5)
                for name in fc.external:
                    rec.policy.pop(name)  # A flat or historical rule is independent of P.
                if t==3 and evaluable:
                    score_hindsight(rec, prev[i], closed)
                if archive:
                    archive(t, cell, i, rec)
                if not evaluable and not (t==2 and vector):
                    continue
                rec.ends = {m:v[-1] for m,v in schedules.items()}
                rec.grid_ends = {p:fc.schedule(p)[-1] for p in GRID}
                rec.used = sum(float(x)*d for _,_,x,d in f.pieces)
                rec.differs = {m:v != schedules["E"] for m,v in schedules.items()}
                if archive:
                    rec.forecast = None
                    f.pieces.clear()
                    f.samples.clear()
                    f.measurements.clear()
                    f.peaks.clear()
                    rec.sched = {}
                if vector:
                    today[i] = rec
                if evaluable:
                    rr.append((t,cell,i,rec))
            prev = today
        records.extend(rr)
    return pooled,records,coverage


@contextmanager
def open_journals(directory):
    # A repeated run keeps earlier issue evidence, including interrupted runs.
    run_number = 1
    while True:
        suffix = "" if run_number==1 else f"-{run_number}"
        try:
            issues = (directory/f"issues{suffix}.ndjson").open("x")
            break
        except FileExistsError:
            run_number += 1
    with issues, (directory/f"closes{suffix}.ndjson").open("x") as closes:
        yield issues, closes


def main(argv=None):
    from stats import report, ledger_entry, writejson
    from synthetic import rows, large_rows
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic",action="store_true")
    g.add_argument("--synthetic-large", type=int, metavar="COLLECTIONS")
    g.add_argument("--input", nargs="+",type=Path)
    g.add_argument("--fixture-input", nargs="+",type=Path,help="generated pilot fixture shards")
    g.add_argument("--local-extraction",nargs="+",type=Path,metavar="DIR")
    p.add_argument("--input-smoke",action="store_true",help="load records and reconstruct four weeks, then stop")
    p.add_argument("--smoke-collection",type=int,help="limit a local input smoke test to one collection")
    p.add_argument("--manifest",type=Path,help="source counts by cell and kind for tagged input diagnostics")
    p.add_argument("--diagnostics-only",action="store_true")
    p.add_argument("--pdt",action="store_true")
    p.add_argument("--full-hours",action="store_true")
    p.add_argument("--shorter",action="store_true")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--phase",choices=["pilot","confirm"], default="pilot")
    p.add_argument("--draws",type=int,default=10000)
    from resources import active
    active()
    a = p.parse_args(argv)
    if a.draws < 1:
        p.error("--draws must be positive")
    synthetic = bool(a.synthetic or a.synthetic_large is not None or a.fixture_input)
    if a.synthetic_large is not None and a.synthetic_large < 16:
        p.error("large fixture requires at least 16 collections")
    if synthetic and a.phase!="pilot":
        p.error("the fixture is pilot-only")
    scoring = not (a.input_smoke or a.diagnostics_only)
    if a.input and scoring and a.phase=="pilot":
        p.error("observed pilot scoring requires a passed audit and --local-extraction")
    freeze_sha256 = None
    audited_counts = {}
    from protocol import audited, verify_freeze
    if a.phase=="confirm" and scoring:
        if not a.local_extraction or a.manifest:
            raise ValueError("confirmation requires audited local snapshots")
        freeze_sha256 = verify_freeze()
        if a.draws!=10000:
            p.error("confirmation requires the registered 10000 paired draws")
    local_cells = {}
    if a.smoke_collection is not None and not (a.input_smoke and a.local_extraction):
        p.error("--smoke-collection requires --local-extraction and --input-smoke")
    for directory in a.local_extraction or []:
        snapshot = json.loads((directory/"snapshot.json").read_text())
        cell = snapshot["cell"]
        if snapshot.get("resource","cpu")!=PROFILE.name:
            p.error(f"extraction {directory} replays {snapshot.get('resource','cpu')}, not {PROFILE.name}; "
                    "set ONE_REPORT_RESOURCE to match")
        if cell in local_cells or cell not in ("a" if a.phase=="pilot" else "bcdefgh"):
            p.error(f"unexpected or repeated local cell {cell}")
        if snapshot["status"]!="complete" and not a.input_smoke:
            p.error("partial snapshots require --input-smoke")
        if scoring or a.diagnostics_only and a.phase=="confirm":
            _, audited_counts[cell] = audited(cell, directory)
        local_cells[cell] = directory
    def source():
        if a.synthetic:
            yield from rows()
        elif a.synthetic_large is not None:
            yield from large_rows(a.synthetic_large)
        elif local_cells:
            from local_rows import local_rows
            for cell, directory in local_cells.items():
                yield from local_rows(directory,cell,scratch,a.smoke_collection)
        else:
            for path in a.input or a.fixture_input:
                with path.open() as f:
                    for line in f:
                        row = json.loads(line,parse_float=str)
                        if a.phase=="pilot" and row["cell"]!="a":
                            raise ValueError("pilot input requires only cell a")
                        yield row
    digest = sha256()
    def hashing():
        for r in source():
            digest.update(json.dumps(r,sort_keys=True, separators=(",",":")).encode()+b"\n")
            yield r
    manifest = json.loads(a.manifest.read_text()) if a.manifest and not local_cells else audited_counts
    a.out.mkdir(parents=True, exist_ok=True)
    scratch_root = Path(__file__).resolve().parents[2]/".state" if local_cells else a.out
    scratch_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch_root) as scratch:
        scratch = Path(scratch)
        jobs = Spool(scratch/"rows.db", hashing())
        if a.input_smoke:
            with closing(jobs.db):
                kinds = defaultdict(int)
                for (_, kind), n in jobs.counts.items():
                    kinds[kind] += n
                if set(kinds)!={"collection","instance","usage"}:
                    raise ValueError("smoke input requires records of all three kinds")
                measured = 0
                for cell in sorted({c for c,_ in jobs.counts}):
                    for _,job in jobs.items_for(cell):
                        for index in range(4):
                            measured += week(job,index,shorter=a.shorter).observed_us
                writejson(a.out/"input-smoke.json",dict(resource=PROFILE.name,unit=PROFILE.unit,rows=kinds,observed_us=measured,
                    collection=a.smoke_collection,synthetic=synthetic,input_sha256=digest.hexdigest(),
                    snapshots={c:json.loads((p/"snapshot.json").read_text())["usage_sha256"]
                               for c,p in local_cells.items()}))
            return
        if a.phase=="confirm":
            jobs.verify(manifest)
        def publish_diagnostics():
            diag=diagnostics(jobs.items_for,"a" if a.phase=="pilot" else "bcdefgh",a.phase=="pilot",
                             shorter=a.shorter,full_hours=a.full_hours,pdt=a.pdt)
            for cell in local_cells:
                if cell not in audited_counts:
                    continue
                import csv
                from protocol import resource_results
                with (resource_results()/f"extraction-audit-{cell}/usage-population.csv").open() as f:
                    population = list(csv.DictReader(f))
                diag[cell]["raw_usage_population"] = population
                metric = PROFILE.exposure_metric
                integral = PROFILE.population_integral
                cpu = sum(float(r[integral] or 0) for r in population
                          if 21<=int(r["day"])<28 and r["allocation"]=="top_level" and r["collection_type"]=="0"
                          and (a.phase!="pilot" or r["odd_id"]=="true"))/HOUR
                diag[cell][f"raw_population_{metric}_hours"] = cpu
                diag[cell][f"paired_{metric}_share"] = diag[cell][f"paired_{metric}_hours"]/cpu if cpu else None
            writejson(a.out/"diagnostics.json",diag)
            return {cell:values["audit_by_week"] for cell,values in diag.items()}
        if a.diagnostics_only:
            publish_diagnostics()
            jobs.db.close()
            return
        development={}
        label = "SYNTHETIC — not evidence" if synthetic else f"Observed {a.phase} cohort"
        with closing(jobs.db), open_journals(a.out) as (issues,closes), (scratch/"ledger.ndjson").open("w") as ledger:
            journals = dict(issues=Path(issues.name).name,closes=Path(closes.name).name)
            def archive(t, cell, ident, rec):
                entry = ledger_entry(cell, ident, rec, synthetic, a.phase)
                key = dict(resource=PROFILE.name,unit=PROFILE.unit,cell=cell,id=ident,issue=entry["issue"],label=label)
                print(json.dumps(dict(**key,action="close",disposition="closed" if rec.vector else "attrition",
                    issued_scores=entry["close_time_scores"],scores=entry["scores"])),file=closes,flush=True)
                print(json.dumps(dict(**key,action="matured",issued_scores=entry["issued_scores"],
                    excluded_at_close_us=rec.excluded_us)),file=closes,flush=True)
                if entry["oracle"] is not None:
                    print(json.dumps(dict(**key,action="retrospective",score=entry["oracle"],
                        policy=rec.policy["O"],starts=rec.metrics["O_path_starts"])),file=closes,flush=True)
                print(json.dumps(entry), file=ledger)
            def persist_issue(issue):
                print(json.dumps(dict(issue,label=label,resource=PROFILE.name,unit=PROFILE.unit)),file=issues,flush=True)
            try:
                pooled, rec, cover = replay(jobs, a.phase=="pilot", archive, persist_issue,
                                            manifest,development,a.pdt,a.shorter,a.full_hours)
            finally:
                if development:
                    writejson(a.out/"development.json",dict(resource=PROFILE.name,unit=PROFILE.unit,cells=development))
            input_audit=publish_diagnostics()
        report(scratch, pooled, rec, cover, a.draws, synthetic, digest.hexdigest(), a.phase,
               archived=True, development=development,input_audit=input_audit,journals=journals,
               variants=dict(pdt=a.pdt,full_hours=a.full_hours,shorter=a.shorter))
        if freeze_sha256:
            writejson(a.out/"protocol.json", dict(freeze_sha256=freeze_sha256))
        for name in ("ledger.ndjson", "summary.json", "report.md"):
            (scratch/name).replace(a.out/name)


if __name__=="__main__":
    main()
