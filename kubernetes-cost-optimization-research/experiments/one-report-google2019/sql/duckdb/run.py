"""Offline, sequential DuckDB funnel. Invoke from any directory."""
import argparse
import csv
import hashlib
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


def execute(sql, db, work, cell):
    base = DATA / "processed" / cell
    header = f"""
    SET memory_limit='12GB';
    SET threads=6;
    SET preserve_insertion_order=false;
    SET temp_directory={quote(work / 'spill')};
    SET VARIABLE instances={quote(base / 'instance_events/*.parquet')};
    SET VARIABLE collections={quote(base / 'collection_events/*.parquet')};
    SET VARIABLE cell={quote(cell)};
    """
    return subprocess.run([os.getenv("DUCKDB", ROOT / ".state/bin/duckdb"), "-batch",
                           "-bail", "-noheader", "-list", db],
                          input=header + sql_file("clock.sql") + sql,
                          text=True, stdout=subprocess.PIPE, check=True).stdout.strip()


def partition(cell, work, run):
    # Close all Parquet writers between batches. A single cell can have
    # thousands of shards and v1.2.2 retains writer buffers outside its limit.
    shards = sorted((DATA / "processed" / cell / "instance_events").glob("*.parquet"))
    for i in range(0, len(shards), 48):
        files = ",".join(map(quote, shards[i:i+48]))
        directory = work / "parts" / str(i)
        directory.mkdir(parents=True)
        run(f"SET VARIABLE instances=[{files}];\n"
            + sql_file("partition.sql").replace("'__BUCKETS__'", quote(directory)))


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
    sources = hashlib.sha256()
    for source in sorted([*HERE.glob("*.sql"), HERE / "run.py"]):
        sources.update(source.read_bytes())
    manifest = hashlib.sha256()
    with (DATA / "manifest.tsv").open() as f:
        rows = sorted(line for line in f if line.split("\t")[:2] in
                      ([cell, "collection_events"], [cell, "instance_events"]))
    manifest.update("".join(rows).encode())
    (out / "provenance.txt").write_text(f"cell={cell}\nzone={ZONES[cell]}\nlocal_origin={local}\n"
        f"duckdb={run('SELECT version();')}\nsource_sha256={sources.hexdigest()}\n"
        f"sorted_source_manifest_rows_sha256={manifest.hexdigest()}\n")
    funnel.replace(out / funnel.name)
    candidates.replace(out / candidates.name)
    print(f"{cell} complete, {n} download candidates", flush=True)


def process(cell, work, out):
    print(f"{cell} partitioning instance histories", flush=True)
    partition(cell, work, lambda sql: execute(sql, work / "state.db", work, cell))
    reduce_parts(cell, work, out)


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
        except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
            failed.append(cell)
            print(f"{cell} failed: {exc}", file=sys.stderr, flush=True)
    if failed:
        raise SystemExit("Failed cells: " + ", ".join(failed))


if __name__ == "__main__":
    main()
