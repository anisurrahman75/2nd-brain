"""Development-only configuration, paired snapshot ingestion and tuning journal."""
from collections import Counter, defaultdict
from contextlib import closing, ExitStack
from copy import copy
from dataclasses import replace
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import subprocess
import sys

from local_rows import local_rows
from resources import CPU, MEMORY, PROFILE, development_profiles
from spool import Spool
from tuning_reference import FixedPopulation
from stats import compare, reservation, writejson


def parse_configs(configs):
    if not isinstance(configs,list) or not configs:
        raise ValueError("expected a nonempty configuration list")
    result = []
    for cfg in configs:
        if isinstance(cfg,dict) and cfg.get("joint") is True:
            if PROFILE.name != "cpu" or cfg.keys() - {"joint","cpu","memory"}:
                raise ValueError("joint sweeps take cpu and memory overrides in a CPU process")
            result.append(tuple(development_profiles([cfg.get(p.name,{})],p)[0] for p in (CPU,MEMORY)))
        else:
            result.append(tuple(development_profiles([cfg])))
    return result


def validate(jobs, expected):
    cells = sorted({c for c,k in jobs.counts})
    if not cells or set(cells)-set("abc"):
        raise ValueError("tuning requires development cells a through c")
    if expected and (set(cells)!=set(expected) or any(
            jobs.counts[cell,kind]!=n for cell,kinds in expected.items() for kind,n in kinds.items())):
        raise ValueError("loaded counts differ from audited snapshots")
    return cells


def memory_snapshots(paths, cells):
    snapshots = {}
    for path in paths:
        meta = json.loads((path/"snapshot.json").read_text())
        c = meta["cell"]
        if c not in cells or c in snapshots or meta.get("resource")!="memory" or meta["status"]!="complete":
            raise ValueError("unexpected joint memory snapshot")
        snapshots[c] = path
    if set(snapshots)!=set(cells):
        raise ValueError("joint snapshot cells differ")
    # The audit and extraction registers bind their profile at import.
    counts = {}
    for c,path in snapshots.items():
        script = ("import json,sys; from pathlib import Path; from protocol import audited; "
                  "print(json.dumps(audited(sys.argv[1],Path(sys.argv[2]))[1]))")
        counts[c] = json.loads(subprocess.check_output([sys.executable,"-B","-c",script,c,str(path.resolve())],
            cwd=Path(__file__).parent,env=dict(os.environ,ONE_REPORT_RESOURCE="memory")))
    return snapshots,counts


def fixture_rows(paths,cells):
    for path in paths:
        with path.open() as stream:
            for line in stream:
                row = json.loads(line,parse_float=str)
                if row["cell"] not in cells:
                    raise ValueError("unexpected memory fixture cell")
                yield row


def partition(rows,split,expected,filtered_a=False):
    counts = Counter()
    for row in rows:
        cell = row["cell"]
        counts[cell,row["kind"]] += 1
        if cell!="a" or split=="odd" or int(row["collection_id"])%2==0:
            yield row
    # The Parquet reader independently reconciled the full and selected counts
    # for the pushed-down even partition. All other strata stream in full.
    if filtered_a and split!="odd":
        counts = Counter({key:n for key,n in counts.items() if key[0]!="a"})
        expected = {c:v for c,v in expected.items() if c!="a"}
    if expected and counts != Counter({(c,k):n for c,v in expected.items() for k,n in v.items()}):
        raise ValueError("loaded counts differ from audited snapshots")


def input_hash(rows,digest):
    for row in rows:
        digest.update(json.dumps(row,sort_keys=True,separators=(",",":")).encode()+b"\n")
        yield row


def settings(profile):
    keys = ("taus","second","eps","gamma","n0","eta","bandwidth","recent_shift",
            "memory_block_hours","per_instance","prior_pool","min_collections","observation")
    return {key:getattr(profile,key) for key in keys}


def metrics(profile, pooled, paired, draws):
    controls = {m:compare(paired,m,draws,profile=profile) for m in ("P","refresh","matched")}
    return dict(settings=settings(profile),pooled=pooled,paired=len(paired),comparison=controls.pop("P"),
                freshness=controls)


def gate_sequence(pair,reports):
    sequence = [(p.name,"P") for p in pair]
    sequence += [(p.name,m) for p in pair for m in ("refresh","matched")]
    reached = True
    gates = {}
    for name,m in sequence:
        report = reports[name]
        contrast = report["comparison"] if m=="P" else report["freshness"][m]
        gates[name+"/"+m] = contrast["gate_status"] if reached else "not_reached"
        reached &= contrast["pass_gates"]
    return gates


def cache_comparison(reference,adjusted,keys):
    raw = [{(c,k):r for t,c,k,r in records if t==3} for _,records,_ in reference]
    raw_keys = set.intersection(*(set(v) for v in raw))
    matched = sorted(raw_keys.intersection(keys))
    result = dict(matched=len(matched),unmatched_peak=len(raw_keys-set(keys)),
                  unmatched_adjusted=len(set(keys)-raw_keys))
    for label,records in (("complete_peak",raw[-1]),("without_cache",adjusted)):
        result[label] = {method:sum(reservation(records[k].result[method]) for k in matched)
                         for method in ("E","P","matched","refresh")}
    return result


