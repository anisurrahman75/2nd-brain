from argparse import Namespace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from local_rows import duckdb_settings
from test_properties import fixture
import tuning_stages as stages


class TuningStagesTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)

    def test_stage_grids(self):
        configs = stages.configurations
        assert any(24 in c.get("second", []) for c in configs("schedule", "cpu", [{}]))
        memory = configs("schedule", "memory", [{}])
        assert {c.get("memory_block_hours", 168) for c in memory} == {24, 84, 168}
        for stage in stages.STAGES:
            full = configs(stage, "cpu", [{}], paired=True)
            capped = configs(stage, "cpu", [{}], 3, paired=True)
            assert capped == configs(stage, "cpu", [{}], 3, paired=True)
            assert capped[0] == {} and len(capped) == 3 and all(c in full for c in capped)
        assert {"joint": True, "cpu": {}, "memory": {}} in configs("method", "cpu", [{}], paired=True)
        assert {"observation": "without_cache"} in configs("method", "memory", [{}], cache=True)

    def test_top_five_carryover(self):
        report = dict(summaries=[dict(config={"eta": i}) for i in range(7)], ranking=[5, 3, 4, 1, 2, 0])
        parents = [t["config"] for t in stages.finalists(report)]
        candidates = stages.configurations("forecaster", "cpu", parents)
        assert [p["eta"] for p in parents] == [5, 3, 4, 1, 2]
        assert all(dict(p, bandwidth=2, recent_shift=0) in candidates for p in parents)
        assert not any(c.get("eta") == 0 for c in candidates)

    def test_sealed_check_refusal(self):
        tmp_path = self.directory
        for cell in "defgh":
            (tmp_path/"snapshot.json").write_text(json.dumps({"cell":cell}))
            with patch("subprocess.run") as replay, self.assertRaises(SystemExit):
                stages.main(["check", "--resource", "cpu", "--out", str(tmp_path), "--local-extraction", str(tmp_path)])
            replay.assert_not_called()

    def test_resume_and_journal(self):
        tmp_path = self.directory
        shard = tmp_path/"rows"
        shard.write_text("".join(json.dumps(row)+"\n" for row in fixture(12)))
        args = Namespace(resource="cpu", draws=2, split="even")
        source = (["--fixture-input", shard], [], {"fixture": stages.digest(shard)})
        params = (tmp_path, "schedule", [{}, {"eta": 2}], args, source, {})
        first = stages.evaluate(*params)
        with patch("subprocess.run") as replay:
            assert stages.evaluate(*params) == first
            replay.assert_not_called()
            args.draws = 3
            replay.side_effect = RuntimeError("new run")
            with self.assertRaisesRegex(RuntimeError, "new run"):
                stages.evaluate(*params)
        rows = [json.loads(line) for line in (tmp_path/"tuning-log.ndjson").read_text().splitlines()]
        assert len(rows) == 2
        for row in rows:
            assert row["stage"] == "schedule" and row["split"] == "even"
            assert row["date"].endswith("+00:00") and len(row["config_sha256"]) == 64
            assert row["code_sha256"] and row["inputs"] and row["effective_config"]
            assert {"trial_E","registered_P","original","pct_vs_original","pct_vs_P","harms",
                    "comparisons","pass_harms"} <= row["fixed"]["cpu"].keys()

    def test_check_prefers_simpler_after_one_cell_loses_gain(self):
        def trial(config, gain):
            fixed = {"cpu": dict(registered_P=100, trial_E=100-gain, pass_harms=True)}
            return dict(config=config, fixed=fixed, eligible_to_rank=True,
                        fixed_by_cell=dict.fromkeys("abc", fixed))
        search = dict(summaries=[trial({}, 2), trial({"eta": 2}, 10)])
        checked = [trial({}, 2), trial({"eta": 2}, 12)]
        checked[1]["fixed_by_cell"]["c"] = trial({}, 4)["fixed"]
        check = dict(summaries=checked, ranking=[1,0])
        assert stages.decision(search, check)["selected"] == {}
        checked[1]["fixed_by_cell"]["c"] = trial({}, 5)["fixed"]
        assert stages.decision(search, check)["selected"] == {"eta": 2}

    def test_duckdb_budget(self):
        with patch.dict("os.environ", ONE_REPORT_DUCKDB_THREADS="2", ONE_REPORT_DUCKDB_MEMORY="3GB"):
            statement = duckdb_settings(self.directory)
        self.assertIn("SET threads=2;", statement)
        self.assertIn("SET memory_limit='3GB';", statement)
