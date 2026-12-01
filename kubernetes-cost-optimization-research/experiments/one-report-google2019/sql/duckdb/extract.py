"""Extract one frozen snapshot of local candidate usage and its event histories."""
import argparse
import csv
import hashlib
from decimal import Decimal
import json
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from tempfile import TemporaryDirectory

if __package__:
    from .run import DATA, EXPERIMENT, ROOT, ZONES, execute, quote, sql_file, shards_for, require_recovery, candidate_binding, check_event_shards
else:
    from run import DATA, EXPERIMENT, ROOT, ZONES, execute, quote, sql_file, shards_for, require_recovery, candidate_binding, check_event_shards
import sys
sys.path.insert(0, str(EXPERIMENT))
from resources import PROFILE  # noqa: E402  (the replayed resource; see resources.py)


def manifest_rows(cell):
    with (DATA/"manifest.tsv").open() as f:
        return sorted(row for row in csv.reader(f, delimiter="\t")
                      if row[:1] == [cell] and row[1] in
                      ("collection_events", "instance_events", "instance_events_recovered", "instance_usage"))


def inventory(work, cell, rows):
    base = DATA/"processed"/cell
    with (base/"source-inventory.tsv").open() as f:
        listing = list(csv.reader(f,delimiter="\t"))
    tables = ["collection_events","instance_events"]
    if (base/"recovered_collections.parquet").exists() or (base/"instance_events_recovered").exists():
        tables.append("instance_events_recovered")
    for table in tables:
        source_table = table.removesuffix("_recovered")
        expected = sorted(r for r in listing if r[:2]==[cell,source_table])
        observed = sorted([cell,source_table,*r[2:5]] for r in rows if r[1]==table)
        if expected!=observed:
            raise ValueError(f"incomplete source listing for {table}")
        check_event_shards(base,cell,table,[r for r in rows if r[1]==table],work)


def verify_provenance(cell):
    base = DATA/"processed"/cell
    candidates = EXPERIMENT/"results/funnel-local"/cell/"candidates.parquet"
    if json.loads(candidates.with_name("candidate-binding.json").read_text())!=candidate_binding(cell,candidates):
        raise ValueError("candidate funnel provenance differs")
    receipt = json.loads(subprocess.check_output([DATA/"verify_provenance",cell,candidates,
                        base/"source-inventory.tsv","--data",DATA,"--json"],text=True))
    return receipt["sha256"], [base/"instance_usage"/name for name in receipt["shards"]]


def partition_inputs(work, cell, candidates, shards, sensitivities=False):
    def run(sql):
        return execute(sql, ":memory:", work, cell)

    files = ",\n".join(map(quote, shards))
    event_stop = int(run(f"""SELECT greatest(day_start(28)+300000000,max(end_time))
        FROM read_parquet([{files}]) WHERE collection_type=0 AND alloc_collection_id=0
        AND start_time>=origin_us() AND start_time<day_start(28)+300000000
        AND end_time<9223372036854775807;"""))
    # Bound simultaneous parquet writers and keep complete histories in one bucket.
    for table, paths, columns, predicate in (
        ("events", shards_for(DATA/"processed"/cell, "instance_events"),
         "collection_id,instance_index,time,type,machine_id,missing_type,"
         f"{PROFILE.request_column} AS request_cpus,alloc_collection_id"
         + (f",time < {event_stop} AS replay_event" if sensitivities else ""),
         "time >= 0" if sensitivities else f"time >= 0 AND time < {event_stop}"),
        ("usage", shards,
         f"collection_id,instance_index,start_time,end_time,machine_id,{PROFILE.usage_expression} AS cpu,sample_rate"
         + (",assigned_memory,page_cache_memory" if sensitivities else ""),
         "alloc_collection_id=0 AND start_time>=origin_us() AND start_time<day_start(28)+300000000"),
    ):
        for i in range(0, len(paths), 48):
            files = ",\n".join(map(quote, paths[i:i+48]))
            dest = work / table / str(i)
            dest.mkdir(parents=True, exist_ok=True)
            run(f"""COPY (SELECT {columns},hash(collection_id,instance_index)%64 bucket
                    FROM read_parquet([{files}]) src SEMI JOIN read_parquet({quote(candidates)}) ids
                    USING (collection_id) WHERE collection_type=0 AND {predicate})
                    TO {quote(dest)} (FORMAT parquet, PARTITION_BY(bucket), ROW_GROUP_SIZE 16384);""")
            if i % 480 == 0:
                print(f"{cell} {table}: batch at shard {i}/{len(paths)}", flush=True)


