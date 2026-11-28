import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sql.duckdb import extract, run as funnel
from test_duckdb_funnel import CLI, EXPERIMENT


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class ExtractionTest(unittest.TestCase):
    def test_first_event_inside_window_is_not_backfilled(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            query = """
                CREATE TABLE part AS SELECT 1 AS collection_id,idx AS instance_index,
                     origin_us()+delta AS time,3 AS type,42 AS machine_id,cpu AS request_cpus,
                     NULL::INT AS missing_type,0 AS alloc_collection_id
                     FROM (VALUES (3,100,0),(3,300,8),(4,0,9)) v(idx,delta,cpu);
                CREATE TABLE usage AS SELECT 1 AS collection_id,3 AS instance_index,
                    origin_us() AS start_time,origin_us()+300 AS end_time,42 AS machine_id,
                    1 AS cpu,1 AS sample_rate;
            """
            rows = funnel.execute(query+funnel.sql_file("segments.sql")+funnel.sql_file("extract_cohort.sql")+
                                  "SELECT weight_us,request_cpu FROM pieces ORDER BY piece_start;",
                                  ":memory:",work,"a")
            self.assertEqual(rows.splitlines(),["100|NULL","200|0.0"])

    def test_snapshot_to_replay(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            data = work / "processed/a"
            for table in ("instance_events","collection_events","instance_usage"):
                (data/table).mkdir(parents=True)
            usage = data/"instance_usage/u.parquet"
            candidates = work/"candidates.parquet"
            # The key exceeds the exact integer range of binary64.
            ident = 9007199254740993
            t = 600000000 + 86400000000 - 150000000
            sql = f"""
            COPY (SELECT {ident} AS collection_id) TO '{candidates}';
            COPY (SELECT {ident} AS collection_id,0 AS collection_type,0 AS time,'u' AS "user",
                'n' AS collection_logical_name,0 AS parent_collection_id,1 AS vertical_scaling,
                0 AS alloc_collection_id) TO '{data}/collection_events/c.parquet';
            COPY (SELECT {ident} AS collection_id,0 AS collection_type,0 AS instance_index,*
                FROM (VALUES ({t},0,5,2,NULL,0),({t}+50000000,9,5,0,NULL,0),
                  ({t}+100000000,10,5,4,3,0),({t}+200000000,10,5,8,NULL,0),
                  ({t}+300000000,0,5,NULL,NULL,0),({t}+300000001,3,5,NULL,NULL,0))
                  v(time,type,machine_id,request_cpus,missing_type,alloc_collection_id))
                  TO '{data}/instance_events/e.parquet';
            COPY (SELECT {ident} AS collection_id,0 AS collection_type,0 AS instance_index,5 AS machine_id,
                   .25 AS avg_cpu,1 AS sample_rate,* FROM (VALUES
                  ({t}-300000000,{t},0),({t},{t}+300000000,0),({t},{t}+300000000,0),
                  ({t}+300000000,{t}+600000000,0),({t}+7,{t}+9,42),
                  ({t}+610000000,{t}+710000000,0),({t}+620000000,{t}+720000000,0),
                  ({t}+800000000,{t}+1100000000,0))
                  v(start_time,end_time,alloc_collection_id)) TO '{usage}';
            """
            out = work/"out"
            audit = work/"audit"
            with patch.object(extract,"DATA",work), patch.object(funnel,"DATA",work):
                funnel.execute(sql,":memory:",work,"a")
                (usage.parent/"unfinished.parquet.part").write_bytes(b"incomplete")
                shards = sorted(usage.parent.glob("*.parquet"))
                extract.partition_inputs(work,"a",candidates,shards)
                extract.reduce(work,out,"a")
                extract.finish(work,out,audit,"a",shards,candidates,"partial")
            query = f"""SELECT day,piece_start-{t} AS offset_us,weight_us,request_cpu
                FROM read_parquet('{out}/pieces/*.parquet') WHERE start_time={t} ORDER BY piece_start"""
            result = subprocess.check_output([CLI,"-csv","-c",query],text=True)
            self.assertEqual([(int(r["day"]),int(r["offset_us"]),int(r["weight_us"]),r["request_cpu"])
                              for r in csv.DictReader(result.splitlines())],
                             [(0,0,50000000,"2.0"),(0,50000000,50000000,"0.0"),
                              (0,100000000,50000000,"NULL"),(1,150000000,50000000,"NULL"),
                              (1,200000000,100000000,"8.0")])
            counts = json.loads((audit/"snapshot.json").read_text())["counts"]
            self.assertEqual(counts["duplicate_rows"],1)
            self.assertEqual(counts["any_unknown_windows"],6)
            self.assertEqual(counts["known_at_start"],1)
            self.assertEqual(counts["conservation_errors"],0)
            with (audit/"counts.csv").open() as f:
                by_reason = {r["disposition"]:int(r["unique_windows"]) for r in csv.DictReader(f)}
            self.assertEqual(by_reason["overlap"],2)
            self.assertEqual(by_reason["accepted"],1)
            record = subprocess.check_output([CLI,"-csv","-c",f"""
                SELECT request_cpu,zero_us::BIGINT AS zero_us,unknown_us::BIGINT AS unknown_us
                FROM read_parquet('{out}/usage/*.parquet') WHERE start_time={t};"""],text=True)
            self.assertEqual(next(csv.DictReader(record.splitlines())),
                             dict(request_cpu="2.0",zero_us="50000000",unknown_us="100000000"))
            smoke = work/"smoke"
            args = [sys.executable,"-B",str(EXPERIMENT/"run.py"),"--local-extraction",str(out),"--out",str(smoke)]
            blocked = subprocess.run(args,capture_output=True,text=True)
            self.assertIn("partial snapshots require --input-smoke",blocked.stderr)
            subprocess.run(args+["--input-smoke","--smoke-collection",str(ident)],check=True)
            self.assertEqual([p.name for p in smoke.iterdir()],["input-smoke.json"])
            report = json.loads((smoke/"input-smoke.json").read_text())
            self.assertEqual(report["observed_us"],300000000)
            self.assertEqual(report["rows"],dict(collection=1,instance=6,usage=7))
