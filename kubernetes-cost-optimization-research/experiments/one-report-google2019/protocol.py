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

from precision import dispersion, projection
from sql.duckdb import extract
from sql.duckdb.run import DATA, EXPERIMENT, ROOT, ZONES, execute, quote
from stats import writejson

RESULTS = EXPERIMENT / "results"
SCRATCH = ROOT / ".state"
PLAN = ROOT / "research/design/paper-algorithm-plan.md"
ASSIGNMENT = dict(pilot=["a"], development=list("bc"), confirmation=list("defgh"))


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


def manifest_rows(cell):
    with (DATA/"manifest.tsv").open() as f:
        return sorted(row for row in csv.reader(f, delimiter="\t")
                      if row[:1] == [cell] and row[1] in
                      ("collection_events", "instance_events", "instance_usage"))


def inventory(work, cell, rows):
    for table in ("collection_events", "instance_events", "instance_usage"):
        names = [(r[2].removesuffix(".gz"), int(r[5])) for r in rows if r[1]==table]
        path = DATA/"processed"/cell/table
        if not names or len(dict(names))!=len(names) or any(path.glob("*.part")):
            raise ValueError(f"incomplete or duplicate manifest entries for {cell}/{table}")
        sql = f"""COPY (SELECT file_name,num_rows FROM parquet_file_metadata(
            {quote(path/'*.parquet')})) TO '/dev/stdout' (FORMAT csv, HEADER false)"""
        actual = {Path(p).name: int(n) for p,n in csv.reader(
            execute(sql, ":memory:", work, cell).splitlines())}
        if actual != dict(names):
            raise ValueError(f"{cell}/{table} shard inventory differs from downloader manifest")


def extraction_sources():
    directory = EXPERIMENT/"sql/duckdb"
    return hashes(directory, [*directory.glob("*.sql"), *directory.glob("*.py")])


def check_saved_exposure(cell, work, audit, candidates):
    # Cell a retained the candidate funnel database. Use read-only attachment.
    database = SCRATCH/f"funnel-local/{cell}-resume/state.db"
    if not database.exists():
        return
    execute(f"""ATTACH {quote(database)} AS funnel (READ_ONLY);
        COPY (WITH expected AS (
            SELECT w,sum(running_us) us FROM funnel.exposure
            SEMI JOIN read_parquet({quote(candidates)}) USING(collection_id) GROUP BY w
        ), measured AS (
            SELECT day//7 w,sum(running_us::HUGEINT) us FROM read_csv_auto({quote(audit/'days.csv')})
            GROUP BY 1
        ) SELECT weeks.w,coalesce(e.us,0) funnel_us,coalesce(m.us,0) extraction_us,
            extraction_us-funnel_us difference_us FROM weeks LEFT JOIN expected e USING(w)
            LEFT JOIN measured m USING(w) ORDER BY 1)
        TO {quote(audit/'proxy-check.csv')} (FORMAT csv, HEADER);""", ":memory:", work, cell)
    with (audit/"proxy-check.csv").open() as f:
        if any(int(r["difference_us"]) for r in csv.DictReader(f)):
            raise ValueError("weekly running exposure differs from saved candidate funnel")


def replay_files(snapshot):
    return [snapshot/"snapshot.json", snapshot/"collection.parquet",
            *snapshot.glob("usage/*.parquet"), *snapshot.glob("instance/*.parquet")]