def reduce_bucket(work, out, cell, bucket, sensitivities=False):
    sql = []
    for table, view, schema in (
        ("events", "part", "collection_id BIGINT,instance_index BIGINT,time BIGINT,type INT,"
         "machine_id BIGINT,missing_type INT,request_cpus DOUBLE,alloc_collection_id BIGINT"),
        ("usage", "usage", "collection_id BIGINT,instance_index BIGINT,start_time BIGINT,"
         "end_time BIGINT,machine_id BIGINT,cpu DOUBLE,sample_rate DOUBLE"),
    ):
        pattern = f"{table}/*/bucket={bucket}/*.parquet"
        if sensitivities and table == "events":
            view = "source_events"
            schema += ",replay_event BOOLEAN"
        if any(work.glob(pattern)):
            sql.append(f"CREATE TEMP VIEW {view} AS FROM read_parquet({quote(work / pattern)});")
        else:
            if sensitivities and table == "usage":
                schema += ",assigned_memory DOUBLE,page_cache_memory DOUBLE"
            sql.append(f"CREATE TEMP TABLE {view} ({schema});")
    if sensitivities:
        sql.append("CREATE TEMP VIEW part AS FROM source_events WHERE replay_event;")
    # End the final state after all source windows; day-28 coverage is clipped separately.
    sql.append("""CREATE OR REPLACE TEMP MACRO segment_stop() AS
               greatest(day_start(28)+600000000,getvariable('max_end'));
               SET VARIABLE max_end=(SELECT max(end_time) FROM usage);""")
    cohort = sql_file("extract_cohort.sql")
    cache_field = ""
    if sensitivities:
        # Bind cache to the original measurement before looking at later
        # overlap or placement. Conflicting duplicate observations are missing.
        cohort = cohort.replace("/* optional memory aggregate */", """,
            CASE WHEN count(page_cache_memory)=count(*) AND min(page_cache_memory)=max(page_cache_memory)
                 THEN min(page_cache_memory) END AS page_cache_memory""")
        cache_field = ",page_cache_memory"
    sql.extend([sql_file("segments.sql"),cohort])
    audit = sql_file("extraction_audit.sql")
    for table, token in (("counts", "__COUNTS__"), ("days", "__DAYS__")):
        audit = audit.replace(quote(token), quote(work / table / f"{bucket}.parquet"))
    sql.append(audit)
    # Emit state transitions in the tagged replay vocabulary. A negative CPU
    # explicitly clears the reader's carried request. A child tick closes placement.
    for table, query in (
        ("instance", """SELECT collection_id,instance_index,time,
            CASE WHEN NOT top_level THEN 0 WHEN active=1 THEN 3 ELSE 0 END AS type,
            CASE WHEN active=1 THEN coalesce(nullif(machine,0),-1) END AS machine_id,
            CASE WHEN possible_top AND active=-1 THEN 1 END AS missing_type,
            CASE WHEN top_level THEN coalesce(effective_cpu,-1) ELSE -1 END AS request_cpu
            FROM segments"""),
        ("usage", f"""SELECT collection_id,instance_index,machine_id,start_time,end_time,cpu,sample_rate,copies{cache_field},
            CASE WHEN split_us>0 AND top_level AND effective_cpu>=0 THEN effective_cpu END AS request_cpu,
            zero_us,unknown_us,disposition,
            (disposition='wrong_duration' AND end_time-start_time BETWEEN 1 AND 299999999
             AND placed AND cpu>=0 AND isfinite(cpu)) AS shorter_valid FROM checked WHERE end_time IS NOT NULL"""),
        ("pieces", """SELECT w.collection_id,w.instance_index,w.machine_id,w.start_time,w.end_time,w.cpu,
            w.sample_rate,p.day,p.piece_start,p.piece_end,p.weight_us,p.request_cpu,w.disposition
            FROM pieces p JOIN checked w USING(collection_id,instance_index,window_id)"""),
    ):
        sql.append(f"COPY ({query}) TO {quote(out / table / f'{bucket}.parquet')} (FORMAT parquet);")
    if sensitivities:
        # Replay keeps its original event cutoff. Link to the full event stream
        # separately so a later terminal can identify the original episode.
        sql += ["DROP TABLE segments; CREATE OR REPLACE TEMP VIEW part AS FROM source_events;",
                sql_file("segments.sql")]
        sidecars = sql_file("memory_windows.sql")
        for token, folder in (("__WINDOWS__", "memory-windows"), ("__EPISODES__", "episodes")):
            sidecars = sidecars.replace(quote(token), quote(out/folder/f"{bucket}.parquet"))
        sql.append(sidecars)
    execute("\n".join(sql), ":memory:", work, cell)


