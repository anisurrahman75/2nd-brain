"""Offline regressions for pre-freeze findings."""
from collections import Counter
from fractions import Fraction
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from trace import ORIGIN, Week
from policies import score
from stats import cell_stats, combine, gate_decision, paired_vector

class ReviewTest(unittest.TestCase):
    def test_exact_gate_boundaries(self):
        w = Week(ORIGIN, [(0, 0, .1, 1/12)], {(0, 0): .1}, 1, 1/12, Counter())
        a, b = [score((v,)*168, v, w, 1) for v in (.1121, .1180)]
        point = cell_stats([paired_vector(a,b)])[0]
        self.assertEqual(point, Fraction(1,20))
        stats = combine([cell_stats([(1,2,d,100,0,0,1,0,1)]) for d in (-20,-20,14,14,17)])
        self.assertEqual(stats[1], Fraction(1,100))
        self.assertEqual(gate_decision(point,[point,point],stats[1:],stats[1:],True),"passed")

    def test_sequence(self):
        from protocol import sequence
        states = {r:dict.fromkeys(("P","refresh","matched"),"passed") for r in ("cpu","memory")}
        order = ["cpu/E-P","memory/E-P","cpu/E-refresh","cpu/E-matched","memory/E-refresh","memory/E-matched"]
        self.assertEqual(list(sequence(states)),order)
        for index,key in enumerate(order):
            resource,method = key.split("/E-")
            states[resource][method] = "inconclusive"
            self.assertEqual(list(sequence(states).values()),
                             ["passed"]*index+["inconclusive"]+["not_reached"]*(5-index))
            states[resource][method] = "passed"

    def test_packaged_cpu(self):
        root = Path(__file__).resolve().parents[2]
        directory = root/"tools/weekly-rightsizer"
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for line in (directory/"Dockerfile").read_text().splitlines():
                if line.startswith("COPY "):
                    *sources,target = line.split()[1:]
                    folder = dest/target.removeprefix("/app/") if target.startswith("/") else dest/"tools/weekly-rightsizer"/target
                    folder.mkdir(parents=True,exist_ok=True)
                    for src in sources:
                        if (root/src).is_dir():
                            shutil.copytree(root/src,folder,dirs_exist_ok=True)
                        else:
                            self.assertIn("!"+src,(directory/"Dockerfile.dockerignore").read_text())
                            shutil.copy(root/src,folder)
            subprocess.run([sys.executable,"-B","-m","weekly_rightsizer","--help"],
                           cwd=dest/"tools/weekly-rightsizer",check=True,capture_output=True)

    def test_environment_drift(self):
        from unittest.mock import patch
        import resources
        with patch.dict(os.environ, ONE_REPORT_RESOURCE="memory"):
            with self.assertRaises(ValueError):
                resources.active()

    def test_droplist_recovery(self):
        from test_duckdb_funnel import CLI, EXPERIMENT
        if not shutil.which(CLI):
            self.skipTest("local DuckDB CLI required")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root/"processed/a"
            (base/"collection_events").mkdir(parents=True)
            script = shutil.copy2(EXPERIMENT.parents[1]/"data/google-clusterdata-2019/v3/droplist.sh",root)
            subprocess.run([CLI,"-c",f"""COPY (FROM (VALUES (1,10,0,NULL),(1,20,6,NULL),
                (2,10,10,3),(2,20,6,NULL),(3,10,0,NULL),(3,20,NULL,NULL),(3,20,6,NULL))
                t(collection_id,time,type,missing_type)) TO '{base}/collection_events/e.parquet';
                COPY (SELECT i collection_id FROM range(1,4)t(i)) TO '{base}/short_collections.parquet'"""],check=True)
            subprocess.run([script,"a"],env=dict(os.environ,DUCKDB=CLI),check=True,capture_output=True)
            ids = subprocess.check_output([CLI,"-list","-noheader","-c",
                f"SELECT collection_id FROM '{base}/recovered_collections.parquet' ORDER BY 1"],text=True)
            self.assertEqual(ids.splitlines(),["2","3"])

    def test_lab_resource_before_conversion(self):
        import json
        lab = Path(__file__).resolve().parents[1]/"one-report-lab"
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"ledger"
            for tags in (dict(resource="memory",unit="normalized_memory"),
                         dict(resource="cpu",unit="normalized_memory"), {}):
                path.write_text(json.dumps(dict(cell="a",id=1,issue=2,**tags)))
                result = subprocess.run([sys.executable,"-B","-c",
                    "from pathlib import Path; from run import select; import sys; "
                    "select(Path(sys.argv[1]),'a','1',2,1)",str(path)],
                    cwd=lab,capture_output=True,text=True)
                self.assertIn("ValueError:",result.stderr)
                self.assertNotIn("KeyError:",result.stderr)
