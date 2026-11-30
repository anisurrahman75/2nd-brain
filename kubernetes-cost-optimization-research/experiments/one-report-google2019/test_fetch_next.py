"""Exercise the downloader's real listing, projection and publication offline."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "data/google-clusterdata-2019/v3/fetch.sh.next"
CLI = os.environ.get("DUCKDB", str(ROOT / ".state/bin/duckdb"))


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class FetchNextTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.script = shutil.copy2(SCRIPT, self.root)
        origin = self.root / "origin"
        bucket = "clusterdata_2019_a"
        (origin / bucket).mkdir(parents=True)
        shard = origin / bucket / "collection_events-0.parquet.gz"
        subprocess.run([CLI, "-c", f"COPY (SELECT 1 AS id) TO '{shard}' (FORMAT PARQUET)"],
                       cwd=self.root, check=True, capture_output=True)
        data = shard.read_bytes()
        md5 = base64.b64encode(hashlib.md5(data).digest()).decode()
        listing = origin / "storage/v1/b" / bucket / "o"
        listing.parent.mkdir(parents=True)
        listing.write_text(json.dumps({"items": [
            {"name": shard.name, "md5Hash": md5, "size": str(len(data))}
        ]}))
        self.manifest = self.root / "manifest.tsv"
        self.row = f"a\tcollection_events\t{shard.name}\t{md5}\t{len(data)}\t1\n"
        # Even a regression to a hardcoded HTTPS URL cannot make a network request.
        curl = self.root / "curl"
        curl.write_text('#!/bin/sh\nexec "$LOCAL_CURL" -q --proto "=file" "$@"\n')
        curl.chmod(0o755)
        self.env = dict(os.environ, DUCKDB=shutil.which(CLI), LOCAL_CURL=shutil.which("curl"),
                        BUCKET_BASE=origin.as_uri(), PATH=str(self.root) + ":" + os.environ["PATH"])

    def fetch(self, success):
        result = subprocess.run([self.script, "collection_events", "a", "1"],
                                env=self.env, cwd=self.root, text=True,
                                capture_output=True, timeout=20)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertEqual("done collection_events a" in result.stdout.splitlines(), success)

    def check_resume(self):
        for _ in range(2):
            self.fetch(True)
            self.assertEqual(self.manifest.read_text(), self.row)

    def test_resume_after_missing_manifest_without_raw(self):
        self.fetch(True)
        self.manifest.unlink()
        (self.root/"origin/clusterdata_2019_a/collection_events-0.parquet.gz").unlink()
        self.check_resume()

    def test_failed_conversion(self):
        wrapper = self.root/"broken-duckdb"
        wrapper.write_text('#!/bin/bash\n[[ "$*" != *"dest.part"* && "$*" != *".parquet.part"* ]] || exit 1\nexec "$REAL_DUCKDB" "$@"\n')
        wrapper.chmod(0o755)
        self.env.update(REAL_DUCKDB=self.env["DUCKDB"],DUCKDB=str(wrapper))
        self.fetch(False)
        self.assertFalse(self.manifest.exists())
        self.env["DUCKDB"] = self.env["REAL_DUCKDB"]
        self.check_resume()

    def test_legacy_event_multiset(self):
        # Keep identical counts while replacing an eligible event by a duplicate.
        source = self.root/"origin/clusterdata_2019_a/instance_events-0.parquet.gz"
        listing = self.root/"origin/storage/v1/b/clusterdata_2019_a/o"
        base = self.root/"processed/a"
        base.mkdir(parents=True)
        subprocess.run([CLI,"-c",f"""COPY (SELECT i collection_id,0 AS time,3 AS type,0 scheduling_class,
            0 missing_type,0 collection_type,0 priority,0 alloc_collection_id,0 instance_index,
            1 machine_id,0 alloc_instance_index,{{'cpus':.5,'memory':.2}} resource_request
            FROM range(1,4)t(i)) TO '{source}' (FORMAT parquet);
            COPY (SELECT 9 collection_id) TO '{base}/short_collections.parquet';
            COPY (SELECT 3 collection_id) TO '{base}/recovered_collections.parquet';"""],check=True)
        md5 = base64.b64encode(hashlib.md5(source.read_bytes()).digest()).decode()
        listing.write_text(json.dumps(dict(items=[dict(name=source.name,md5Hash=md5,size=str(source.stat().st_size))])))
        def events(recover=False):
            return subprocess.run([self.script,"instance_events","a","1"],env=dict(self.env,RECOVER=str(int(recover))),
                                  capture_output=True,text=True)
        result = events(True)
        self.assertEqual(result.returncode,0,result.stderr)
        result = events()
        self.assertEqual(result.returncode,0,result.stderr)
        target = base/"instance_events/instance_events-0.parquet"
        receipt = Path(str(target)+".receipt")
        self.assertIn(md5,receipt.read_text())
        receipt.unlink()
        subprocess.run([CLI,"-c",f"""CREATE TABLE old AS FROM '{target}';
            COPY (SELECT * REPLACE (1 AS collection_id) FROM old) TO '{target}'"""],check=True)
        result = events()
        self.assertNotEqual(result.returncode,0)
        self.assertIn("source multiset differs",result.stderr)
        self.assertNotIn("done instance_events a",result.stdout)
        self.assertFalse(receipt.exists())

    def test_failed_rename(self):
        stub = self.root / "mv"
        stub.symlink_to(shutil.which("false"))
        self.fetch(False)
        self.assertFalse(self.manifest.exists())
        stub.unlink()
        self.check_resume()

    def test_failed_manifest_write(self):
        self.manifest.symlink_to("/dev/full")  # open succeeds, write returns ENOSPC
        self.fetch(False)
        self.manifest.unlink()
        self.check_resume()

    def test_failed_raw_cleanup(self):
        stub = self.root / "rm"
        stub.symlink_to(shutil.which("false"))
        self.fetch(False)
        stub.unlink()
        self.check_resume()


if __name__ == "__main__":
    unittest.main()
