import base64
import hashlib
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from test_duckdb_funnel import CLI, EXPERIMENT

DATA = EXPERIMENT.parents[1]/"data/google-clusterdata-2019/v3"


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class UsageDownloadTest(unittest.TestCase):
    def test_legacy_publication_failures_block_inventory(self):
        from sql.duckdb.run import check_event_shards
        for failure in ("conversion","rename","manifest"):
            with self.subTest(failure=failure), TemporaryDirectory() as tmp:
                root = Path(tmp)
                script = root/"fetch.sh"
                shutil.copy(DATA/"fetch.sh",script)
                source = root/"fixture.parquet"
                subprocess.run([CLI,"-c",f"COPY (SELECT 1 id) TO '{source}'"],check=True)
                if failure=="conversion":
                    source.write_bytes(b"invalid parquet")
                shard = "collection_events-0.parquet.gz"
                listing = dict(name=shard,size=source.stat().st_size,
                               md5Hash=base64.b64encode(hashlib.md5(source.read_bytes()).digest()).decode())
                (root/"listing").write_text(json.dumps(dict(items=[listing])))
                # Supply the listing and bytes locally for both curl invocations.
                curl = root/"curl"
                curl.write_text('#!/bin/bash\nwhile (($#)); do if [[ $1 == -o ]]; then '
                                'cp "$FIXTURE/fixture.parquet" "$2"; exit; fi; shift; done\ncat "$FIXTURE/listing"\n')
                curl.chmod(0o755)
                if failure=="rename":
                    (root/"mv").symlink_to("/bin/false")
                manifest = root/"manifest.tsv"
                if failure=="manifest":
                    manifest.mkdir()
                env = dict(os.environ, PATH=str(root)+":"+os.environ["PATH"],FIXTURE=str(root),DUCKDB=CLI)
                result = subprocess.run([script,"collection_events","a","1"],env=env,capture_output=True,text=True)
                if failure=="conversion":
                    self.assertNotEqual(result.returncode,0)
                    self.assertNotIn("done collection_events",result.stdout)
                rows = list(csv.reader(manifest.read_text().splitlines(),delimiter="\t")) if manifest.is_file() else []
                with self.assertRaisesRegex(ValueError,"incomplete or duplicate manifest"):
                    check_event_shards(root/"processed/a","a","collection_events",rows,root)

    def test_incremental_provenance_and_population(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root/"instance_usage-0.parquet.gz"
            base = root/"processed/a/instance_usage"
            old, new = (root/f"{n}.parquet" for n in ("old","new"))
            sql = f"""CREATE TABLE src AS SELECT 600000000::BIGINT + CASE WHEN i=3 THEN 86250000000 ELSE 0 END AS start_time,
                start_time+300000000 AS end_time,
                i collection_id,0 instance_index,1 machine_id,(i=3)::INT alloc_collection_id,
                0 alloc_instance_index,0 collection_type,{{'cpus':i,'memory':CASE WHEN i<>1 THEN i/10 END}} average_usage,
                {{'cpus':i,'memory':CASE WHEN i<>3 THEN i/5 END}} maximum_usage,{{'cpus':i,'memory':NULL}} random_sample_usage,
                i/4 assigned_memory,i/100 page_cache_memory,1 sample_rate FROM range(1,4)t(i);
                COPY src TO '{raw}' (FORMAT parquet);
                COPY (SELECT 1 collection_id) TO '{old}';
                COPY (SELECT i collection_id FROM range(1,3)t(i)) TO '{new}';"""
            subprocess.run([CLI,"-bail","-c",sql],check=True)
            md5 = base64.b64encode(hashlib.md5(raw.read_bytes()).digest()).decode()
            row = f"a\tinstance_usage\t{raw.name}\t{md5}\t{raw.stat().st_size}"
            (root/"expected.tsv").write_text(row+"\n")
            cmd = ["bash",str(DATA/"fetch_usage.sh"),"a",str(new),str(root/"expected.tsv"),
                   "--data",str(root),"--bucket",str(root)]
            env = dict(os.environ, DUCKDB=CLI)
            # CPU-only legacy shards cannot be extended with memory.
            withdrawn = subprocess.run(cmd+["--old-candidates",str(old)],env=env,capture_output=True,text=True)
            self.assertNotEqual(withdrawn.returncode,0)
            self.assertIn("withdrawn",withdrawn.stderr)
            # Conversion and publication failures must leave the shard retryable.
            broken = subprocess.run(cmd,env=dict(env,DUCKDB="/bin/false"),capture_output=True,text=True)
            self.assertNotEqual(broken.returncode,0)
            self.assertNotIn("done instance_usage",broken.stdout)
            base.mkdir(parents=True,exist_ok=True)
            blocked = base/"instance_usage-0.parquet"
            blocked.mkdir()
            broken = subprocess.run(cmd,env=env,capture_output=True,text=True)
            self.assertNotEqual(broken.returncode,0)
            self.assertNotIn("done instance_usage",broken.stdout)
            blocked.rmdir()
            subprocess.run(cmd,env=env,check=True)
            # Simulate interruption between the data renames and receipt publication.
            receipt = base/"instance_usage-0.json"
            saved = receipt.read_bytes()
            receipt.unlink()
            verify = [str(DATA/"verify_provenance"),"a",str(new),str(root/"expected.tsv"),"--data",str(root)]
            incomplete = subprocess.run(verify,env=env,capture_output=True,text=True)
            self.assertNotEqual(incomplete.returncode,0)
            self.assertIn("missing provenance",incomplete.stderr)
            # A shard without its receipt is never silently reused or overwritten.
            orphan = subprocess.run(cmd,env=env,capture_output=True,text=True)
            self.assertNotEqual(orphan.returncode,0)
            self.assertIn("without provenance",orphan.stderr)
            receipt.write_bytes(saved)
            def query(sql):
                return subprocess.check_output([CLI,"-noheader","-list","-c",sql],text=True).strip()
            self.assertEqual(query(f"SELECT string_agg(collection_id::VARCHAR,',' ORDER BY collection_id) FROM '{base}/*.parquet'"),"1,2")
            self.assertEqual(query(f"SELECT avg_mem,max_mem,assigned_memory,page_cache_memory FROM '{base}/*.parquet' "
                                   "WHERE collection_id=2"),"0.2|0.4|0.5|0.02")
            self.assertEqual(query(f"SELECT sum(observed_us)::BIGINT,sum(cpu_us)::BIGINT,round(sum(mem_us)),round(sum(peak_mem_us)),"
                                   f"sum(measured_peak_mem_us)::BIGINT,sum(measured_mean_mem_us)::BIGINT FROM '{base.parent}/usage_population/*.parquet'"),
                             "900000000|1800000000|150000000.0|180000000.0|600000000|600000000")
            days = query(f"SELECT day,observed_us FROM '{base.parent}/usage_population/*.parquet' "
                         "WHERE allocation='child' ORDER BY day")
            self.assertEqual(days.splitlines(),["0|150000000","1|150000000"])
            strata = query(f"SELECT candidate,allocation,sum(cpu_us)::BIGINT FROM '{base.parent}/usage_population/*.parquet' GROUP BY ALL ORDER BY 1")
            self.assertEqual(strata.splitlines(),["false|child|900000000","true|top_level|900000000"])
            subprocess.run(cmd,env=env,check=True)
            subprocess.run(verify,env=env,check=True)
            extra = base.parent/"instance_usage_extra"
            extra.mkdir()
            orphan = extra/"old.parquet"
            orphan.touch()
            self.assertNotEqual(subprocess.run(verify,env=env,capture_output=True).returncode,0)
            orphan.unlink()
            new.write_bytes(old.read_bytes())
            mismatch = subprocess.run(cmd,env=env,capture_output=True,text=True)
            self.assertNotEqual(mismatch.returncode,0)
            self.assertIn("provenance differs",mismatch.stderr)
