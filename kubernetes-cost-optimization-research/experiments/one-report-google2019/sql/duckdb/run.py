"""Offline, sequential DuckDB funnel. Invoke from any directory."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parents[1]
ROOT = EXPERIMENT.parents[1]
DATA = ROOT / "data/google-clusterdata-2019/v3"
ZONES = dict(zip("abcdefgh", ["America/New_York", "America/Chicago", "America/New_York",
                              "America/New_York", "Europe/Helsinki", "America/Chicago",
                              "Asia/Singapore", "Europe/Brussels"]))


def sql_file(name):
    return (HERE / name).read_text()


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def shards_for(base, table):
    if table == "instance_usage":
        if any((base/"instance_usage_extra").glob("*.parquet")):
            raise ValueError("obsolete usage supplement present")
        return sorted((base/table).glob("*.parquet"))
    supplement = "_recovered"
    return sorted(p for suffix in ("", supplement)
                  for p in (base/(table + suffix)).glob("*.parquet"))


def check_event_shards(base, cell, table, rows, work):
    expected = {r[2].removesuffix(".gz"): int(r[5]) for r in rows}
    files = sorted((base/table).glob("*.parquet"))
    if not expected or len(rows)!=len(expected) or expected.keys()!={p.name for p in files}:
        raise ValueError(f"incomplete or duplicate manifest entries for {cell}/{table}")
    sql = f"""COPY (SELECT file_name,num_rows FROM parquet_file_metadata(
        {quote(base/table/'*.parquet')})) TO '/dev/stdout' (FORMAT csv, HEADER false)"""
    actual = {Path(p).name:int(n) for p,n in csv.reader(execute(sql,":memory:",work,cell).splitlines())}
    if actual!=expected:
        raise ValueError(f"{cell}/{table} shard inventory differs from downloader manifest")


def require_recovery(data, cell, log):
    base = data/"processed"/cell
    if (base/"short_collections.v1.parquet").exists() or (base/"recovered_collections.parquet").exists() or (base/"instance_events_recovered").exists():
        last = log.read_text().rstrip().rsplit("\n",1)[-1] if log.is_file() else ""
        if not last.endswith("recover exit=0"):
            raise ValueError(f"event recovery incomplete for {cell}")
        with (data/"manifest.tsv").open() as f:
            rows = [r for r in csv.reader(f,delimiter="\t") if r[:1]==[cell]]
        original = [r for r in rows if r[1]=="instance_events"]
        recovered = [r for r in rows if r[1]=="instance_events_recovered"]
        if not original or sorted(r[2:5] for r in original)!=sorted(r[2:5] for r in recovered):
            raise ValueError(f"incomplete recovery inventory for {cell}")
        for table, entries in (("instance_events",original),("instance_events_recovered",recovered)):
            check_event_shards(base,cell,table,entries,log.parent)


def execute(sql, db, work, cell):
    base = DATA / "processed" / cell
    patterns = [base/"instance_events/*.parquet"]
    if next((base/"instance_events_recovered").glob("*.parquet"),None):
        patterns.append(base/"instance_events_recovered/*.parquet")
    header = f"""
    SET memory_limit='12GB';
    SET threads=6;
    SET preserve_insertion_order=false;
    SET temp_directory={quote(work / 'spill')};
    SET VARIABLE instances=[{",".join(map(quote,patterns))}];
    SET VARIABLE collections={quote(base / 'collection_events/*.parquet')};
    SET VARIABLE cell={quote(cell)};
    """
    return subprocess.run([os.getenv("DUCKDB", ROOT / ".state/bin/duckdb"), "-batch",
                           "-bail", "-noheader", "-list", db],
                          input=header + sql_file("clock.sql") + sql,
                          text=True, stdout=subprocess.PIPE, check=True).stdout.strip()


def partition(cell, work, run, request_column):
    # Close all Parquet writers between batches. A single cell can have
    # thousands of shards and v1.2.2 retains writer buffers outside its limit.
    shards = shards_for(DATA/"processed"/cell, "instance_events")
    for i in range(0, len(shards), 48):
        files = ",".join(map(quote, shards[i:i+48]))
        directory = work / "parts" / str(i)
        directory.mkdir(parents=True)
        run(f"SET VARIABLE instances=[{files}];\n"
            + sql_file("partition.sql").replace("__REQUEST_COLUMN__",request_column).replace("'__BUCKETS__'", quote(directory)))


def reduce_parts(cell, work, out):
    db = work / "state.db"
    parts = work / "parts"
    def run(sql):
        return execute(sql, db, work, cell)

    run(sql_file("setup.sql"))
    for bucket in range(64):
        shards = sorted(parts.rglob(f"bucket={bucket}/*.parquet"))
        if not shards:
            continue
        print(f"{cell} bucket {bucket+1}/64", flush=True)
        files = ",".join(map(quote, shards))
        run(f"CREATE TEMP VIEW part AS FROM read_parquet([{files}]);\n"
            + sql_file("segments.sql") + sql_file("bucket.sql"))
        for shard in shards:
            shard.unlink()
    print(f"{cell} linking families", flush=True)
    run(sql_file("families.sql"))
    finish_cell(cell, work, out, run)


def file_sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def funnel_inputs(cell):
    sources = hashlib.sha256()
    for source in sorted(HERE/name for name in ("run.py","clock.sql","partition.sql","setup.sql","segments.sql",
                                                "bucket.sql","families.sql","improve.sql","results.sql")):
        sources.update(source.read_bytes())
    manifest = hashlib.sha256()
    with (DATA / "manifest.tsv").open() as f:
        rows = sorted(line for line in f if line.split("\t")[:2] in
                      ([cell, "collection_events"], [cell, "instance_events"], [cell,"instance_events_recovered"]))
    manifest.update("".join(rows).encode())
    base = DATA/"processed"/cell
    filters = {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
               for p in (base/name for name in ("short_collections.parquet","short_collections.v1.parquet",
                                                  "recovered_collections.parquet")) if p.exists()}
    events = {str(p.relative_to(base)): file_sha256(p)
              for table in ("collection_events","instance_events","instance_events_recovered")
              for p in sorted((base/table).glob("*.parquet"))}
    preprocessing = {name:file_sha256(DATA/name) for name in ("fetch.sh","droplist.sh")}
    return dict(cell=cell,event_shards=events,preprocessing=preprocessing,
                sources=sources.hexdigest(),event_manifest=manifest.hexdigest(),filters=filters)


def candidate_binding(cell,candidates):
    directory = candidates.parent
    outputs = {str(p.relative_to(directory)): file_sha256(p)
               for resource in ("cpu","memory")
               for name in ("candidates.parquet","candidate-exposure.csv","funnel.csv")
               for p in [directory/resource/name]}
    return dict(**funnel_inputs(cell),outputs=outputs,candidates=file_sha256(candidates))


def finish_cell(cell, work, out, run):
    # Each productive iteration crosses at least one new edge along a
    # shortest path. |V| iterations suffice, including the final empty round.
    for _ in range(int(run("SELECT count(*) FROM families;")) + 1):
        if run(sql_file("improve.sql")) == "0":
            break
    else:
        raise RuntimeError("family labels failed to converge")
    out.mkdir(exist_ok=True, parents=True)
    funnel = work / "funnel.csv"
    candidates = work / "candidates.parquet"
    run(sql_file("results.sql").replace("'__FUNNEL__'", quote(funnel))
        .replace("'__CANDIDATES__'", quote(candidates)))
    n = int(run(f"SELECT count(DISTINCT collection_id) FROM read_parquet({quote(candidates)});"))
    with funnel.open() as f:
        expected = next(row for row in csv.DictReader(f) if row["stage"]=="proxy_download_candidates")
    if n != float(expected["count"]):
        raise RuntimeError("candidate count mismatch")
    local = run(f"SELECT local_clock(origin_us(),{quote(ZONES[cell])});")
    exposure = work/"candidate-exposure.csv"
    run(f"""COPY (WITH totals AS (
        SELECT w,sum(running_us) us FROM exposure SEMI JOIN read_parquet({quote(candidates)}) USING(collection_id) GROUP BY w
        ) SELECT weeks.w,coalesce(us,0) us FROM weeks LEFT JOIN totals USING(w) ORDER BY w)
        TO {quote(exposure)} (FORMAT csv,HEADER);""")
    for source in (exposure, funnel, candidates):
        source.replace(out/source.name)
    (out/"provenance.txt").write_text(f"cell={cell}\nlocal_origin={local}\n")


def process(cell, work, out):
    require_recovery(DATA,cell,ROOT/".state/gcd2019-recover.log")
    print(f"{cell} partitioning instance histories", flush=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        inputs = funnel_inputs(cell)
        stage = Path(tmp)/"generation"
        for resource in ("cpu","memory"):
            scratch = work/resource
            scratch.mkdir()
            request_column = {"cpu":"request_cpus","memory":"request_memory"}[resource]
            partition(cell,scratch,lambda sql: execute(sql,scratch/"state.db",scratch,cell),request_column)
            reduce_parts(cell,scratch,stage/resource)
        paths = [stage/r/"candidates.parquet" for r in ("cpu","memory")]
        union = stage/"candidates.parquet"
        execute(f"COPY (SELECT DISTINCT collection_id FROM read_parquet([{','.join(map(quote,paths))}]) "
                f"ORDER BY collection_id) TO {quote(union)}",":memory:",work,cell)
        binding = candidate_binding(cell,union)
        if any(binding[k]!=v for k,v in inputs.items()):
            raise ValueError("funnel inputs changed during generation")
        (stage/"candidate-binding.json").write_text(json.dumps(binding,sort_keys=True))
        stage.rename(out)  # Publish only a complete generation, to a fresh destination.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cells", nargs="*", default=list(ZONES))
    cells = parser.parse_args().cells
    scratch = ROOT / ".state/funnel-local"
    scratch.mkdir(parents=True, exist_ok=True)
    for cell in cells:
        if cell not in ZONES:
            parser.error(f"unknown cell {cell}")
    failed = []
    for cell in cells:
        try:
            with tempfile.TemporaryDirectory(dir=scratch, prefix=f"{cell}-") as directory:
                process(cell, Path(directory), EXPERIMENT / "results/funnel-local" / cell)
        except (OSError, subprocess.CalledProcessError, RuntimeError, ValueError) as exc:
            failed.append(cell)
            print(f"{cell} failed: {exc}", file=sys.stderr, flush=True)
    if failed:
        raise SystemExit("Failed cells: " + ", ".join(failed))


if __name__ == "__main__":
    main()