def sweep(jobs,configs,profiles,counts,args,synthetic,fingerprint,local_cells,scratch,replay):
    cells = validate(jobs,None)
    split = args.split or "even"
    fit = "a" if "a" in cells else cells
    snapshots,mem_counts = (memory_snapshots(args.memory_extraction,cells) if args.memory_extraction
                             else (local_cells,counts) if PROFILE.name=="memory" else ({},{}))
    code = {p.name:sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob("*.py")}
    context = dict(resource=PROFILE.name,synthetic=synthetic,cells=cells,split=split,
                   input_sha256=fingerprint,draws=args.draws,code_sha256=code,
                   variants=dict(shorter=args.shorter,full_hours=args.full_hours,pdt=args.pdt))
    if getattr(args, "tuning_stage", None):
        context["stage"] = args.tuning_stage
    groups = defaultdict(list)
    for index,pair in enumerate(profiles):
        groups[len(pair),pair[-1].observation,any(p.prior_pool!="cell" for p in pair)].append(index)
    summaries = [None]*len(configs)
    hashes = {(PROFILE.name,"peak"):fingerprint}
    banks = {(PROFILE.name,"peak"):jobs}
    log = args.tuning_log or args.out/"tuning-log.ndjson"
    proxy = {}
    cache_audit = {}
    with ExitStack() as stack:
        def bank(profile):
            key = profile.name,profile.observation
            sibling = (profile.name,"complete_peak" if profile.observation=="without_cache" else "without_cache")
            if key not in banks and profile.observation!="peak" and sibling in banks:
                banks[key] = copy(banks[sibling])
                banks[key].observation = profile.observation
                hashes[key] = hashes[sibling]
            if key not in banks:
                if snapshots:
                    rows = (r for c,path in snapshots.items() for r in local_rows(
                        path,c,scratch,cache_windows=profile.observation!="peak",
                        even_only=c=="a" and split=="even",audited_counts=mem_counts[c]))
                else:
                    if profile.observation!="peak":
                        raise ValueError("cache tuning requires an audited episode-linked memory snapshot")
                    rows = fixture_rows(args.memory_fixture,cells)
                digest = sha256()
                spool = Spool(scratch/("-".join(key)+".db"),input_hash(partition(rows,split,mem_counts,filtered_a=bool(snapshots)),digest),profile.observation)
                stack.enter_context(closing(spool.db))
                if validate(spool,None)!=cells:
                    raise ValueError("joint resource cells differ")
                banks[key],hashes[key] = spool,digest.hexdigest()
            return banks[key]

        registered = {}
        for base in ((CPU,MEMORY) if getattr(args, "paired_reference", False) or any(len(pair)==2 for pair in profiles) else (PROFILE,)):
            pop = FixedPopulation(base,bank(base),args.shorter,args.full_hours)
            pop.pooled = replay(bank(base),[base],fit,cells,int(split=="odd"),None,None,{},
                args.pdt,args.shorter,args.full_hours,compact=True,fixed_score=pop.register)[0][0]
            registered[base.name] = pop
        keys_fixed = sorted(set.intersection(*({k for k,(_,_,unknown) in pop.reference.items() if not unknown} for pop in registered.values())))
        fixed_set = set(keys_fixed)
        context["reference_population_sha256"] = sha256(json.dumps(keys_fixed,separators=(",",":")).encode()).hexdigest()
        context["reference_exclusions"] = {name:dict(weeks=len(pop.reference.keys()-fixed_set),
            observed_us=sum(pop.reference[k][0].observed_us for k in pop.reference.keys()-fixed_set))
            for name,pop in registered.items()}
        context["reference_inputs"] = {name:hashes[name,"peak"] for name in registered}
        context["partition_counts"] = {name:{c:{k:pop.bank.counts[c,k] for k in ("collection","instance","usage")}
                                            for c in cells} for name,pop in registered.items()}
        from protocol import audit_dir
        context["source_audits"] = {name:{c:sha256((audit_dir(c,name)/"passed.json").read_bytes()).hexdigest()
                                          for c in cells} for name in registered} if local_cells else {}

        cell_keys = {c: [key for key in keys_fixed if key[0] == c] for c in cells} if context.get("stage") == "check" else {}

        def record(i,summary):
            fixed = {}
            for name,pop in registered.items():
                arm = next((p for p in profiles[i] if p.name==name),None)
                entries = trial.get(id(arm), {})
                fixed[name] = pop.report(keys_fixed, entries, args.draws)
                if context.get("stage") == "check":
                    by_cell = summary.setdefault("fixed_by_cell", {})
                    for c in cells:
                        by_cell.setdefault(c, {})[name] = pop.report(cell_keys[c], entries, args.draws)
            summary["fixed"] = fixed
            summary["reserved_objective"] = sum(r["trial_E"]*(.5 if name=="memory" and len(fixed)>1 else 1)
                                                for name,r in fixed.items())
            summary["eligible_to_rank"] = {c for c,_ in keys_fixed}==set(cells) and all(
                r["pass_harms"] for r in fixed.values())

            pair = profiles[i]
            identity = {p.name:settings(p) for p in pair}
            canonical = json.dumps(identity,default=float,sort_keys=True,separators=(",",":"))
            summary.update(config=configs[i],effective_config=identity,config_sha256=sha256(canonical.encode()).hexdigest(),
                           inputs={p.name:hashes[p.name,p.observation] for p in pair})
            summaries[i] = summary
            with log.open("a") as journal:
                print(json.dumps(dict(context,date=datetime.now(timezone.utc).isoformat(),**summary),
                                 sort_keys=True,default=float,allow_nan=False),file=journal)

        for (size,observation,_),indices in groups.items():
            cache_info = {}
            if observation!="peak":
                from memory_sensitivities import cache_counts,oom_proxy
                from protocol import audit_dir
                for c,path in snapshots.items():
                    if c not in proxy:
                        parity = int(split=="odd") if c=="a" else None
                        windows = path/"memory-windows/*.parquet"
                        cache_audit[c] = cache_counts(path,scratch,parity)
                        # The passed audit binds the whole sidecar, including the
                        # assignment and terminal-event columns used by the proxy.
                        receipt = audit_dir(c,"memory")/"passed.json"
                        cache_audit[c]["audit_sha256"] = sha256(receipt.read_bytes()).hexdigest()
                        proxy[c] = oom_proxy(windows,scratch,c,parity)
                cache_info = dict(oom_proxy=proxy,cache_windows=cache_audit)
            batches = [[i] for i in indices] if size==2 else [indices[n:n+2] for n in range(0,len(indices),2)]
            for batch in batches:
                arms = [p for i in batch for p in profiles[i]]
                development = {}
                trial = defaultdict(dict)
                def collect(profile,cell,ident,job,rec):
                    entry = registered[profile.name].evaluate(cell,ident,rec,profile.observation)
                    if entry:
                        trial[id(profile)][cell,ident] = entry
                results = replay(bank(arms[0]),arms,fit,cells,int(split=="odd"),None,None,development,
                    args.pdt,args.shorter,args.full_hours,compact=True,
                    memory_jobs=bank(arms[1]) if size==2 else None,fixed_score=collect)
                evaluated = [{(c,i):r for t,c,i,r in records if t==3} for _,records,_ in results]
                for offset,i in enumerate(batch):
                    pair = profiles[i]
                    keys = sorted(evaluated[0].keys() & evaluated[1].keys()) if size==2 else sorted(evaluated[offset])
                    if size==2:
                        for profile in pair:
                            entries = trial[id(profile)]
                            for key in entries.keys()-set(keys):
                                del entries[key]
                    if {c for c,_ in keys}!=set(cells):
                        record(i,dict(status="insufficient_cohort",development=development,paired=len(keys),
                                      missing_cells=sorted(set(cells)-{c for c,_ in keys}),**cache_info))
                        continue
                    reports = {}
                    combined = dict(E=0,P=0)
                    for arm,profile in enumerate(pair):
                        j = arm if size==2 else offset
                        paired = [(c,k,evaluated[j][c,k]) for c,k in keys]
                        reports[profile.name] = metrics(profile,results[j][0],paired,args.draws)
                        if size==2:
                            for method in combined:
                                combined[method] += (1 if arm==0 else .5)*sum(reservation(r.result[method]) for c,k,r in paired)
                    summary = dict(development=development,**cache_info)
                    if size==2:
                        summary.update(resources=reports,rho=.5,combined_reservation=combined,paired=len(keys))
                    else:
                        summary.update(reports[pair[0].name])
                    if observation=="without_cache":
                        baseline = [replace(p,observation="complete_peak") if p.name=="memory" else p for p in pair]
                        reference = replay(bank(baseline[0]),baseline,fit,cells,int(split=="odd"),None,None,{},
                            args.pdt,args.shorter,args.full_hours,compact=True,
                            memory_jobs=bank(baseline[1]) if size==2 else None)
                        summary["complete_case"] = cache_comparison(reference,evaluated[offset if size==1 else 1],keys)
                    summary["gates"] = gate_sequence(pair,reports)
                    record(i,summary)
    ranking = sorted((i for i,s in enumerate(summaries) if s["eligible_to_rank"]),
                     key=lambda i:(summaries[i]["reserved_objective"],summaries[i]["config_sha256"]))
    pending = args.out/"tuning.json.tmp"
    writejson(pending,dict(context,ranking=ranking,development=summaries[0]["development"],summaries=summaries))
    pending.replace(args.out/"tuning.json")
