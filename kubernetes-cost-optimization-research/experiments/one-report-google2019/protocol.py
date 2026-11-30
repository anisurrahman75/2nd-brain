"""Local full-cell extraction, isolated pilot and protocol freeze."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from resources import PROFILE, PROFILES
import sys
from precision import dispersion, projection
from sql.duckdb import extract
from sql.duckdb.extract import manifest_rows, inventory, verify_provenance
from sql.duckdb.run import DATA, EXPERIMENT, ROOT, ZONES, execute, quote
from stats import writejson

RESULTS = EXPERIMENT / "results"
SCRATCH = ROOT / ".state"
PLAN = ROOT / "research/design/paper-algorithm-plan.md"
ASSIGNMENT = dict(pilot=["a"], development=list("bc"), confirmation=list("defgh"))


def resource_results():
    return RESULTS/PROFILE.name


def bundle_path(cell):
    root = os.environ.get("ONE_REPORT_BUNDLES")
    return Path(root).resolve()/cell if root else None


def audit_dir(cell, resource):
    bundle = bundle_path(cell)
    return bundle/resource/"audit" if bundle else RESULTS/resource/f"extraction-audit-{cell}"


def snapshot_dir(cell, resource):
    bundle = bundle_path(cell)
    return bundle/resource/"snapshot" if bundle else SCRATCH/read(audit_dir(cell, resource)/"passed.json")["snapshot"]


def planning_funnels():
    bundle = bundle_path("a")
    return bundle/"planning" if bundle else RESULTS/"funnel-local"


def planning_projection(pilot):
    from sql.duckdb.run import candidate_binding
    funnels = planning_funnels()
    if bundle_path("a"):
        from cell_bundle import verify
        verify(bundle_path("a"), "a")
        return projection(pilot, funnels, PROFILE.name)
    for cell in ASSIGNMENT["confirmation"]:
        folder = funnels/cell
        extract.require_recovery(DATA,cell,SCRATCH/"gcd2019-recover.log")
        inventory(SCRATCH,cell,manifest_rows(cell))
        if read(folder/"candidate-binding.json") != candidate_binding(cell,folder/"candidates.parquet"):
            raise ValueError(f"planning funnel provenance differs for {cell}")
    return projection(pilot,funnels,PROFILE.name)


def digest(path):
    with path.open("rb") as f:
        h = sha256()
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def hashes(directory, paths):
    return {str(p.relative_to(directory)): digest(p) for p in sorted(paths)}


def read(path):
    return json.loads(path.read_text())


def extraction_sources():
    directory = EXPERIMENT/"sql/duckdb"
    return hashes(EXPERIMENT, [*directory.glob("*.sql"), *directory.glob("*.py"),
                               *(EXPERIMENT/name for name in ("protocol.py","local_rows.py","spool.py","trace.py","resources.py"))])


def check_saved_exposure(cell, work, audit, candidates):
    expected = candidates.with_name("candidate-exposure.csv")
    execute(f"""COPY (WITH expected AS (FROM read_csv_auto({quote(expected)})), measured AS (
            SELECT day//7 w,sum(running_us::HUGEINT) us FROM read_csv_auto({quote(audit/'days.csv')})
            GROUP BY 1
        ) SELECT weeks.w,coalesce(e.us,0) funnel_us,coalesce(m.us,0) extraction_us,
            extraction_us-funnel_us difference_us FROM weeks LEFT JOIN expected e USING(w)
            LEFT JOIN measured m USING(w) ORDER BY 1)
        TO {quote(audit/'proxy-check.csv')} (FORMAT csv, HEADER);""", ":memory:", work, cell)
    with (audit/"proxy-check.csv").open() as f:
        if any(int(r["difference_us"]) for r in csv.DictReader(f)):
            raise ValueError("weekly running exposure differs from saved candidate funnel")


def reconcile_matured(work, out, audit, cell):
    from contextlib import closing
    from decimal import Decimal
    from local_rows import local_rows
    from spool import Spool
    from trace import HOUR, week
    stream = Spool(work/"reconcile.db", local_rows(out,cell,work))
    totals = work/"reader.csv"
    with closing(stream.db), totals.open("w") as f:
        expected = read(audit/"snapshot.json")["counts"].get("replay_rows",0)
        loaded = stream.counts[cell,"usage"]
        if expected!=loaded:
            raise ValueError("replay usage inventory differs from extraction")
        writer = csv.writer(f)
        writer.writerow(("collection_id","instance_index","w","duration","integral"))
        measured_ids = {i for i, in stream.db.execute(
            "SELECT DISTINCT id FROM instances WHERE cell=?", (cell,))}
        for (_,ident),job in stream.items_for(cell, include=measured_ids.__contains__):
            for w in range(4):
                values = {}
                for _,inst,cpu,hours in week(job,w,matured=True).pieces:
                    duration = round(hours*HOUR)
                    row = values.setdefault(inst,[0,Decimal(0)])
                    row[0] += duration
                    row[1] += cpu*duration
                writer.writerows((ident,inst,w,*v) for inst,v in values.items())
    execute(f"""COPY (WITH expected AS (
        SELECT collection_id,instance_index,day//7 w,sum(weight_us) duration,sum(cpu*weight_us) integral
        FROM read_parquet({quote(out/'pieces/*.parquet')}) WHERE disposition='accepted' AND day BETWEEN 0 AND 27
        GROUP BY ALL), actual AS (FROM read_csv({quote(totals)},header=true,columns={{
        'collection_id':'BIGINT','instance_index':'BIGINT','w':'INT','duration':'BIGINT','integral':'DOUBLE'}}))
        SELECT count(*) instance_weeks,count(*) FILTER (WHERE a.duration IS DISTINCT FROM e.duration OR
            abs(a.integral-e.integral)>1e-12*greatest(abs(e.integral),1e-300)) differences
        FROM actual a FULL JOIN expected e USING(collection_id,instance_index,w))
        TO {quote(audit/'matured-check.csv')} (FORMAT csv,HEADER)""",":memory:",work,cell)
    with (audit/"matured-check.csv").open() as f:
        if int(next(csv.DictReader(f))["differences"]):
            raise ValueError("matured reader differs from audited instance-week integrals")


def replay_files(snapshot):
    return [snapshot/"snapshot.json", snapshot/"collection.parquet",
            *snapshot.glob("episodes/*.parquet"), *snapshot.glob("pieces/*.parquet"), *snapshot.glob("memory-windows/*.parquet"),
            *snapshot.glob("usage/*.parquet"), *snapshot.glob("instance/*.parquet")]


def full_audit(cell, log):
    if bundle_path(cell):
        from cell_bundle import reaudit
        return reaudit(bundle_path(cell), cell, PROFILE.name)
    if not any(line[:2]==["done", "instance_usage"] and cell in line[2:]
               for line in map(str.split, log.read_text().splitlines())):
        raise ValueError(f"no instance_usage completion marker for cell {cell}")
    extract.require_recovery(DATA,cell,SCRATCH/"gcd2019-recover.log")
    dest = resource_results()/f"extraction-audit-{cell}"
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    candidates = RESULTS/"funnel-local"/cell/PROFILE.name/"candidates.parquet"
    # Keep the snapshot only once its audit is ready for atomic publication.
    with TemporaryDirectory(dir=SCRATCH, prefix=f"audit-{cell}-") as tmp, TemporaryDirectory(
            dir=RESULTS, prefix=".audit-") as stage:
        work = Path(tmp)
        audit = Path(stage)/"audit"
        out = work/"snapshot"
        rows = manifest_rows(cell)
        receipts, shards = verify_provenance(cell)
        inventory(work, cell, rows)
        extract.partition_inputs(work, cell, candidates, shards, PROFILE.name=="memory")
        extract.reduce(work, out, cell, PROFILE.name=="memory")
        extract.finish(work, out, audit, cell, shards, candidates, "complete")
        execute(f"""COPY (SELECT day,collection_type,allocation,candidate,odd_id,sum(observed_us) observed_us,
                 sum(measured_cpu_us) measured_cpu_us,sum(cpu_us) cpu_us, sum(peak_mem_us) peak_mem_us,
                 sum(measured_peak_mem_us) measured_peak_mem_us,sum(measured_mean_mem_us) measured_mean_mem_us,sum(mem_us) mem_us
                 FROM read_parquet({quote(DATA/'processed'/cell/'usage_population/*.parquet')}) GROUP BY ALL
                 ORDER BY ALL) TO {quote(audit/'usage-population.csv')} (FORMAT csv,HEADER);""",":memory:",work,cell)
        reconcile_matured(work,out,audit,cell)
        check_saved_exposure(cell, work, audit, candidates)
        if manifest_rows(cell) != rows or verify_provenance(cell)!=(receipts,shards):
            raise ValueError("cell input manifest changed during extraction")
        with (audit/"input-manifest.tsv").open("w") as f:
            csv.writer(f, delimiter="\t", lineterminator="\n").writerows(rows)
        counts = {}
        for kind in ("collection", "instance"):
            path = out/("collection.parquet" if kind=="collection" else "instance/*.parquet")
            counts[kind] = int(execute(f"SELECT sum(num_rows) FROM parquet_file_metadata({quote(path)})",
                                       ":memory:", work, cell))
        counts["usage"] = read(audit/"snapshot.json")["counts"].get("replay_rows",0)
        saved = SCRATCH/f"{work.name}-snapshot"
        writejson(audit/"passed.json", dict(resource=PROFILE.name,cell=cell, snapshot=saved.name, counts=counts, provenance_sha256=receipts,
                  extraction_sha256=extraction_sources(),
                  files=hashes(out, replay_files(out)), evidence=hashes(audit, audit.iterdir())))
        out.rename(saved)
        try:
            audit.rename(dest)
        except OSError:
            saved.rename(out)
            raise
    return dest


def audited(cell, directory=None):
    audit = audit_dir(cell, PROFILE.name)
    passed = read(audit/"passed.json")
    if bundle_path(cell):
        from cell_bundle import verify
        verify(bundle_path(cell), cell)
    elif verify_provenance(cell)[0]!=passed["provenance_sha256"]:
        raise ValueError("audited shard provenance changed")
    path = snapshot_dir(cell, PROFILE.name)
    funnel = bundle_path(cell)/"funnel" if bundle_path(cell) else RESULTS/"funnel-local"/cell
    if bundle_path(cell) and cell != "a" and digest(funnel/"candidate-binding.json") != digest(
            planning_funnels()/cell/"candidate-binding.json"):
        raise ValueError(f"cell {cell} differs from the pilot planning funnel")
    if directory is not None and path.resolve()!=directory.resolve():
        raise ValueError(f"snapshot differs from passed audit for {cell}")
    if (passed.get("resource")!=PROFILE.name or read(path/"snapshot.json").get("resource")!=PROFILE.name
        or passed["cell"] != cell or read(path/"snapshot.json")["status"] != "complete"
        or passed["extraction_sha256"] != extraction_sources()
        or digest(funnel/PROFILE.name/"candidates.parquet") != read(path/"snapshot.json")["candidates_sha256"]
        or passed["evidence"] != hashes(audit, (p for p in audit.iterdir() if p.name!="passed.json"))
        or passed["files"] != hashes(path, replay_files(path))):
        raise ValueError(f"extraction audit hashes differ for {cell}")
    return path, passed["counts"]


def pilot_sources():
    scripts = [p for p in EXPERIMENT.glob("*.py") if not p.name.startswith("test_")]
    scripts += list((EXPERIMENT/"sql").rglob("*.py")) + list((EXPERIMENT/"sql").rglob("*.sql"))
    scripts += [DATA/name for name in ("fetch.sh","droplist.sh","fetch_usage.sh","usage_provenance.py","verify_provenance")]
    sources = hashes(ROOT,[PLAN,PLAN.with_name("memory-extension.md"),*scripts])
    for cell in ASSIGNMENT["confirmation"]:
        logical = RESULTS/"funnel-local"/cell/"candidate-binding.json"
        sources[str(logical.relative_to(ROOT))] = digest(planning_funnels()/cell/logical.name)
    logical = resource_results()/"extraction-audit-a/passed.json"
    sources[str(logical.relative_to(ROOT))] = digest(audit_dir("a",PROFILE.name)/"passed.json")
    return sources


def pilot_outputs(out):
    journals = read(out/"summary.json")["journals"]
    return hashes(out,[out/name for name in ("ledger.ndjson","summary.json","dispersion.json","precision.md",
                                             journals["issues"],journals["closes"])])


def pilot(cell):
    if cell!="a":
        raise ValueError("the pilot requires cell a")
    dest = resource_results()/"pilot-a"
    if dest.exists():
        raise FileExistsError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_dir("a",PROFILE.name)
    with TemporaryDirectory(dir=RESULTS, prefix=".pilot-") as tmp:
        out = Path(tmp)/"pilot"
        sources = pilot_sources()
        subprocess.run([sys.executable,"-B",EXPERIMENT/"run.py","--local-extraction",snapshot,"--out",out],
                       env=dict(os.environ,ONE_REPORT_RESOURCE=PROFILE.name),check=True)
        writejson(out/"dispersion.json", dispersion(out/"ledger.ndjson"))
        (out/"precision.md").write_text(planning_projection(read(out/"dispersion.json")))
        if sources != pilot_sources():
            raise ValueError("pilot inputs changed during replay")
        writejson(out/"pilot-input.json",dict(resource=PROFILE.name,sources=sources,outputs=pilot_outputs(out)))
        out.rename(dest)
    return dest


def bundled_manifest_rows(cell):
    with (bundle_path(cell)/"downloader.tsv").open() as f:
        return sorted(r for r in csv.reader(f,delimiter="\t") if r[:1]==[cell] and
                      r[1] in ("instance_events","collection_events","instance_events_recovered","instance_usage"))


def source_manifest_prefix(length=None):
    # fetch.sh appends one TSV row per completed shard, including later cells.
    manifest = bundle_path("a")/"downloader.tsv" if bundle_path("a") else DATA/"manifest.tsv"
    with manifest.open("rb") as f:
        contents = f.read() if length is None else f.read(length)
    end = contents.rfind(b"\n") + 1
    return dict(bytes=end, sha256=sha256(contents[:end]).hexdigest())


def freeze_chain():
    plan = PLAN.read_text()
    register = plan.split("## 2. Protocol register\n",1)[1].split("\n## 3.",1)[0].strip()
    cohort = plan.split("## 3. Google extraction and audit gate\n",1)[1].split("\n## 4.",1)[0].strip()
    pilot_dir = resource_results()/"pilot-a"
    audit = audit_dir("a",PROFILE.name)
    binding = read(pilot_dir/"pilot-input.json")
    if binding.get("resource")!=PROFILE.name or read(pilot_dir/"summary.json").get("resource")!=PROFILE.name:
        raise ValueError("pilot resource differs")
    if binding["sources"]!=pilot_sources() or binding["outputs"]!=pilot_outputs(pilot_dir):
        raise ValueError("pilot inputs or outputs changed; repeat pilot")
    audited("a")
    if dispersion(pilot_dir/"ledger.ndjson")!=read(pilot_dir/"dispersion.json"):
        raise ValueError("pilot dispersion differs from ledger")
    sql = {str(p.relative_to(EXPERIMENT)): p.read_text() for p in (EXPERIMENT/"sql").rglob("*.sql")}
    scripts = [p for p in EXPERIMENT.glob("*.py") if not p.name.startswith("test_")]
    scripts.extend((EXPERIMENT/"sql").rglob("*.py"))
    if (pilot_dir/"precision.md").read_text()!=planning_projection(read(pilot_dir/"dispersion.json")):
        raise ValueError("pilot precision table differs from dispersion and funnel counts")
    with (audit/"input-manifest.tsv").open() as f:
        if list(csv.reader(f, delimiter="\t")) != (bundled_manifest_rows("a") if bundle_path("a") else manifest_rows("a")):
            raise ValueError("pilot source manifest changed")
    evidence = [pilot_dir/n for n in ("summary.json","dispersion.json","precision.md","pilot-input.json")]
    evidence_hashes = hashes(RESULTS,evidence)
    for cell in ZONES:
        names = ["candidates.parquet","candidate-binding.json"]
        if cell in ASSIGNMENT["confirmation"]:
            names.append(f"{PROFILE.name}/funnel.csv")
        for name in names:
            evidence_hashes[f"funnel-local/{cell}/{name}"] = digest(planning_funnels()/cell/name)
    for name in ("passed.json","input-manifest.tsv"):
        evidence_hashes[f"{PROFILE.name}/extraction-audit-a/{name}"] = digest(audit/name)
    return dict(resource=PROFILE.name,grid=PROFILE.grid,design_sha256=digest(PLAN.with_name("memory-extension.md")),register=register, cohort=cohort, plan_sha256=digest(PLAN), assignment=ASSIGNMENT,
                extraction_sql=sql, analysis_sha256=hashes(EXPERIMENT,scripts),
                evidence_sha256=evidence_hashes, input_manifest_sha256=digest(audit/"input-manifest.tsv"),
                confirmation_format="audited-local",
                revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=EXPERIMENT,text=True).strip())


def freeze_inputs():
    chains = {}
    for name in PROFILES:
        result = subprocess.check_output([sys.executable,"-B",__file__,"_chain"],
            env=dict(os.environ,ONE_REPORT_RESOURCE=name),text=True)
        chain = json.loads(result)
        if chain["resource"] != name:
            raise ValueError("freeze chain resource differs")
        chains[name] = chain
    return dict(chains=chains, assignment=ASSIGNMENT)


def sequence(states):
    order = [("cpu","P"),("memory","P"),("cpu","refresh"),("cpu","matched"),
             ("memory","refresh"),("memory","matched")]
    reached = True
    decisions = {}
    for resource,method in order:
        status = states[resource][method] if reached else "not_reached"
        decisions[f"{resource}/E-{method}"] = status
        reached = status == "passed"
    return decisions


def checksum(record):
    return sha256(json.dumps(record,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def freeze(export_manifest, export_files, approved_design=None):
    dest = RESULTS/"protocol-freeze.json"
    if dest.exists():
        raise FileExistsError(dest)
    if export_manifest or export_files:
        raise ValueError("confirmation requires audited local snapshots")
    record = freeze_inputs()
    if any(chain["design_sha256"]!=approved_design for chain in record["chains"].values()):
        raise ValueError("supply the maintainer-approved memory design SHA-256")
    record["approved_design_sha256"] = approved_design
    record["downloader_manifest"] = source_manifest_prefix()
    record.update(frozen_utc=datetime.now(timezone.utc).isoformat(),
                  dirty=bool(subprocess.check_output(["git","status","--porcelain"],cwd=EXPERIMENT)))
    with TemporaryDirectory(dir=RESULTS) as tmp:
        staged = Path(tmp)/"record"
        writejson(staged, dict(record=record, sha256=checksum(record)))
        os.link(staged, dest)  # Atomic no-replace even for simultaneous freezes.
    return dest


def verify_freeze():
    path = RESULTS/"protocol-freeze.json"
    if not path.is_file():
        raise ValueError("confirmation requires a protocol freeze")
    envelope = read(path)
    record = envelope["record"]
    if checksum(record)!=envelope["sha256"]:
        raise ValueError("protocol freeze record hash differs")
    if record.get("approved_design_sha256") != digest(PLAN.with_name("memory-extension.md")):
        raise ValueError("approved memory design differs")
    manifest = record["downloader_manifest"]
    if source_manifest_prefix(manifest["bytes"]) != manifest:
        raise ValueError("frozen downloader manifest prefix changed")
    for key,value in freeze_inputs().items():
        if record.get(key)!=value:
            raise ValueError(f"protocol freeze mismatch: {key}")
    return envelope["sha256"]


def confirm():
    freeze_digest = verify_freeze()
    dest = RESULTS/"confirmation"
    if dest.exists():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=RESULTS,prefix=".confirm-") as tmp:
        out = Path(tmp)/"confirmation"
        states = {}
        for resource in PROFILES:
            paths = [snapshot_dir(c,resource)
                     for c in "bcdefgh"]
            target = out/resource
            subprocess.run([sys.executable,"-B",EXPERIMENT/"run.py","--phase","confirm",
                "--local-extraction",*map(str,paths),"--out",target],check=True,
                env=dict(os.environ,ONE_REPORT_RESOURCE=resource))
            summary = read(target/"summary.json")
            if read(target/"protocol.json")["freeze_sha256"] != freeze_digest:
                raise ValueError("confirmation results have different freezes")
            if summary["resource"] != resource:
                raise ValueError("confirmation resource differs")
            states[resource] = {k:v["descriptive_status"] for k,v in summary["comparisons"].items()}
        if verify_freeze()!=freeze_digest:
            raise ValueError('freeze changed during confirmation')
        writejson(out/"decisions.json",dict(sequence=list(sequence(states).items()),
                  freeze_sha256=freeze_digest,summaries=hashes(out,out.glob("*/summary.json"))))
        out.rename(dest)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command",required=True)
    audit = commands.add_parser("full-audit")
    audit.add_argument("cell",choices=ZONES)
    audit.add_argument("--completion-log",type=Path,default=SCRATCH/"gcd2019-usage.log")
    commands.add_parser("pilot").add_argument("cell",choices=["a"],default="a",nargs="?")
    commands.add_parser("precision")
    lock = commands.add_parser("freeze")
    lock.add_argument("--approved-design-sha256")
    lock.add_argument("--input", type=Path, nargs="+", help=argparse.SUPPRESS)
    lock.add_argument("--manifest",type=Path, help=argparse.SUPPRESS)
    commands.add_parser("confirm")
    args = parser.parse_args(argv)
    if args.command=="full-audit":
        print(full_audit(args.cell,args.completion_log))
    elif args.command=="pilot":
        print(pilot(args.cell))
    elif args.command=="precision":
        print(planning_projection(read(resource_results()/"pilot-a/dispersion.json")), end="")
    elif args.command=="freeze":
        print(freeze(args.manifest, args.input,args.approved_design_sha256))
    else:
        print(confirm())


if __name__ == "__main__":
    if sys.argv[1:]==["_chain"]:
        print(json.dumps(freeze_chain()))
    else:
        main()
