#!/usr/bin/env python3
"""Replay P and all selectable baselines. JSON schedules remain untouched after issue."""
import argparse
from collections import defaultdict
from dataclasses import dataclass, field, replace
from contextlib import closing, contextmanager
from tempfile import TemporaryDirectory
from spool import Spool
from diagnostics import diagnostics, scaling
from stats import transitions
from functools import cache
from math import log
from hashlib import sha256
import json
from statistics import pstdev
from pathlib import Path
from types import MappingProxyType

from policies import (ZONES, Forecast, average, choose, external, score, shrink,
                      snap, track)
from resources import PROFILE, Profile, development_profiles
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


def evaluator(fc, truth):
    @cache
    def base(schedule, start):
        return score(schedule, start, truth, fc.scale)

    @cache
    def evaluate(schedule, start, gamma):
        result = base(schedule, start)
        if gamma == PROFILE.gamma:
            return result
        cost = result.r / (float(fc.scale) * truth.exposure) + gamma * result.changes
        return replace(result, cost=cost)

    return lambda schedule, start, profile: evaluate(schedule, start, profile.gamma)


def issued_scores(truth, fc, schedules, starts, profile, evaluate):
    if not truth.covered or not truth.peaks:
        return {}, {}
    return ({p:evaluate(fc.schedule(p), starts["E"], profile).pair for p in profile.grid},
            {m:evaluate(schedules[m], starts[m], profile) for m in METHODS})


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


