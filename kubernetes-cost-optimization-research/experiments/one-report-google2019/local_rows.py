"""Stream one DuckDB extraction in the tagged row format used by Spool."""
import json
import os
from pathlib import Path
import subprocess

from sql.duckdb.run import quote


def duckdb_settings(scratch):
    threads = int(os.environ.get("ONE_REPORT_DUCKDB_THREADS", 6))
    if threads < 1:
        raise ValueError("ONE_REPORT_DUCKDB_THREADS must be positive")
    memory = quote(os.environ.get("ONE_REPORT_DUCKDB_MEMORY", "12GB"))
    return f"SET threads={threads}; SET memory_limit={memory}; SET temp_directory={quote(scratch/'spill')};"


def local_rows(directory, cell, scratch, collection=None, cache_windows=False, even_only=False, audited_counts=None):
    projection = {
        "collection": "time,user,collection_logical_name,parent_collection_id,vertical_scaling,alloc_collection_id",
        "instance": "instance_index,machine_id,time,type,missing_type,request_cpu",
        "usage": "instance_index,machine_id,start_time,end_time,cpu,sample_rate,request_cpu,zero_us,unknown_us",
    }
    metadata = json.loads((directory/"snapshot.json").read_text())
    legacy_partial = metadata["status"]=="partial" and "replay_rows" not in metadata["counts"]
    if not legacy_partial:
        projection["usage"] += ",disposition,shorter_valid"
    cli = os.getenv("DUCKDB", Path(__file__).resolve().parents[2] / ".state/bin/duckdb")
    for kind, fields in projection.items():
        path = directory / ("collection.parquet" if kind=="collection" else f"{kind}/*.parquet")
        predicate = "" if collection is None else f"WHERE collection_id={int(collection)}"
        if kind=="usage" and legacy_partial:
            predicate += (" AND " if predicate else "WHERE ") + "end_time IS NOT NULL"
        copies = ",copies" if kind=="usage" else ""
        fields = ",".join(f'"{col}"' for col in fields.split(","))
        source = f"read_parquet({quote(path)})"
        if cache_windows and kind == "usage" and metadata.get("usage_has_page_cache"):
            fields += ",page_cache_memory,true AS cache_linked"
        elif cache_windows and kind == "usage":
            matcher = "collection_id,instance_index,machine_id,start_time,end_time"
            sidecar = quote(directory/"memory-windows/*.parquet")
            source = f"""(SELECT u.*, w.page_cache_memory, w.peak IS NOT NULL AS cache_linked
                         FROM {source} u LEFT JOIN read_parquet({sidecar}) w
                         USING ({matcher}))"""
            fields += ",page_cache_memory,cache_linked"
        expected = None
        if even_only:
            # Count expanded copies in the audited whole source and independently
            # count the selected partition before exporting its payload columns.
            multiplicity = "copies" if kind=="usage" else "1"
            count_sql = f"""{duckdb_settings(scratch)} SELECT coalesce(sum({multiplicity}),0),
                coalesce(sum({multiplicity}) FILTER (WHERE collection_id%2=0),0)
                FROM read_parquet({quote(path)})"""
            total,expected = map(int,subprocess.check_output(
                [cli,"-batch","-bail","-noheader","-list",":memory:","-c",count_sql],text=True).strip().split("|"))
            if total!=audited_counts[kind]:
                raise ValueError(f"audited source count differs for {cell}/{kind}")
            predicate += (" AND " if predicate else "WHERE ") + "collection_id%2=0"
        loaded = 0
        sql = f"""{duckdb_settings(scratch)}
            COPY (SELECT collection_id,{fields}{copies}
                  FROM {source} {predicate}) TO '/dev/stdout' (FORMAT json);"""
        with subprocess.Popen([cli,"-batch","-bail","-c",sql],stdout=subprocess.PIPE,text=True) as proc:
            try:
                for line in proc.stdout:
                    row = json.loads(line, parse_float=str)
                    copies = row.pop("copies",1)
                    loaded += copies
                    tagged = dict(cell=cell,kind=kind,collection_id=row.pop("collection_id"),payload=row)
                    for _ in range(copies):
                        yield tagged
            finally:
                proc.stdout.close()
            if proc.wait():
                raise RuntimeError(f"failed to read {kind} extraction")
        if expected is not None and loaded!=expected:
            raise ValueError(f"partition count differs for {cell}/{kind}")