def full_audit(cell, log):
    if not any(line[:2]==["done", "instance_usage"] and cell in line[2:]
               for line in map(str.split, log.read_text().splitlines())):
        raise ValueError(f"no instance_usage completion marker for cell {cell}")
    dest = RESULTS/f"extraction-audit-{cell}"
    if dest.exists():
        raise FileExistsError(dest)
    candidates = RESULTS/"funnel-local"/cell/"candidates.parquet"
    # Keep the snapshot only once its audit is ready for atomic publication.
    with TemporaryDirectory(dir=SCRATCH, prefix=f"audit-{cell}-") as tmp, TemporaryDirectory(
            dir=RESULTS, prefix=".audit-") as stage:
        work = Path(tmp)
        audit = Path(stage)/"audit"
        out = work/"snapshot"
        rows = manifest_rows(cell)
        inventory(work, cell, rows)
        shards = sorted((DATA/"processed"/cell/"instance_usage").glob("*.parquet"))
        extract.partition_inputs(work, cell, candidates, shards)
        extract.reduce(work, out, cell)
        extract.finish(work, out, audit, cell, shards, candidates, "complete")
        check_saved_exposure(cell, work, audit, candidates)
        if manifest_rows(cell) != rows:
            raise ValueError("cell input manifest changed during extraction")
        with (audit/"input-manifest.tsv").open("w") as f:
            csv.writer(f, delimiter="\t", lineterminator="\n").writerows(rows)
        counts = {}
        for kind in ("collection", "instance"):
            path = out/("collection.parquet" if kind=="collection" else "instance/*.parquet")
            counts[kind] = int(execute(f"SELECT sum(num_rows) FROM parquet_file_metadata({quote(path)})",
                                       ":memory:", work, cell))
        counts["usage"] = read(audit/"snapshot.json")["counts"]["source_rows"]
        saved = SCRATCH/f"{work.name}-snapshot"
        writejson(audit/"passed.json", dict(cell=cell, snapshot=saved.name, counts=counts,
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
    audit = RESULTS/f"extraction-audit-{cell}"
    passed = read(audit/"passed.json")
    path = SCRATCH/passed["snapshot"]
    if directory is not None and path.resolve()!=directory.resolve():
        raise ValueError(f"snapshot differs from passed audit for {cell}")
    if (passed["cell"] != cell or read(path/"snapshot.json")["status"] != "complete"
        or passed["extraction_sha256"] != extraction_sources()
        or digest(RESULTS/"funnel-local"/cell/"candidates.parquet") != read(path/"snapshot.json")["candidates_sha256"]
        or passed["evidence"] != hashes(audit, (p for p in audit.iterdir() if p.name!="passed.json"))
        or passed["files"] != hashes(path, replay_files(path))):
        raise ValueError(f"extraction audit hashes differ for {cell}")
    return path, passed["counts"]


def pilot(cell):
    from run import main as replay_main
    if cell!="a":
        raise ValueError("the pilot requires cell a")
    dest = RESULTS/"pilot-a"
    if dest.exists():
        raise FileExistsError(dest)
    snapshot = SCRATCH/read(RESULTS/"extraction-audit-a/passed.json")["snapshot"]
    with TemporaryDirectory(dir=RESULTS, prefix=".pilot-") as tmp:
        out = Path(tmp)/"pilot"
        replay_main(["--local-extraction", str(snapshot), "--out", str(out)])
        writejson(out/"dispersion.json", dispersion(out/"ledger.ndjson"))
        (out/"precision.md").write_text(projection(read(out/"dispersion.json"), RESULTS/"funnel-local"))
        writejson(out/"pilot-input.json", {"audit_sha256": digest(RESULTS/"extraction-audit-a/passed.json")})
        out.rename(dest)
    return dest


def source_manifest_prefix(length=None):
    # fetch.sh appends one TSV row per completed shard, including later cells.
    with (DATA/"manifest.tsv").open("rb") as f:
        contents = f.read() if length is None else f.read(length)
    end = contents.rfind(b"\n") + 1
    return dict(bytes=end, sha256=sha256(contents[:end]).hexdigest())


def freeze_inputs(export_manifest=None, export_files=None):
    plan = PLAN.read_text()
    register = plan.split("## 2. Protocol register\n",1)[1].split("\n## 3.",1)[0].strip()
    cohort = plan.split("## 3. Google extraction and audit gate\n",1)[1].split("\n## 4.",1)[0].strip()
    pilot_dir = RESULTS/"pilot-a"
    audit = RESULTS/"extraction-audit-a"
    if read(pilot_dir/"pilot-input.json")["audit_sha256"] != digest(audit/"passed.json"):
        raise ValueError("pilot and full audit differ")
    sql = {str(p.relative_to(EXPERIMENT)): p.read_text() for p in (EXPERIMENT/"sql").rglob("*.sql")}
    scripts = [p for p in EXPERIMENT.glob("*.py") if not p.name.startswith("test_")]
    scripts.extend((EXPERIMENT/"sql").rglob("*.py"))
    if (pilot_dir/"precision.md").read_text()!=projection(read(pilot_dir/"dispersion.json"), RESULTS/"funnel-local"):
        raise ValueError("pilot precision table differs from dispersion and funnel counts")
    with (audit/"input-manifest.tsv").open() as f:
        if list(csv.reader(f, delimiter="\t")) != manifest_rows("a"):
            raise ValueError("pilot source manifest changed")
    evidence = [pilot_dir/n for n in ("summary.json","dispersion.json","precision.md","pilot-input.json")]
    evidence += [RESULTS/"funnel-local"/c/"funnel.csv" for c in "defgh"]
    evidence += [RESULTS/"funnel-local"/c/"candidates.parquet" for c in ZONES]
    evidence += [audit/"passed.json", audit/"input-manifest.tsv"]
    return dict(register=register, cohort=cohort, plan_sha256=digest(PLAN), assignment=ASSIGNMENT,
                extraction_sql=sql, analysis_sha256=hashes(EXPERIMENT,scripts),
                evidence_sha256=hashes(RESULTS,evidence), input_manifest_sha256=digest(audit/"input-manifest.tsv"),
                export_shards_sha256=[digest(path) for path in export_files or []],
                export_manifest_sha256=digest(export_manifest) if export_manifest else None,
                revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=EXPERIMENT,text=True).strip())


def checksum(record):
    return sha256(json.dumps(record,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def freeze(export_manifest, export_files):
    dest = RESULTS/"protocol-freeze.json"
    if dest.exists():
        raise FileExistsError(dest)
    if bool(export_manifest) != bool(export_files):
        raise ValueError("tagged export freeze requires both --manifest and --input")
    record = freeze_inputs(export_manifest, export_files)
    record["downloader_manifest"] = source_manifest_prefix()
    record.update(frozen_utc=datetime.now(timezone.utc).isoformat(),
                  dirty=bool(subprocess.check_output(["git","status","--porcelain"],cwd=EXPERIMENT)))
    with TemporaryDirectory(dir=RESULTS) as tmp:
        staged = Path(tmp)/"record"
        writejson(staged, dict(record=record, sha256=checksum(record)))
        os.link(staged, dest)  # Atomic no-replace even for simultaneous freezes.
    return dest


def verify_freeze(export_manifest=None, export_files=None):
    path = RESULTS/"protocol-freeze.json"
    if not path.is_file():
        raise ValueError("confirmation requires a protocol freeze")
    envelope = read(path)
    record = envelope["record"]
    if checksum(record)!=envelope["sha256"]:
        raise ValueError("protocol freeze record hash differs")
    manifest = record["downloader_manifest"]
    if source_manifest_prefix(manifest["bytes"]) != manifest:
        raise ValueError("frozen downloader manifest prefix changed")
    for key,value in freeze_inputs(export_manifest, export_files).items():
        if record.get(key)!=value:
            raise ValueError(f"protocol freeze mismatch: {key}")
    return envelope["sha256"]


def confirm():
    from run import main as replay_main
    verify_freeze()
    paths = [SCRATCH/read(RESULTS/f"extraction-audit-{c}/passed.json")["snapshot"] for c in "bcdefgh"]
    dest = RESULTS/"confirmation"
    if dest.exists():
        raise FileExistsError(dest)
    with TemporaryDirectory(dir=RESULTS,prefix=".confirm-") as tmp:
        out = Path(tmp)/"confirmation"
        replay_main(["--phase","confirm","--local-extraction",*map(str,paths),"--out",str(out)])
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
    lock.add_argument("--input", type=Path, nargs="+", help="tagged b–h export shards in replay order")
    lock.add_argument("--manifest",type=Path, help="pin the counts manifest for a tagged export confirmation")
    commands.add_parser("confirm")
    args = parser.parse_args(argv)
    if args.command=="full-audit":
        print(full_audit(args.cell,args.completion_log))
    elif args.command=="pilot":
        print(pilot(args.cell))
    elif args.command=="precision":
        print(projection(read(RESULTS/"pilot-a/dispersion.json"), RESULTS/"funnel-local"), end="")
    elif args.command=="freeze":
        print(freeze(args.manifest, args.input))
    else:
        print(confirm())


if __name__ == "__main__":
    main()