def decide(i, prev, prior, p, pool, ids, spread, priors, profile=PROFILE):
    policy = dict.fromkeys(METHODS, p)
    info = {"refresh_frequency":{str(a):float(pool[a][0]) for a in profile.grid},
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
        scorevec = shrink(prior,v,0 if m=="last-winner" else profile.n0)
        grid = tuple(a for a in profile.grid if m!="E-fixedK" or a[1]==p[1])
        policy[m],info[m+"_fallback"] = choose(scorevec,p,grid,profile)
        if m=="E":
            info["crossings"] = sum((scorevec[a][0]<=profile.eps)!=(prior[a][0]<=profile.eps) for a in profile.grid)
            info["rank_reversals"] = sum((prior[a][1]-prior[b][1])*(scorevec[a][1]-scorevec[b][1])<0
                                          for idx,a in enumerate(profile.grid) for b in profile.grid[:idx])
    for m in ("Q-grid","Q-cont"):
        q = track(priors[m],rec.close_scores[m].pair[0],profile)
        priors[m] = q
        policy[m] = (snap(q,profile) if m=="Q-grid" else q,p[1])
    return policy,info


def score_hindsight(rec, prevrec, profile, closed_score, matured_score):
    """The readout has access to outcomes. It owns no request history."""
    for evaluate, old_vector, results in (
            (matured_score, prevrec.outcome_vector, rec.result),
            (closed_score, prevrec.vector, rec.close_scores)):
        if not results or not old_vector:
            continue
        # Reservation and shortfall do not depend on the start, but changes do.
        candidates = {p:evaluate(rec.forecast.schedule(p),prevrec.grid_ends[p],profile)
                      for p in profile.grid}
        costs = {p:tuple((a+b)/2 for a,b in zip(old_vector[p],s.pair))
                 for p,s in candidates.items()}
        best,_ = choose(costs, profile=profile)
        results["O"] = candidates[best]
        if results is rec.result:
            rec.policy["O"] = best
            rec.metrics["O_start"] = prevrec.grid_ends[best]
            rec.metrics["O_path_starts"] = [prevrec.start, prevrec.grid_ends[best]]


def replay(jobs, pilot=True, archive=None, issue_archive=None, manifest=None,
           development=None, pdt=False, shorter=False, full_hours=False):
    if not pilot and not isinstance(jobs, Spool):
        raise ValueError("confirmation requires a verified export manifest")
    if not pilot:
        jobs.verify(manifest)
    return _replay_cohort(jobs, [PROFILE], "a" if pilot else "bc", "a" if pilot else "defgh",
                         1 if pilot else None, archive, issue_archive, development,
                         pdt, shorter, full_hours)[0]


@dataclass
class PolicyRun:
    profile: Profile
    compact: bool = False
    dev: list = field(default_factory=list)
    prior: dict = field(default_factory=dict)
    pooled: tuple = ()
    prev: dict = field(default_factory=dict)
    pool: dict = field(default_factory=dict)
    today: dict = field(default_factory=dict)
    records: list = field(default_factory=list)
    coverage: list = field(default_factory=list)


def _replay_cohort(jobs, profiles, fit_cells, evaluation_cells, parity, archive, issue_archive,
                  development, pdt, shorter, full_hours, compact=False):
    def history(job, t):
        return week(job,t,shorter=shorter)

    def outcome(job,t):
        w = history(job,t)
        if full_hours:
            w.peaks = frequency_hours(w)
        return w
    def items(cell, metadata=False, include=None):
        if hasattr(jobs, "items_for"):
            return jobs.items_for(cell, metadata, include)
        return ((key, jobs[key]) for key in sorted(jobs) if key[0] == cell and (include is None or include(key[1])))

    runs = [PolicyRun(profile, compact) for profile in profiles]
    xs = []
    counts = {}
    for cell in fit_cells:
        counts[cell] = 0
        for (_, i), job in items(cell, include=(lambda i: i%2 == 0) if cell == "a" else None):
            h = history(job, 0)
            start = initial(job,time_at(1))
            if not h.usable or start is None:
                continue
            f = Forecast(h,time_at(1),"America/Los_Angeles" if pdt else ZONES[cell])
            t = outcome(job,1)
            if t.covered and t.peaks:
                counts[cell] += 1
                evaluate = evaluator(f, t)
                for run in runs:
                    run.dev.append({p:evaluate(f.schedule(p),start,run.profile).pair for p in run.profile.grid})
                xs.append((log(h.scale),log(h.exposure)))
    if development is not None:
        development.update(counts)
    if fit_cells != "a" and not all(counts.values()):
        raise ValueError(f"Empty required development stratum {counts}; record a protocol decision")
    if not xs:
        raise ValueError("No evaluable monolithic development week")
    for run in runs:
        run.prior = average(run.dev)
        run.dev.clear()
        run.pooled, _ = choose(run.prior, profile=run.profile)
    spread = [pstdev(a) for a in zip(*xs)]
    for cell in evaluation_cells:
        for run in runs:
            run.prev = {}
        for t in (2,3):
            ids = identities(items(cell, metadata=True),cell,time_at(t)) if t == 3 else {}
            for run in runs:
                run.pool = average([r.vector for r in run.prev.values()]) if run.prev else None
                run.today = {}
            # Feedback eligibility is determined solely by the measured week.
            include = runs[0].prev.__contains__ if t == 3 else (
                lambda i: cell != "a" or parity is None or i%2 == parity)
            for (c,i),job in items(cell, include=include):
                h = history(job,t-1)
                @cache
                def forecast():
                    return Forecast(h,time_at(t),"America/Los_Angeles" if pdt else ZONES[cell])
                @cache
                def outcomes():
                    closed = history(job,t)
                    f = matured_outcome(job,closed,shorter)
                    if full_hours:
                        closed.peaks = frequency_hours(closed)
                        if f is not closed:
                            f.peaks = frequency_hours(f)
                    evaluate = evaluator(forecast(), closed)
                    return closed, f, evaluate, evaluate if f is closed else evaluator(forecast(), f)
                for run in runs:
                    score_job(run, job, i, cell, t, h, forecast, outcomes, ids, spread,
                              archive, issue_archive)
            for run in runs:
                run.prev = run.today
    return [(r.pooled, r.records, r.coverage) for r in runs]


def score_job(run, job, i, cell, t, h, forecast, outcomes, ids, spread, archive, issue_archive):
    profile, prev, pooled = run.profile, run.prev, run.pooled
    s = initial(job,time_at(t)) if t==2 else prev[i].ends["E"]
    starts = {m:(s if t==2 else prev[i].ends[m]) for m in METHODS}
    issue = dict(cell=cell,id=i,issue=time_at(t),starts=starts,vertical_scaling=scaling(job,time_at(t)))
    if s is None or not h.usable:
        if issue_archive:
            issue_archive(dict(**issue,action="abstain",retained=starts))
        run.coverage.append((cell,i,t,"abstain",h.running,h.exposure))
        return
    fc = forecast()
    selected,meta = decide(i,prev,run.prior,pooled,run.pool,ids,spread,
        dict.fromkeys(("Q-grid","Q-cont"),pooled[0]),profile) if t==3 else (
        dict.fromkeys(METHODS,pooled),{})
    schedules = {m:(external(m,fc,starts[m]) if m in fc.external else fc.schedule(selected[m]))
                 for m in METHODS}
    if t==2:
        assert schedules["E"]==schedules["P"]
    # No method is passed current outcome: only now can the evaluator open its window.
    if issue_archive:
        issue_archive(dict(**issue,action="issue",
            grid_start=starts["E"],policy={m:p for m,p in selected.items() if m not in fc.external},
            grid={str(p):transitions(fc.schedule(p)) for p in profile.grid},
            issued={m:transitions(v) for m,v in schedules.items()}))
    closed, f, closed_score, matured_score = outcomes()
    vector, close_scores = issued_scores(closed,fc,schedules,starts,profile,closed_score)
    if f is closed:
        primary, result = vector, close_scores.copy()
    else:
        primary, result = issued_scores(f,fc,schedules,starts,profile,matured_score)
    evaluable = bool(result)
    run.coverage.append((cell,i,t,"closed" if evaluable else "attrition",f.running,f.exposure))
    rec = Closed(s,(log(h.scale),log(h.exposure)),selected,
        MappingProxyType(schedules),result,vector,fc,f,meta,close_scores=close_scores,
        outcome_vector=primary,excluded_us=f.observed_us-closed.observed_us)
    rec.metrics.update(vertical_scaling=issue["vertical_scaling"],starts=starts,issue=time_at(t),
        distinct=len({fc.schedule(a) for a in profile.grid}), prior_exposure=h.exposure)
    # A job can use an alloc without sharing its logical job identity.
    rec.metrics["seen_in_alloc"] = any(row[0] <= time_at(t) and row[5]
                                       for row in job.meta if len(row) > 5)
    for name in fc.external:
        rec.policy.pop(name)  # A flat or historical rule is independent of P.
    if t==3 and evaluable:
        score_hindsight(rec, prev[i], profile, closed_score, matured_score)
    if archive:
        archive(t, cell, i, rec)
    if not evaluable and not (t==2 and vector):
        return
    rec.ends = {m:v[-1] for m,v in schedules.items()}
    rec.grid_ends = {p:fc.schedule(p)[-1] for p in profile.grid}
    rec.used = sum(float(x)*d for _,_,x,d in f.pieces)
    rec.differs = {m:v != schedules["E"] for m,v in schedules.items()}
    if archive or run.compact:
        rec.forecast = None
        rec.actual = replace(f, pieces=[], samples=[], measurements=[], peaks={})
        rec.sched = {}
    if vector and t == 2:
        run.today[i] = rec
    if evaluable and (not run.compact or t == 3):
        run.records.append((t,cell,i,rec))


def tune(jobs, configs, profiles, audited_counts, args, synthetic, fingerprint):
    from stats import compare, writejson

    cells = sorted({cell for cell, kind in jobs.counts})
    if not cells or set(cells) - set("abc"):
        raise ValueError("tuning requires development cells a through c")
    if audited_counts and set(cells) != set(audited_counts):
        raise ValueError("loaded cells differ from audited snapshots")
    for cell, expected in audited_counts.items():
        if {kind: jobs.counts[cell, kind] for kind in expected} != expected:
            raise ValueError(f"loaded counts differ from audit for {cell}")
    fit = "a" if "a" in cells else cells
    development = {}
    results = _replay_cohort(jobs, profiles, fit, cells, int(args.split == "odd"),
        None, None, development, args.pdt, args.shorter, args.full_hours, compact=True)
    summaries = []
    for config, profile, (pooled, records, _) in zip(configs, profiles, results):
        paired = [(cell,i,r) for t,cell,i,r in records if t == 3]
        if {cell for cell,i,r in paired} != set(cells):
            raise ValueError("no paired tuning outcomes for a required development cell")
        settings = {key: getattr(profile, key) for key in ("taus", "second", "eps", "gamma", "n0", "eta")}
        summaries.append(dict(config=config, settings=settings, pooled=pooled, paired=len(paired),
                              comparison=compare(paired, "P", args.draws)))
    writejson(args.out/"tuning.json", dict(resource=PROFILE.name, synthetic=synthetic,
        development=development, cells=cells, split=args.split or "even",
        input_sha256=fingerprint, draws=args.draws,
        code_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")},
        variants=dict(shorter=args.shorter, full_hours=args.full_hours, pdt=args.pdt),
        summaries=summaries))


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
    p.add_argument("--configs", type=Path, help="development-only JSON list of policy overrides")
    p.add_argument("--split", choices=["even", "odd"], help="cell-a tuning evaluation IDs (default even)")
    p.add_argument("--phase",choices=["pilot","confirm"], default="pilot")
    p.add_argument("--draws",type=int,default=10000)
    from resources import active
    active()
    a = p.parse_args(argv)
    if a.split and not a.configs:
        p.error("--split requires --configs")
    if a.configs and (a.phase != "pilot" or a.input_smoke or a.diagnostics_only or a.manifest):
        p.error("--configs requires development scoring")
    if a.configs:
        configs = json.loads(a.configs.read_text())
        profiles = development_profiles(configs)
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
        allowed_cells = ("abc" if a.configs else "a") if a.phase=="pilot" else "bcdefgh"
        if cell in local_cells or cell not in set(allowed_cells):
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
        if a.configs:
            with closing(jobs.db):
                tune(jobs, configs, profiles, audited_counts, a, synthetic, digest.hexdigest())
            return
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
                from protocol import audit_dir
                with (audit_dir(cell, PROFILE.name)/"usage-population.csv").open() as f:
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
