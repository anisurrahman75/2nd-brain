"""Stream one DuckDB extraction in the tagged row format used by Spool."""
import json
import os
from pathlib import Path
import subprocess


def local_rows(directory, cell, scratch, collection=None):
    def quote(s):
        return "'" + str(s).replace("'", "''") + "'"

    projection = {
        "collection": "time,user,collection_logical_name,parent_collection_id,vertical_scaling,alloc_collection_id",
        "instance": "instance_index,machine_id,time,type,missing_type,request_cpu",
        "usage": "instance_index,machine_id,start_time,end_time,cpu,sample_rate,request_cpu,zero_us,unknown_us",
    }
    cli = os.getenv("DUCKDB", Path(__file__).resolve().parents[2] / ".state/bin/duckdb")
    for kind, fields in projection.items():
        path = directory / ("collection.parquet" if kind=="collection" else f"{kind}/*.parquet")
        predicate = "" if collection is None else f"WHERE collection_id={int(collection)}"
        copies = ",copies" if kind=="usage" else ""
        fields = ",".join(f'"{col}"' for col in fields.split(","))
        sql = f"""SET threads=6; SET memory_limit='12GB'; SET temp_directory={quote(scratch/'spill')};
            COPY (SELECT collection_id,{fields}{copies}
                  FROM read_parquet({quote(path)}) {predicate}) TO '/dev/stdout' (FORMAT json);"""
        with subprocess.Popen([cli,"-batch","-bail","-c",sql],stdout=subprocess.PIPE,text=True) as proc:
            try:
                for line in proc.stdout:
                    row = json.loads(line, parse_float=str)
                    copies = row.pop("copies",1)
                    tagged = dict(cell=cell,kind=kind,collection_id=row.pop("collection_id"),payload=row)
                    for _ in range(copies):
                        yield tagged
            finally:
                proc.stdout.close()
            if proc.wait():
                raise RuntimeError(f"failed to read {kind} extraction")