def reduce(work, out, cell, sensitivities=False):
    if sensitivities:
        for name in ("memory-windows","episodes"):
            (out/name).mkdir(parents=True)
    for path in (out / "usage", out / "pieces", out / "instance", work / "counts", work / "days"):
        path.mkdir(parents=True, exist_ok=True)
    buckets = {int(path.name.split("=")[1]) for table in ("usage","events")
               for path in (work/table).glob("*/bucket=*")}
    for bucket in sorted(buckets):
        reduce_bucket(work, out, cell, bucket, sensitivities)
        if bucket % 8 == 0:
            print(f"{cell} reduced bucket {bucket+1}/64", flush=True)
    execute(f"""COPY (SELECT collection_id,time,"user",collection_logical_name,parent_collection_id,
                vertical_scaling,alloc_collection_id FROM read_parquet(getvariable('collections'))
                WHERE collection_type=0 AND time<day_start(28))
                TO {quote(out / 'collection.parquet')} (FORMAT parquet);""", ":memory:", work, cell)


def finish(work, out, audit, cell, shards, candidates, status):
    def run(sql):
        return execute(sql, ":memory:", work, cell)

    audit.mkdir(parents=True, exist_ok=True)
    for name, group, metrics in (
        ("counts", "disposition", "unique_windows source_rows replay_rows duplicate_rows unique_us split_us conservation_errors "
         "positive_duration_windows asof_event_hits known_at_start any_unknown_windows any_zero_windows unknown_us zero_us"),
        ("days", "day", "running_us observed_us cpu_hours coverage_errors"),
    ):
        sums = ",".join("sum(cpu_hours) AS cpu_hours" if col=="cpu_hours"
                        else f"sum({col}::DECIMAL(38,0)) AS {col}" for col in metrics.split())
        run(f"""COPY (SELECT {group},{sums} FROM read_parquet({quote(work/name/'*.parquet')})
                   GROUP BY 1 ORDER BY 1) TO {quote(audit/(name+'.csv'))} (HEADER,FORMAT csv);""")
    def totals(name):
        with (audit / name).open() as f:
            rows = list(csv.DictReader(f))
        return {col:sum(int(Decimal(r[col] or "0")) for r in rows) for col in rows[0]
                if col not in ('day','disposition','cpu_hours')} if rows else {}

    counts, days = totals("counts.csv"), totals("days.csv")
    if days.get("coverage_errors",0):
        raise ValueError("instance-day coverage exceeds 100%; inspect days.csv")
    if counts.get("conservation_errors",0):
        raise ValueError("duration reconciliation failed; inspect counts.csv and days.csv")
    def ratio(a,b):
        return a/b if b else None

    files = ",\n".join(map(quote, shards))
    row_counts = dict(csv.reader(run(f"""COPY (SELECT file_name,num_rows
        FROM parquet_file_metadata([{files}])) TO '/dev/stdout' (FORMAT csv);""").splitlines()))
    digest = hashlib.sha256()
    with (audit / "usage-shards.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["shard","bytes","sha256","rows"])
        for path in shards:
            with path.open("rb") as src:
                h = hashlib.sha256()
                for chunk in iter(lambda:src.read(1024*1024), b""):
                    h.update(chunk)
            rows = row_counts[str(path)]
            writer.writerow([path.parent.name+"/"+path.name,path.stat().st_size,h.hexdigest(),rows])
            digest.update((path.parent.name+"/"+path.name+":"+h.hexdigest()+"\n").encode())
    sources = hashlib.sha256()
    for name in ("extract.py","segments.sql","extract_cohort.sql","extraction_audit.sql","clock.sql","run.py","window_audit.sql"):
        sources.update(sql_file(name).encode())
    sources.update((EXPERIMENT/"resources.py").read_bytes())
    integrals = work / "integrals"
    integrals.mkdir(exist_ok=True)
    for path in sorted((out/"pieces").glob("*.parquet")):
        run(f"SET VARIABLE pieces={quote(path)};"
            f"COPY ({sql_file('window_audit.sql')}) TO {quote(integrals/path.name)} (FORMAT parquet);")
    run(f"""COPY (SELECT sum(tasks_with_zero_request) tasks_with_zero_request,
            sum(accepted_windows) accepted_windows,sum(partition_errors) partition_errors,
            sum(source_cpu_hours) source_cpu_hours,sum(piece_cpu_hours) piece_cpu_hours,
            sum(cpu_integral_errors) cpu_integral_errors FROM read_parquet({quote(integrals/'*.parquet')}))
            TO {quote(audit/'integrals.csv')} (HEADER,FORMAT csv);""")
    with (audit/"integrals.csv").open() as f:
        integral = next(csv.DictReader(f))
    if Decimal(integral["partition_errors"] or "0") or Decimal(integral["cpu_integral_errors"] or "0"):
        raise ValueError("window integral reconciliation failed")
    run(f"""COPY (SELECT CASE WHEN collection_type IS DISTINCT FROM 0 THEN 'other_collection_type'
                    WHEN alloc_collection_id IS DISTINCT FROM 0 THEN 'child_or_unknown_alloc'
                    WHEN start_time IS NULL OR start_time<origin_us() OR start_time>=day_start(28)+300000000
                    THEN 'outside_start_range' WHEN ids.collection_id IS NULL THEN 'outside_candidates'
                    ELSE 'retained' END AS disposition,count(*) AS source_rows
                FROM read_parquet([{files}]) src LEFT JOIN
                    (SELECT DISTINCT collection_id FROM read_parquet({quote(candidates)})) ids USING(collection_id)
                GROUP BY 1 ORDER BY 1) TO {quote(audit/'population.csv')} (HEADER,FORMAT csv);""")
    with (audit/"population.csv").open() as f:
        retained = sum(int(r["source_rows"]) for r in csv.DictReader(f) if r["disposition"]=="retained")
    if retained != counts.get("source_rows",0):
        raise ValueError("unexplained expansion or loss: retained source rows differ from extracted rows")
    tables = {"instance_usage":shards[0]}
    for table in ("collection_events","instance_events"):
        tables[table] = next((DATA/"processed"/cell/table).glob("*.parquet"))
    with (audit/"schema.txt").open("w") as f:
        for table,path in tables.items():
            print(table,run(f"DESCRIBE SELECT * FROM read_parquet({quote(path)});"),sep="\n",file=f)
    event_manifest = hashlib.sha256()
    manifest = DATA/"manifest.tsv"
    if manifest.exists():
        with manifest.open() as f:
            for line in f:
                if line.startswith((f"{cell}\tinstance_events\t",f"{cell}\tcollection_events\t",f"{cell}\tinstance_events_recovered\t")):
                    event_manifest.update(line.encode())
    n = counts.get("positive_duration_windows",0)
    metadata = dict(status=status, resource=PROFILE.name, audit_utc=datetime.now(timezone.utc).isoformat(),
        event_manifest_sha256=event_manifest.hexdigest() if manifest.exists() else None, cell=cell, zone=ZONES[cell], duckdb=run("SELECT version();"),
        origin_us=600000000, local_origin=run(f"SELECT local_clock(origin_us(),{quote(ZONES[cell])});"),
        day_hours=24, usage_shards=len(shards), usage_sha256=digest.hexdigest(),
        candidates_sha256=hashlib.sha256(candidates.read_bytes()).hexdigest(), extraction_sha256=sources.hexdigest(),
        memory_limit="12GB", threads=6, counts=counts, exposure=days,
        asof_event_hit_share=ratio(counts.get("asof_event_hits",0),n),
        known_request_at_start_share=ratio(counts.get("known_at_start",0),n),
        any_unknown_request_window_share=ratio(counts.get("any_unknown_windows",0),n),
        observed_proxy_share=ratio(days.get("observed_us",0),days.get("running_us",0)))
    if (out/"memory-windows").is_dir():
        metadata["usage_has_page_cache"] = True
    for directory in [audit,out]:
        (directory / "snapshot.json").write_text(json.dumps(metadata,indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cell", choices=ZONES)
    parser.add_argument("--out", type=Path, required=True, help="new extraction directory under .state")
    parser.add_argument("--audit", type=Path, required=True, help="new audit directory")
    parser.add_argument("--completion-log", type=Path, help="require the downloader's done marker for a complete extraction")
    a = parser.parse_args()
    scratch = (ROOT / ".state").resolve()
    out = a.out.resolve()
    audit = a.audit.resolve()
    if scratch not in out.parents or out.exists() or audit.exists():
        parser.error("use a fresh extraction directory under .state and a fresh audit directory")
    require_recovery(DATA,a.cell,scratch/"gcd2019-recover.log")
    status = "partial"
    if a.completion_log:
        done = [line.split() for line in a.completion_log.read_text().splitlines()]
        if not any(row[:2]==["done","instance_usage"] and a.cell in row[2:] for row in done):
            parser.error("no instance_usage completion marker for this cell")
        status = "complete"
    shards = shards_for(DATA/"processed"/a.cell, "instance_usage")
    if not shards:
        parser.error("no finished usage shards")
    candidates = EXPERIMENT / "results/funnel-local" / a.cell / PROFILE.name / "candidates.parquet"
    out.mkdir(parents=True)
    with TemporaryDirectory(dir=scratch,prefix="extract-") as tmp:
        work = Path(tmp)
        if status=="complete":
            _, shards = verify_provenance(a.cell)
            inventory(work,a.cell,manifest_rows(a.cell))
        partition_inputs(work,a.cell,candidates,shards)
        reduce(work,out,a.cell)
        finish(work,out,audit,a.cell,shards,candidates,status)


if __name__ == "__main__":
    main()
