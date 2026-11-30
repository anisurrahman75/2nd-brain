"""Project checksum-verified source shards and verify their published provenance."""
import argparse
import base64
import csv
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
PROJECTION = """start_time,end_time,collection_id,instance_index,machine_id,alloc_collection_id,
alloc_instance_index,collection_type,average_usage.cpus AS avg_cpu,maximum_usage.cpus AS max_cpu,
random_sample_usage.cpus AS sample_cpu,sample_rate"""


def digest(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def run(sql):
    cli = os.getenv("DUCKDB", HERE.parents[2]/".state/bin/duckdb")
    return subprocess.check_output([cli,"-batch","-bail","-list","-noheader","-c",sql],text=True).strip()


def listing(path, cell, table):
    with path.open() as f:
        rows = [r for r in csv.reader(f, delimiter="\t") if r[:2]==[cell, table]]
    result = {r[2]:r for r in rows}
    if len(rows)!=len(result) or any(Path(n).name!=n or not n.endswith(".parquet.gz") for n in result):
        raise ValueError(f"invalid shard inventory in {path}")
    return result


def process(a):
    base = a.data/"processed"/a.cell
    inventory = base/"source-inventory.tsv"
    expected = listing(a.inventory,a.cell,"instance_usage")
    if not expected:
        raise ValueError("empty independent source listing")
    if inventory.exists() and inventory.read_bytes()!=a.inventory.read_bytes():
        raise ValueError("source inventory changed")
    legacy = listing(a.data/"manifest.tsv",a.cell,"instance_usage") if (a.data/"manifest.tsv").exists() else {}
    if not legacy.keys() <= expected.keys():
        raise ValueError("unexpected legacy manifest row")
    context = dict(candidates=digest(a.candidates).hexdigest(), projection=PROJECTION,
                   scripts={p:digest(HERE/p).hexdigest() for p in
                            ("fetch_usage.sh","usage_provenance.py","verify_provenance","fetch.sh","droplist.sh")},
                   inventory=digest(a.inventory).hexdigest())
    prior_copy = base/"usage-original-candidates.parquet"
    if prior_copy.exists():
        if a.old_candidates and digest(a.old_candidates).digest()!=digest(prior_copy).digest():
            raise ValueError("original candidate digest differs")
        a.old_candidates = prior_copy
    old_digest = digest(a.old_candidates).hexdigest() if a.old_candidates else None
    receipts = hashlib.sha256()
    names = set()
    for name, source in sorted(expected.items()):
        if len(source)!=5:
            raise ValueError("expected cell, table, shard, MD5 and source bytes")
        filename = name.removesuffix(".gz")
        names.add(filename)
        old = legacy.get(name)
        target = base/("instance_usage_extra" if a.old_candidates else "instance_usage")/filename
        population = base/"usage_population"/filename
        original = base/"instance_usage"/filename
        side = target.with_suffix(".json")
        if old and (not a.old_candidates or old[:5]!=source or not original.is_file()):
            raise ValueError(f"legacy shard requires its source and original candidates: {name}")
        info = dict(context,source=source,legacy_manifest=old, old_candidates=old_digest,
                    legacy_sha256=digest(original).hexdigest() if old else None)
        if side.exists():
            saved = json.loads(side.read_text())
            if saved != dict(info, output=digest(target).hexdigest(), population=digest(population).hexdigest()):
                raise ValueError(f"shard provenance differs: {name}")
            receipts.update(side.read_bytes())
            continue
        if a.command=="verify":
            raise ValueError(f"missing provenance: {name}")
        target.parent.mkdir(parents=True,exist_ok=True)
        population.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            tmp = Path(tmp)
            raw = tmp/"raw"
            bucket = a.bucket or f"https://storage.googleapis.com/clusterdata_2019_{a.cell}"
            if "://" in bucket:
                with urlopen(bucket.rstrip("/")+"/"+name) as src, raw.open("wb") as dst:
                    shutil.copyfileobj(src,dst)
            else:
                shutil.copyfile(Path(bucket)/name,raw)
            if raw.stat().st_size!=int(source[4]) or base64.b64encode(digest(raw,"md5").digest()).decode()!=source[3]:
                raise ValueError(f"source checksum differs: {name}")
            setup = f"CREATE VIEW projected AS SELECT {PROJECTION} FROM read_parquet({quote(raw)});"
            includes = f"collection_id IN (SELECT collection_id FROM {quote(a.candidates)})"
            where = includes
            if old:
                prior = f"collection_id IN (SELECT collection_id FROM {quote(a.old_candidates)})"
                # Reproduce the legacy multiset independently, including duplicates.
                check = f"""CREATE VIEW wanted AS SELECT * FROM projected WHERE {prior};
                    CREATE VIEW previous AS FROM {quote(original)};
                    SELECT (SELECT count(*) FROM previous)={int(old[5])}
                      AND NOT EXISTS (FROM wanted EXCEPT ALL FROM previous)
                      AND NOT EXISTS (FROM previous EXCEPT ALL FROM wanted);"""
                if run(setup+check)!="true":
                    raise ValueError(f"legacy projection differs: {name}")
                where += f" AND NOT ({prior})"
            run(setup+f"""COPY (SELECT * FROM projected WHERE {where}) TO {quote(tmp/'output')} (FORMAT parquet, COMPRESSION zstd);
                COPY (WITH windows AS (
                        SELECT *, {includes} AS candidate, greatest(start_time,600000000) AS lo,
                               end_time AS hi FROM projected
                        WHERE start_time IS NOT NULL AND end_time<9223372036854775807
                    ), pieces AS (
                        SELECT *, least(hi,600000000+(day+1)*86400000000)
                                  -greatest(lo,600000000+day*86400000000) AS duration
                        FROM windows, LATERAL range((lo-600000000)//86400000000,
                                                   (hi-1-600000000)//86400000000+1) d(day)
                        WHERE hi>lo)
                    SELECT day,collection_type,candidate,collection_id%2<>0 AS odd_id,
                        CASE WHEN alloc_collection_id=0 THEN 'top_level'
                             WHEN alloc_collection_id IS NULL THEN 'unknown' ELSE 'child' END AS allocation,
                        sum(duration)::DECIMAL(38,0) observed_us,
                        (sum(duration) FILTER (WHERE isfinite(avg_cpu) AND avg_cpu>=0))::DECIMAL(38,0) measured_cpu_us,
                        sum(avg_cpu::DOUBLE*duration) FILTER (WHERE isfinite(avg_cpu) AND avg_cpu>=0) cpu_us
                    FROM pieces GROUP BY ALL)
                    TO {quote(tmp/'population')} (FORMAT parquet);""")
            record = dict(info,output=digest(tmp/"output").hexdigest(),population=digest(tmp/"population").hexdigest())
            (tmp/"side").write_text(json.dumps(record,sort_keys=True)+"\n")
            (tmp/"output").replace(target)
            (tmp/"population").replace(population)
            (tmp/"side").replace(side)
            receipts.update(side.read_bytes())
    for table in ("instance_usage","instance_usage_extra","usage_population"):
        actual = {p.name for p in (base/table).glob("*.parquet")}
        wanted = {n.removesuffix(".gz") for n in legacy} if a.old_candidates and table=="instance_usage" else names
        if table=="instance_usage_extra" and not a.old_candidates:
            wanted = set()
        if actual!=wanted:
            raise ValueError(f"unexpected inventory: {table}")
    if a.old_candidates and not prior_copy.exists() and a.command=="fetch":
        with tempfile.NamedTemporaryFile(dir=base, delete=False) as f, a.old_candidates.open("rb") as src:
            shutil.copyfileobj(src,f)
        Path(f.name).replace(prior_copy)
    if a.command=="fetch" and not inventory.exists():
        with tempfile.NamedTemporaryFile(dir=base,delete=False) as f:
            f.write(a.inventory.read_bytes())
        Path(f.name).replace(inventory)

    return receipts.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command",choices=("fetch","verify"))
    parser.add_argument("cell",choices=list("abcdefgh"))
    parser.add_argument("candidates",type=Path)
    parser.add_argument("inventory",type=Path)
    parser.add_argument("--old-candidates",type=Path)
    parser.add_argument("--data",type=Path,default=HERE)
    parser.add_argument("--bucket")
    a = parser.parse_args()
    base = a.data/"processed"/a.cell
    # Readers and concurrent writers see one publication at a time.
    if a.command=="fetch":
        base.mkdir(parents=True,exist_ok=True)
    fd = os.open(base,os.O_RDONLY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX if a.command=="fetch" else fcntl.LOCK_SH)
        if a.command=="fetch":
            with tempfile.TemporaryDirectory(dir=base) as tmp:
                # All shard queries use the same candidate bytes, even if a new funnel publishes mid-run.
                if a.old_candidates:
                    old = Path(tmp)/"old.parquet"
                    shutil.copyfile(a.old_candidates,old)
                    a.old_candidates = old
                inventory = Path(tmp)/"inventory.tsv"
                shutil.copyfile(a.inventory,inventory)
                a.inventory = inventory
                source = a.candidates
                a.candidates = Path(tmp)/"candidates.parquet"
                shutil.copyfile(source,a.candidates)
                process(a)
                if digest(source).digest()!=digest(a.candidates).digest():
                    raise ValueError("candidate list changed during download")
        else:
            print(process(a))
    finally:
        os.close(fd)
    if a.command=="fetch":
        print("done instance_usage",a.cell)


if __name__=="__main__":
    main()
