import csv
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

EXPERIMENT = Path(__file__).resolve().parent
SQL = EXPERIMENT / "sql/duckdb"
CLI = os.getenv("DUCKDB", str(EXPERIMENT.parents[1] / ".state/bin/duckdb"))


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class FunnelTest(unittest.TestCase):
    def query(self, sql):
        with tempfile.TemporaryDirectory() as d:
            result = subprocess.run([CLI, "-batch", "-bail", "-csv"], cwd=d, text=True,
                                    input=(SQL / "clock.sql").read_text()+sql,
                                    capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return list(csv.DictReader(result.stdout.splitlines()))

    def test_clock(self):
        rows = self.query("""
            SELECT hour_index(day_start(7)-1) h, hour_index(day_start(7)) h2,
                   local_clock(origin_us(),'America/New_York') ny,
                   local_clock(origin_us(),'Asia/Singapore') sg;
        """)
        self.assertEqual(rows[0], dict(h="167", h2="168", ny="2019-05-01 03:00:00",
                                       sg="2019-05-01 15:00:00"))

    def test_asof_and_alloc(self):
        # A SUBMIT clears the last generation even when it supplies no CPU.
        setup = (SQL / "setup.sql").read_text().split("CREATE TABLE flags")[0]
        sql = """
        CREATE TABLE part(collection_id BIGINT, instance_index BIGINT, time BIGINT,
                          type INT, machine_id BIGINT, request_cpus DOUBLE,
                          missing_type INT, alloc_collection_id BIGINT);
        INSERT INTO part VALUES
           (1,0,0,0,NULL,1,NULL,0),(1,0,0,3,7,NULL,NULL,0),
           (1,0,day_start(2),10,7,2,NULL,0),(1,0,day_start(4),4,7,NULL,2,0),
           (1,0,day_start(5),0,NULL,NULL,NULL,0),(1,0,day_start(5)+1,3,8,NULL,NULL,0),
           (1,0,day_start(9),4,8,NULL,NULL,0),(1,0,day_start(10),0,NULL,NULL,NULL,0),
           (1,0,day_start(10)+1,9,NULL,3,NULL,0),(1,0,day_start(11),3,9,NULL,NULL,0),
           (1,0,day_start(14),10,9,0,NULL,0),(1,0,day_start(15),10,9,10,3,0),
           (2,0,0,3,7,5,NULL,99),
           (3,0,0,0,NULL,6,NULL,0),(3,0,0,2,NULL,6,NULL,0),
           (1,0,day_start(16),9,NULL,4,NULL,0),
           (1,0,day_start(17),10,9,5,NULL,0);
        """
        bucket = (SQL / "bucket.sql").read_text().replace("DROP TABLE segments;", "")
        histories = setup + sql + (SQL / "segments.sql").read_text() + bucket
        samples = self.query(histories+"""
            SELECT day, effective_cpu,active FROM (VALUES (0),(3),(4),(7),(11),(14),(15),(16),(17)) d(day)
            JOIN segments ON time<=day_start(day) AND until_time>day_start(day)
            WHERE collection_id=1 ORDER BY day;
        """)
        self.assertEqual([(float(r["effective_cpu"]),int(r["active"])) for r in samples],
                         [(1,1),(2,1),(2,0),(-1,1),(3,1),(0,1),(-1,1),(4,0),(5,1)])
        warmup = self.query(histories+"""
            SELECT effective_cpu FROM segments WHERE collection_id=3 AND time=0;
        """)
        self.assertEqual(float(warmup[0]["effective_cpu"]), 6)
        rows = self.query(histories+"""
            SELECT collection_id,w,instance_hours,day_mask FROM exposure WHERE collection_id<>3 ORDER BY w;
        """)
        self.assertEqual({r["collection_id"] for r in rows},{"1"})
        self.assertEqual((int(rows[0]["instance_hours"]), int(rows[0]["day_mask"])),
                         (144, 0b1101111))

    def test_download_filter_and_report(self):
        spec = importlib.util.spec_from_file_location("local_funnel", SQL / "run.py")
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            src = work / "processed/a"
            for table in ["instance_events", "collection_events"]:
                (src / table).mkdir(parents=True)
            (work / "manifest.tsv").touch()
            # Job 1 runs throughout. Job 2 loses its report after the issue.
            # Row 3 is an alloc set and row 4 is one of its child tasks.
            fixture = f"""
                COPY (SELECT id AS collection_id, (id=3)::INT AS collection_type,
                       0::BIGINT AS time, 3 AS type, 0 AS instance_index,
                       7 AS machine_id, (id<>1)::INT AS request_cpus, NULL::INT AS missing_type,
                       CASE WHEN id=4 THEN 3 ELSE 0 END AS alloc_collection_id
                      FROM range(1,5) r(id)
                      UNION ALL SELECT 2,0,day_start(14)+1,7,0,7,NULL,NULL,0)
                TO '{src}/instance_events/instances.parquet';
                COPY (SELECT id AS collection_id, (id=3)::INT AS collection_type,
                       0::BIGINT AS time, 0 AS type, 'u' AS "user",
                       'name' || id AS collection_logical_name, 999 AS parent_collection_id,
                       1 AS vertical_scaling, 116 AS priority,
                       CASE WHEN id=4 THEN 3 ELSE 0 END AS alloc_collection_id
                      FROM range(1,5) r(id)) TO '{src}/collection_events/jobs.parquet';
            """
            with patch.object(runner, "DATA", work):
                runner.execute(fixture, ":memory:", work, "a")
                runner.process("a", work, work / "out")
            with (work / "out/funnel.csv").open() as f:
                stages = {r["stage"]: r["count"] for r in csv.DictReader(f)}
            self.assertEqual(float(stages["collection_type_1"]), 1)
            self.assertEqual(float(stages["proxy_download_candidates"]), 2)
            self.assertEqual(float(stages["day7_zero_request_tasks"]), 1)
            self.assertEqual(float(stages["day14_zero_request_tasks"]), 1)
            self.assertEqual(float(stages["candidate_instance_events_rows"]), 3)
            self.assertEqual(float(stages["proxy_day21_priority_116_119"]), 2)
            self.assertEqual(float(stages["proxy_day21_vertical_1"]), 2)
            # Distinct names, connected only through their absent parent.
            self.assertEqual(float(stages["proxy_day21_independent_known_families"]), 1)
            self.assertEqual(float(stages["proxy_day21_related_supported"]), 0)
            self.assertEqual(float(stages["proxy_day21_unrelated_supported"]), 0)
            self.assertEqual(float(stages["proxy_eligible_days7_28"]), 1)
            self.assertEqual(stages["observed_cpu_unit_hours_week_0"], "")
            candidates = work / "out/candidates.parquet"
            self.assertEqual(self.query(f"SELECT * FROM '{candidates}' ORDER BY 1;"),
                             [{"collection_id":"1"}, {"collection_id":"2"}])
