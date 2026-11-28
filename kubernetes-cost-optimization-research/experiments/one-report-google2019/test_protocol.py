"""Exercise production entry points in a disposable synthetic project."""
import csv
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from precision import dispersion, projection
from test_duckdb_funnel import CLI, EXPERIMENT
from trace import time_at


class PrecisionTest(unittest.TestCase):
    def test_paired_ratio_influence_and_equal_cell_weights(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root/"ledger"
            with ledger.open("w") as f:
                for ident, r in enumerate((1, 3)):
                    p = dict(r=r, count=2, hits=1, v=0, time=1, changes=2)
                    e = dict(p, r=1, changes=ident*2)
                    print(json.dumps(dict(cell="a", id=ident, audit=dict(prior_exposure=ident+1),
                                          issue=time_at(3), disposition="closed",
                                          issued_scores=dict(E=e,P=p))),file=f)
            pilot = dispersion(ledger)
            cap = pilot["endpoints"]["Capacity reduction"]
            self.assertAlmostEqual(pilot["endpoints"]["Additional changes"]["sd"], math.sqrt(2))
            self.assertIsNone(pilot["trimmed_endpoints"]["Capacity reduction"]["sd"])
            self.assertAlmostEqual(cap["point"], .5)
            self.assertAlmostEqual(cap["sd"], math.sqrt(2)/4)
            for i,c in enumerate("defgh",1):
                (root/c).mkdir()
                (root/c/"funnel.csv").write_text(f"cell,stage,count\n{c},proxy_eligible_days7_28,{10*i}\n")
            text = projection(pilot,root)
            from statistics import NormalDist
            z = NormalDist().inv_cdf
            mde = (z(.975)+z(.8))*cap["sd"]*math.sqrt(sum(1/(10*i) for i in range(1,6)))/5
            self.assertIn(f"{100*mde:.5g} pp",text)


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class ProtocolTest(unittest.TestCase):
    def test_workflow(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"project"
            exp = root/"experiments"/EXPERIMENT.name
            shutil.copytree(EXPERIMENT,exp,ignore=shutil.ignore_patterns("results","__pycache__"))
            plan = Path("research/design/paper-algorithm-plan.md")
            (root/plan.parent).mkdir(parents=True)
            shutil.copy(EXPERIMENT.parents[1]/plan,root/plan)
            results = exp/"results"
            state = root/".state"
            state.mkdir()
            data = root/"data/google-clusterdata-2019/v3"
            data.mkdir(parents=True)
            git = subprocess.check_output(["git","rev-parse","--absolute-git-dir"],cwd=EXPERIMENT,text=True).strip()
            env = dict(os.environ,DUCKDB=str(CLI),GIT_DIR=git,
                       GIT_WORK_TREE=subprocess.check_output(["git","rev-parse","--show-toplevel"],
                                                            cwd=EXPERIMENT,text=True).strip())
            def cmd(*args, error=None):
                result = subprocess.run([sys.executable,"-B","protocol.py",*args],cwd=exp,env=env,
                                        capture_output=True,text=True)
                if error:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn(error,result.stderr)
                else:
                    self.assertEqual(result.returncode,0,result.stderr)
                return result.stdout

            manifest = []
            for cell in "abcdefgh":
                base = data/"processed"/cell
                funnel = results/"funnel-local"/cell
                funnel.mkdir(parents=True)
                (funnel/"funnel.csv").write_text(f"cell,stage,count\n{cell},proxy_eligible_days7_28,3\n")
                # Three sparse recurrent jobs, observed for five minutes each day.
                queries = {"collection_events": """SELECT i collection_id, 0 collection_type, 0 AS time,
                    'u' AS "user", i::VARCHAR collection_logical_name,0 parent_collection_id,
                    1 vertical_scaling,0 alloc_collection_id FROM range(1,4) t(i)""",
                    "instance_usage": """SELECT *, 0 instance_index, 0 collection_type, 0 alloc_collection_id,
                    1 machine_id, .25+i*.01 avg_cpu, 1 sample_rate, start_time+300000000 end_time
                    FROM starts""",
                    "instance_events": """SELECT collection_id,0 instance_index,0 collection_type,
                    0 alloc_collection_id, 1 machine_id, NULL::INT missing_type,.5 request_cpus,
                    start_time+k*300000000 AS time, 3+k AS type FROM starts CROSS JOIN range(2) t(k)"""}
                sql = [f"COPY (SELECT i collection_id FROM range(1,4) t(i)) TO '{funnel}/candidates.parquet'",
                       """CREATE TABLE starts AS SELECT i,i collection_id,600000000+d*86400000000 start_time
                          FROM range(1,4) t(i), range(29) u(d)"""]
                for table,query in queries.items():
                    (base/table).mkdir(parents=True)
                    sql.append(f"COPY ({query}) TO '{base}/{table}/s.parquet'")
                    count = {"collection_events":3,"instance_events":174,"instance_usage":87}[table]
                    manifest.append([cell,table,"s.parquet.gz","fixture",1,count])
                subprocess.run([CLI,"-batch","-bail"],input=";\n".join(sql)+";",text=True,
                               check=True,cwd=root,stdout=subprocess.DEVNULL)
            with (data/"manifest.tsv").open("w") as f:
                csv.writer(f,delimiter="\t").writerows(manifest)
            log = state/"gcd2019-usage.log"
            log.write_text("done instance_usage b\n")
            cmd("full-audit","a",error="no instance_usage completion")
            cmd("pilot","a",error="passed.json")
            cmd("pilot","d",error="invalid choice")
            cmd("freeze",error="pilot-input.json")
            cmd("confirm",error="requires a protocol freeze")
            log.write_text("done instance_usage a b c d e f g h\n")
            sql_path = exp/"sql/duckdb/extraction_audit.sql"
            original = sql_path.read_text()
            # Introduce actual join duplication and an understated coverage denominator.
            sql_path.write_text(original.replace("-- Every source window",
                "INSERT INTO checked SELECT * FROM checked;\n-- Every source window"))
            cmd("full-audit","a",error="unexplained many-to-many")
            self.assertFalse((results/"extraction-audit-a").exists())
            sql_path.write_text(original.replace(" AS proxy_us", "*0 AS proxy_us"))
            cmd("full-audit","a",error="coverage exceeds 100%")
            sql_path.write_text(original)
            db = state/"funnel-local/a-resume/state.db"
            db.parent.mkdir(parents=True)
            subprocess.run([CLI,str(db),"-c","CREATE TABLE exposure AS SELECT i collection_id,w,"
                            "2100000000::BIGINT running_us FROM range(1,4) t(i),range(4) r(w)"],
                           check=True,stdout=subprocess.DEVNULL)
            for cell in "abcdefgh":
                cmd("full-audit",cell)
            with (results/"extraction-audit-a/proxy-check.csv").open() as f:
                self.assertEqual([row["difference_us"] for row in csv.DictReader(f)],["0"]*4)
            audit = results/"extraction-audit-a"
            snapshot = state/json.loads((audit/"passed.json").read_text())["snapshot"]
            (snapshot/"usage/extra.parquet").touch()
            cmd("pilot",error="audit hashes differ")
            (snapshot/"usage/extra.parquet").unlink()
            cmd("pilot")
            pilot = results/"pilot-a"
            self.assertEqual(cmd("precision"),(pilot/"precision.md").read_text())
            self.assertEqual(json.loads((pilot/"dispersion.json").read_text())["collections"],2)
            cmd("freeze")
            record = (results/"protocol-freeze.json").read_bytes()
            cmd("freeze",error="FileExistsError")
            self.assertEqual(record,(results/"protocol-freeze.json").read_bytes())
            for path,marker in [(root/plan, "plan_sha256"), (exp/"sql/duckdb/clock.sql", "extraction_sql"),
                                (data/"manifest.tsv","manifest prefix")]:
                before = path.read_bytes()
                path.write_bytes(before.replace(b"fixture", b"changed", 1) if path.suffix==".tsv"
                                 else before+b"\n")
                cmd("confirm",error=marker)
                self.assertFalse((results/"confirmation").exists())
                path.write_bytes(before)
            (results/"protocol-freeze.json").write_bytes(record.replace(b'"dirty":', b'"altered":'))
            cmd("confirm",error="record hash differs")
            (results/"protocol-freeze.json").write_bytes(record)
            with (data/"manifest.tsv").open("a") as f:
                f.write("h\tmachine_events\tnew-shard.gz\tfixture\t1\t1\n")
            cmd("confirm")
            summary = json.loads((results/"confirmation/summary.json").read_text())
            self.assertEqual(summary["development"],dict(b=3,c=3))
            self.assertEqual(set(summary["comparisons"]["P"]["totals"]),set("defgh"))
            with (exp/"policies.py").open("a") as f:
                f.write("\n# fixture drift\n")
            cmd("confirm",error="analysis_sha256")
