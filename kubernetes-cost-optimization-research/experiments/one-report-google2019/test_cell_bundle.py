"""Endpoint, missingness and episode boundaries for the descriptive proxy."""
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from memory_sensitivities import oom_proxy
from test_duckdb_funnel import CLI
from sql.duckdb.run import execute, quote


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class EpisodeTest(unittest.TestCase):
    def test_first_valid_window_and_competing_terminations(self):
        with TemporaryDirectory() as tmp, patch.dict("os.environ",DUCKDB=str(CLI)):
            work = Path(tmp)
            path = work/"windows.parquet"
            # Same instance and machine, separate episodes. Times below are
            # five-minute units. The second observation cannot reclassify the first.
            execute(f"""COPY (SELECT 1 collection_id,0 instance_index,1 machine_id,
                e*300000000::BIGINT episode_start,s*300000000::BIGINT start_time,
                (s+1)*300000000::BIGINT end_time,t*300000000::BIGINT episode_end,
                t*300000000::BIGINT terminal_time,k terminal_type,known terminal_known,
                peak,assignment assigned_memory FROM (VALUES
                    (0,0,2,5,true,1,1),(0,1,2,5,true,0,1),
                    (3,3,4,7,true,1,1),(6,6,7,6,true,0,1),
                    (9,9,12,7,true,1,1),
                    (15,15,16,7,false,0,1),(18,18,NULL,NULL,false,0,1),
                    (21,21,24,7,true,1,1),(21,22,24,7,true,0,1),
                    (27,27,29,5,true,1,0),(27,28,29,5,true,0,1),
                    (30,30,31,5,true,1,NULL)
                ) v(e,s,t,k,known,peak,assignment)) TO {quote(path)} (FORMAT parquet)""",
                ":memory:",work,"a")
            episodes = work/"episodes.parquet"
            execute(f"""COPY (SELECT DISTINCT collection_id,instance_index,machine_id machine,episode_start,
                episode_end FROM read_parquet({quote(path)}) UNION ALL SELECT 1,0,1,10000000000,11000000000)
                TO {quote(episodes)} (FORMAT parquet)""",":memory:",work,"a")
            result = oom_proxy(path,work,"a",episodes=episodes)
            self.assertEqual(result["high"],dict(eligible=3,events=2,excluded=1,fraction=2/3))
            self.assertEqual(result["below"],dict(eligible=2,events=1,excluded=2,fraction=.5))
            self.assertEqual(result["no_index_reasons"],dict(no_contained_window=1,no_valid_assignment=1))
            self.assertAlmostEqual(result["fraction_difference"],1/6)
            self.assertEqual(result["without_index_window"],2)
