"""Exercise production entry points in a disposable synthetic project."""
import base64
import hashlib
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
                    p = dict(r=r, count=2, hits=1, v=1.13, time=1, changes=2)
                    e = dict(p, r=1, v=1.243, changes=ident*2)
                    print(json.dumps(dict(cell="a", id=ident, audit=dict(prior_exposure=ident+1),
                                          issue=time_at(3), disposition="closed",
                                          issued_scores=dict(E=e,P=p))),file=f)
            pilot = dispersion(ledger)
            self.assertEqual(pilot["endpoints"]["Volume (E − 1.10 P) / observed time"]["point"],0)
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
            shutil.copy(EXPERIMENT.parents[1]/plan.with_name("memory-extension.md"),root/plan.parent)
            results = exp/"results"
            state = root/".state"
            state.mkdir()
            data = root/"data/google-clusterdata-2019/v3"
            data.mkdir(parents=True)
            git = subprocess.check_output(["git","rev-parse","--absolute-git-dir"],cwd=EXPERIMENT,text=True).strip()
            env = dict(os.environ,DUCKDB=str(CLI),GIT_DIR=git,
                       GIT_WORK_TREE=subprocess.check_output(["git","rev-parse","--show-toplevel"],
                                                            cwd=EXPERIMENT,text=True).strip())
            def cmd(*args, error=None, resource="cpu"):
                result = subprocess.run([sys.executable,"-B","protocol.py",*args],cwd=exp,env=dict(env,ONE_REPORT_RESOURCE=resource),
                                        capture_output=True,text=True)
                if error:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn(error,result.stderr)
                else:
                    self.assertEqual(result.returncode,0,result.stderr)
                return result.stdout

            for script in ("fetch_usage.sh","usage_provenance.py","verify_provenance","fetch.sh","droplist.sh"):
                shutil.copy(EXPERIMENT.parents[1]/"data/google-clusterdata-2019/v3"/script,data/script)
            manifest = []
            listings = {}
            for cell in "abcdefgh":
                base = data/"processed"/cell
                funnel = results/"funnel-local"/cell
                funnel.mkdir(parents=True)
                (funnel/"candidate-exposure.csv").write_text("w,us\n"+"".join(f"{w},6300000000\n" for w in range(4)))
                (funnel/"funnel.csv").write_text(f"cell,stage,count\n{cell},proxy_eligible_days7_28,3\n")
                # Three sparse recurrent jobs, observed for five minutes each day.
                queries = {"collection_events": """SELECT i collection_id, 0 collection_type, 0 AS time,
                    'u' AS "user", i::VARCHAR collection_logical_name,0 parent_collection_id,
                    1 vertical_scaling,0 alloc_collection_id FROM range(1,4) t(i)""",
                    "instance_usage": """SELECT *, 0 instance_index, 0 collection_type, 0 alloc_collection_id,
                    1 machine_id, .25+i*.01 avg_cpu, 1 sample_rate, start_time+300000000 end_time
                    FROM starts""",
                    "instance_events": """SELECT collection_id,0 instance_index,0 collection_type,
                    0 alloc_collection_id, 1 machine_id, NULL::INT missing_type,.5 request_cpus,.4 request_memory,
                    start_time+k*300000000 AS time, CASE WHEN k=1 AND collection_id=1 THEN 5 ELSE 3+k END AS type FROM starts CROSS JOIN range(2) t(k)"""}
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
                raw = base/"s.parquet.gz"
                projected = base/"instance_usage/s.parquet"
                subprocess.run([CLI,"-c",f"""COPY (SELECT * EXCLUDE(avg_cpu),
                    0 alloc_instance_index,{{'cpus':avg_cpu,'memory':avg_cpu/2}} average_usage,
                    {{'cpus':avg_cpu,'memory':avg_cpu*2}} maximum_usage,
                    {{'cpus':avg_cpu,'memory':NULL::DOUBLE}} random_sample_usage,
                    CASE WHEN collection_id=2 THEN 1 ELSE avg_cpu END assigned_memory,
                    CASE WHEN start_time=600000000+28*86400000000 THEN NULL ELSE .05 END page_cache_memory FROM '{projected}'
                    UNION ALL BY NAME SELECT 8 collection_id,0 collection_type,0 alloc_collection_id,
                       1815000000000::BIGINT start_time,1815300000000::BIGINT end_time,
                       {{'cpus':9.0,'memory':1.0}} average_usage) TO '{raw}' (FORMAT parquet)"""],check=True)
                projected.unlink()
                listing = [r[:5] for r in manifest if r[0]==cell and r[1]!="instance_usage"]
                md5 = base64.b64encode(hashlib.md5(raw.read_bytes()).digest()).decode()
                listing.append([cell,"instance_usage",raw.name,md5,raw.stat().st_size])
                listings[cell] = base/"expected.tsv"
                with listings[cell].open("w") as stream:
                    csv.writer(stream,delimiter="\t").writerows(listing)
            manifest = [r for r in manifest if r[1]!="instance_usage"]
            with (data/"manifest.tsv").open("w") as f:
                csv.writer(f,delimiter="\t").writerows(manifest)
            for cell,path in listings.items():
                folder = results/"funnel-local"/cell
                for resource in ("cpu","memory"):
                    (folder/resource).mkdir()
                    for name in ("funnel.csv","candidate-exposure.csv","candidates.parquet"):
                        shutil.copy(folder/name,folder/resource/name)
                subprocess.run([sys.executable,"-B","-c",
                    "import json,sys;from sql.duckdb.run import candidate_binding,EXPERIMENT;"
                    "c=sys.argv[1];p=EXPERIMENT/'results/funnel-local'/c/'candidates.parquet';"
                    "p.with_name('candidate-binding.json').write_text(json.dumps(candidate_binding(c,p)))",cell],
                    cwd=exp,env=env,check=True)
                subprocess.run([data/"fetch_usage.sh",cell,results/"funnel-local"/cell/"candidates.parquet",
                                path,"--bucket",path.parent],check=True,env=env)
            log = state/"gcd2019-usage.log"
            log.write_text("done instance_usage b\n")
            cmd("full-audit","a",error="no instance_usage completion")
            cmd("pilot","a",error="passed.json")
            cmd("pilot","d",error="invalid choice")
            cmd("freeze","--manifest","tagged.json","--input","tagged.rows",error="audited local")
            cmd("freeze",error="pilot-input.json")
            cmd("confirm",error="requires a protocol freeze")
            log.write_text("done instance_usage a b c d e f g h\n")
            sql_path = exp/"sql/duckdb/extraction_audit.sql"
            original = sql_path.read_text()
            # Introduce actual join duplication and an understated coverage denominator.
            sql_path.write_text(original.replace("-- Every source window",
                "INSERT INTO checked SELECT * FROM checked;\n-- Every source window"))
            cmd("full-audit","a",error="unexplained many-to-many")
            self.assertFalse((results/"cpu"/"extraction-audit-a").exists())
            sql_path.write_text(original.replace(" AS proxy_us", "*0 AS proxy_us"))
            cmd("full-audit","a",error="coverage exceeds 100%")
            sql_path.write_text(original)
            # A done marker with missing projection or missing receipt cannot certify the cell.
            event = data/"processed/a/instance_events/s.parquet"
            event.rename(event.with_suffix(".part"))
            cmd("full-audit","a",error="candidate funnel provenance differs")
            event.with_suffix(".part").rename(event)
            original_event = event.read_bytes()
            event.write_bytes(original_event+b"same manifest")
            cmd("full-audit","a",error="candidate funnel provenance differs")
            event.write_bytes(original_event)
            ledger = data/"manifest.tsv"
            before = ledger.read_bytes()
            ledger.write_bytes(b"".join(line for line in before.splitlines(keepends=True)
                                        if not line.startswith(b"a\tinstance_events\t")))
            cmd("full-audit","a",error="candidate funnel provenance differs")
            ledger.write_bytes(before)
            preprocessor = data/"droplist.sh"
            original_script = preprocessor.read_bytes()
            preprocessor.write_bytes(original_script+b"\n")
            cmd("full-audit","a",error="candidate funnel provenance differs")
            preprocessor.write_bytes(original_script)
            for cell in "abcdefgh":
                cmd("full-audit",cell)
            with (results/"cpu"/"extraction-audit-a/proxy-check.csv").open() as f:
                self.assertEqual([row["difference_us"] for row in csv.DictReader(f)],["0"]*4)
            snapshots = [state/json.loads((results/"cpu"/f"extraction-audit-{c}/passed.json").read_text())["snapshot"]
                         for c in "bcdefgh"]
            subprocess.run([sys.executable,"-B","run.py","--phase","confirm","--diagnostics-only",
                            "--local-extraction",*snapshots,"--out",state/"diag"],cwd=exp,env=env,check=True)
            self.assertEqual([p.name for p in (state/"diag").iterdir()],["diagnostics.json"])
            diag = json.loads((state/"diag/diagnostics.json").read_text())["d"]
            self.assertLess(diag["paired_cpu_share"],diag["candidate_paired_cpu_share"])
            self.assertAlmostEqual(diag["raw_population_cpu_hours"]-diag["total_cpu_hours"],9/12)
            audit = results/"cpu"/"extraction-audit-a"
            snapshot = state/json.loads((audit/"passed.json").read_text())["snapshot"]
            (snapshot/"usage/extra.parquet").touch()
            cmd("pilot",error="audit hashes differ")
            (snapshot/"usage/extra.parquet").unlink()
            reader = exp/"trace.py"
            original_reader = reader.read_bytes()
            reader.write_bytes(original_reader+b"\n")
            cmd("pilot",error="audit hashes differ")
            reader.write_bytes(original_reader)
            cmd("pilot")
            pilot = results/"cpu"/"pilot-a"
            pilot_diag = json.loads((pilot/"diagnostics.json").read_text())["a"]
            self.assertAlmostEqual(pilot_diag["raw_population_cpu_hours"], pilot_diag["total_cpu_hours"])
            self.assertEqual(cmd("precision"),(pilot/"precision.md").read_text())
            self.assertEqual(json.loads((pilot/"dispersion.json").read_text())["collections"],2)
            for path in (exp/"policies.py",pilot/"ledger.ndjson",pilot/"issues.ndjson",
                         exp/"sql/duckdb/extraction_audit.sql"):
                before = path.read_bytes()
                path.write_bytes(before+b"\n")
                cmd("freeze",error="pilot inputs")
                path.write_bytes(before)
            cmd("freeze",error="pilot-input.json")
            for cell in "abcdefgh":
                cmd("full-audit",cell,resource="memory")
            mem_audit = results/"memory/extraction-audit-a/passed.json"
            original_pass = mem_audit.read_bytes()
            shutil.copy(audit/"passed.json",mem_audit)
            cmd("pilot",resource="memory",error="replays cpu, not memory")
            mem_audit.write_bytes(original_pass)
            config = root/"configs.json"
            config.write_text('[{"joint":true,"cpu":{"second":[24]},"memory":{"observation":"without_cache","memory_block_hours":24}}]')
            mem_snapshot = state/json.loads(original_pass)["snapshot"]
            subprocess.run([sys.executable,"-B","run.py","--configs",config,"--local-extraction",snapshot,
                            "--memory-extraction",mem_snapshot,"--out",state/"joint","--split","odd","--draws","2"],
                           cwd=exp,env=env,check=True)
            tuned = json.loads((state/"joint/tuning.json").read_text())["summaries"][0]
            self.assertEqual(tuned["complete_case"]["matched"],2)
            self.assertLess(tuned["complete_case"]["without_cache"]["E"],tuned["complete_case"]["complete_peak"]["E"])
            self.assertEqual(tuned["oom_proxy"]["a"]["high"]["events"],29)
            cmd("pilot",resource="memory")
            mem_diag = json.loads((results/"memory/pilot-a/diagnostics.json").read_text())["a"]
            self.assertAlmostEqual(mem_diag["raw_population_peak_memory_hours"],
                                   2*pilot_diag["raw_population_cpu_hours"])
            self.assertAlmostEqual(mem_diag["paired_peak_memory_share"],pilot_diag["paired_cpu_share"])
            self.assertIn("0.2 pp",(results/"memory/pilot-a/precision.md").read_text())
            memory_input = results/"memory/pilot-a/pilot-input.json"
            saved_input = memory_input.read_bytes()
            shutil.copy(pilot/"pilot-input.json",memory_input)
            cmd("freeze",error="pilot resource")
            memory_input.write_bytes(saved_input)
            stale = results/"funnel-local/d/memory/funnel.csv"
            original = stale.read_text()
            stale.write_text(original.replace(",3",",4"))
            cmd("freeze",error="planning funnel")
            stale.write_text(original)
            cmd("freeze",error="maintainer-approved")
            approved = hashlib.sha256((root/plan.with_name("memory-extension.md")).read_bytes()).hexdigest()
            cmd("freeze","--approved-design-sha256",approved)
            record = (results/"protocol-freeze.json").read_bytes()
            cmd("freeze",error="FileExistsError")
            self.assertEqual(record,(results/"protocol-freeze.json").read_bytes())
            for path,marker in [(root/plan, "pilot inputs"), (exp/"sql/duckdb/clock.sql", "pilot inputs"),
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
            summary = json.loads((results/"confirmation/cpu/summary.json").read_text())
            joint = json.loads((results/"confirmation/decisions.json").read_text())
            self.assertEqual([s for _,s in joint["sequence"]][1:],["not_reached"]*5)
            comparisons = summary["comparisons"]
            self.assertFalse(comparisons["P"]["pass_gates"])
            self.assertEqual(comparisons["refresh"]["gate_status"],"awaiting_joint_sequence")
            self.assertIn("realized fits, controls, cells (five in confirmation), and week",
                          (results/"confirmation/cpu/report.md").read_text())
            self.assertEqual(summary["development"],dict(b=3,c=3))
            self.assertEqual(set(summary["comparisons"]["P"]["totals"]),set("defgh"))
            # Seal and restore outside the live data tree. Remove every fixture
            # input, audit and snapshot before exercising the restored protocol.
            def bundle(action,cell,folder,*extra,ok=True):
                result = subprocess.run([sys.executable,"-B","cell_bundle.py",action,cell,folder,*extra],
                    cwd=exp,env=env,text=True,capture_output=True)
                self.assertEqual(result.returncode==0,ok,result.stderr)
                return result.stdout.strip()

            seals = {}
            for cell in "abcdefgh":
                folder = root/"sealed"/cell
                seals[cell] = bundle("seal",cell,folder)
                self.assertEqual(bundle("verify-live",cell,folder),seals[cell])
            source = root/"sealed/a"
            bundle("sensitivities","a",source,"--out",root/"before.json")
            live_usage = data/"processed/a/instance_usage/s.parquet"
            original_usage = live_usage.read_bytes()
            live_usage.write_bytes(original_usage+b"changed")
            bundle("verify-live","a",source,ok=False)
            self.assertEqual(bundle("verify","a",source),seals["a"])
            live_usage.write_bytes(original_usage)
            side = source/"receipts/s.json"
            before = side.read_bytes()
            side.write_bytes(before+b" ")
            bundle("verify","a",source,ok=False)
            side.write_bytes(before)
            shutil.rmtree(data/"processed")
            (data/"manifest.tsv").unlink()
            shutil.rmtree(state)
            results.rename(root/"live-results")
            for cell in "abcdefgh":
                folder = root/"restored"/cell
                self.assertEqual(bundle("restore",cell,root/"sealed"/cell,"--out",folder),seals[cell])
            shutil.rmtree(root/"sealed")
            env["ONE_REPORT_BUNDLES"] = str(root/"restored")
            # Revalidate the original freeze with its original pilot artifacts,
            # independently of rebuilding new pilots and a new freeze below.
            for resource in ("cpu","memory"):
                shutil.copytree(root/"live-results"/resource/"pilot-a",results/resource/"pilot-a")
            shutil.copy(root/"live-results/protocol-freeze.json",results/"protocol-freeze.json")
            subprocess.run([sys.executable,"-B","-c","import protocol; protocol.verify_freeze()"],
                           cwd=exp,env=env,check=True)
            shutil.rmtree(results)
            for resource in ("cpu","memory"):
                for cell in "abcdefgh":
                    cmd("full-audit",cell,resource=resource)
                cmd("pilot",resource=resource)
                self.assertEqual((results/resource/"pilot-a/ledger.ndjson").read_bytes(),
                                 (root/"live-results"/resource/"pilot-a/ledger.ndjson").read_bytes())
            cmd("freeze","--approved-design-sha256",approved)
            cmd("confirm")
            for resource in ("cpu","memory"):
                ledger_file = Path("confirmation")/resource/"ledger.ndjson"
                self.assertEqual((results/ledger_file).read_bytes(),(root/"live-results"/ledger_file).read_bytes())
            bundle("sensitivities","a",root/"restored/a","--out",root/"after.json")
            self.assertEqual((root/"before.json").read_bytes(),(root/"after.json").read_bytes())
            sensitivity = json.loads((root/"after.json").read_text())
            cache = sensitivity["cache"]
            self.assertEqual((cache["accepted_windows"],cache["missing_or_invalid_windows"],
                              cache["matched_job_weeks"]),(87,3,6))
            self.assertEqual(cache["coverage"]["peak"],cache["coverage"]["without_cache"])
            self.assertLess(cache["grid_totals"]["without_cache"]["(1.0, 1.0)"]["reservation"],
                            cache["grid_totals"]["peak"]["(1.0, 1.0)"]["reservation"])
            self.assertEqual(sensitivity["oom_proxy"]["high"],dict(events=29,eligible=58,excluded=0,fraction=.5))
            self.assertEqual(sensitivity["oom_proxy"]["below"],dict(events=0,eligible=29,excluded=0,fraction=0))
            with (exp/"policies.py").open("a") as f:
                f.write("\n# fixture drift\n")
            cmd("confirm",error="pilot inputs")
