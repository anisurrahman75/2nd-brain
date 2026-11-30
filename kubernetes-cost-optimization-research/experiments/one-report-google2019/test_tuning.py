"""End-to-end checks of the storage migration and development sweep."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run
from resources import development_profiles
from test_properties import fixture
from testsupport.legacy_spool import Spool as LegacySpool


class Tuning(unittest.TestCase):
    def test_spool_output_bytes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shard = root / "rows"
            rows = fixture(17)
            usage = next(r for r in rows if r["kind"] == "usage")
            usage["payload"]["cpu"] = "0.01500000000000000000000000001"
            rows.append(usage)
            rows.append(dict(usage, payload=json.dumps(dict(usage["payload"],
                             disposition="overlap", shorter_valid=False))))
            shard.write_text("".join(json.dumps(row) + "\n" for row in rows))
            for cls, out in [(LegacySpool, "old"), (run.Spool, "new")]:
                with patch.object(run, "Spool", cls):
                    run.main(["--fixture-input", str(shard), "--out", str(root/out), "--draws", "3"])
            for artifact in (root/"old").iterdir():
                self.assertEqual(artifact.read_bytes(), (root/"new"/artifact.name).read_bytes(), artifact.name)

    def test_shared_reads_and_independent_scores(self):
        configs = [{}, dict(taus=[.75, .98], second=[2, 6], eps=.03, gamma=.02, n0=.5, eta=2)]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shard = root/"rows"
            shard.write_text("".join(json.dumps(row) + "\n" for row in fixture(12)))
            def sweep(configs):
                path = root/"configs"
                path.write_text(json.dumps(configs))
                with patch.object(run, "week", wraps=run.week) as reads:
                    run.main(["--fixture-input", str(shard), "--out", tmp, "--draws", "3",
                              "--configs", str(path), "--split", "odd"])
                return json.loads((root/"tuning.json").read_text())["summaries"], reads.call_count
            both, n = sweep(configs)
            for i, config in enumerate(configs):
                separate, reads = sweep([config])
                self.assertEqual(separate, [both[i]])
                self.assertEqual(reads, n)
            run.main(["--fixture-input", str(shard), "--out", tmp, "--draws", "3"])
            summary = json.loads((root/"summary.json").read_text())
            comparison = summary["comparisons"]["P"]
            comparison.pop("gate_reached")
            self.assertEqual(both[0]["comparison"], comparison)
            self.assertEqual(both[0]["pooled"], summary["pooled"])
            self.assertIn(both[1]["pooled"][0], configs[1]["taus"])

    def test_rejects_sealed_cells_before_loading_rows(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root/"config"
            config.write_text("[{}]")
            for cell in "defgh":
                (root/"snapshot.json").write_text(json.dumps(dict(cell=cell)))
                with self.assertRaises(SystemExit), redirect_stderr(StringIO()), patch("run.Spool") as spool:
                    run.main(["--configs", str(config), "--local-extraction", tmp, "--out", tmp])
                spool.assert_not_called()
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                run.main(["--configs", str(config), "--phase", "confirm", "--local-extraction", tmp, "--out", tmp])
        for invalid in [{"name":"cpu"}, {"eps":2}, {"taus":[]}, {"gamma":-1}]:
            with self.assertRaises(ValueError):
                development_profiles([invalid])
