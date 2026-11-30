"""Memory replay: profile, schedules, gates, extraction projection and end-to-end replay.

Policy modules bind the resource profile at import, so memory behaviour runs in a child
interpreter with ONE_REPORT_RESOURCE=memory. The CPU suite runs in this process unchanged.
"""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest

from test_duckdb_funnel import CLI

EXPERIMENT = Path(__file__).resolve().parent


def child(code, resource="memory", check=True):
    env = dict(os.environ, ONE_REPORT_RESOURCE=resource, DUCKDB=CLI)
    result = subprocess.run([sys.executable, "-B", "-c", textwrap.dedent(code)], cwd=EXPERIMENT,
                            env=env, capture_output=True, text=True)
    if check and result.returncode:
        raise AssertionError(f"{resource} child failed:\n{result.stderr}")
    return result


class MemoryProfileTest(unittest.TestCase):
    def test_cpu_profile_is_the_registered_protocol(self):
        child("""
            from fractions import Fraction
            from policies import GRID, EPS, TAUS
            from resources import CPU, PROFILE
            assert PROFILE is CPU
            assert TAUS == (.80, .90, .95, .99)
            assert GRID == tuple((q,k) for q in reversed(TAUS) for k in (1,2,4))
            assert EPS == Fraction(1,20) and CPU.harm_limits == (.01,0,1)
        """, resource="cpu")

    def test_unknown_resource_is_rejected(self):
        result = child("import resources", resource="disk", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown ONE_REPORT_RESOURCE", result.stderr)

    def test_grid_gates_and_tracker(self):
        child("""
            from fractions import Fraction
            from policies import GRID, EPS, TAUS, choose, snap, track
            from stats import gate_decision
            assert TAUS == (.95, .99, .995, 1.0)
            assert len(GRID) == 12 and GRID[0] == (1.0, 1.0) and GRID[-1] == (.95, 1.2), GRID
            assert EPS == Fraction(1, 100)
            # Feasibility uses the 1% memory target, not CPU's 5%.
            vector = {p: (Fraction(3, 100), 1.0) for p in GRID}
            vector[(.99, 1.1)] = (Fraction(1, 100), 2.0)
            assert choose(vector) == ((.99, 1.1), False)
            # The tracker stays inside the memory grid and snaps to it, midpoint ties upward.
            assert track(.95, Fraction(0)) == .95 and track(1.0, Fraction(1, 2)) == 1.0
            assert snap(.997) == .995 and snap(.9975) == 1.0 and snap(.97) == .99 and snap(.969) == .95
            # A 0.5-point frequency bound passes CPU's 1-point gate but not memory's 0.2-point gate.
            assert gate_decision(.08, (.06, .10), (0, -1, 0), (.005, 0, 0), True) == "inconclusive"
            assert gate_decision(.08, (.06, .10), (0, -1, 0), (.001, 0, 0), True) == "passed"
            assert gate_decision(.04, (.02, .06), (0, -1, 0), (.001, 0, 0), True) == "point_criterion_unmet"
        """)
        child("""
            from stats import gate_decision
            assert gate_decision(.08,(.06,.10),(0,-1,0),(.005,0,0),True) == "passed"
        """, resource="cpu")

    def test_weekly_schedule_with_headroom(self):
        child("""
            from decimal import Decimal, ROUND_CEILING
            from policies import GRID, Forecast, ZONES
            from synthetic import rows
            from trace import load_rows, time_at, week
            jobs = load_rows(rows())
            history = next(w for w in (week(job, 0) for job in jobs.values()) if w.usable)
            forecast = Forecast(history, time_at(1), ZONES["a"])
            for policy in GRID:
                schedule = forecast.schedule(policy)
                assert len(schedule) == 168 and len(set(schedule)) == 1, (policy, set(schedule))
            for q in (.95, .99, .995, 1.0):
                base = max(forecast.cache[q])
                for h in (1.0, 1.1, 1.2):
                    want = (Decimal(str(base)) * Decimal(str(h)) * 10000).to_integral_value(ROUND_CEILING) / 10000
                    assert Decimal(str(forecast.schedule((q, h))[0])) == want, (q, h)
                assert forecast.schedule((q, 1.0)) <= forecast.schedule((q, 1.1)) <= forecast.schedule((q, 1.2))
            # The largest risk level covers every lookback peak before the recent-level shift.
            assert max(forecast.cache[1.0]) >= max(history.peaks.values()) + min(forecast.delta, 0)
            refs = forecast.external
            assert len(set(refs["Autopilot-style"])) == len(set(refs["VPA-style"])) == 1
            assert refs["Autopilot-style"][0] >= max(history.peaks.values())
        """)

    def test_memory_references_follow_their_definitions(self):
        child("""
            from decimal import Decimal
            from policies import memory_targets, rounded
            from trace import HOUR, WEEK
            # Seven daily peaks 1..7, the largest in the most recent day.
            samples = [((d+1)*24*HOUR - HOUR, float(d+1), 1) for d in range(7)]
            refs = memory_targets(samples)
            assert refs["Autopilot-style"][0] == rounded(Decimal("7") * Decimal("1.15"))
            # The decayed 90th percentile of the daily peaks lands on the latest day's peak.
            assert refs["VPA-style"][0] == rounded(Decimal("7") * Decimal("1.15"))
            samples[-1] = (samples[-1][0], 1.0, 1)
            assert refs["VPA-style"][0] > memory_targets(samples)["VPA-style"][0]
        """)


@unittest.skipUnless(shutil.which(CLI), "local DuckDB CLI required")
class MemoryReplayTest(unittest.TestCase):
    def test_synthetic_replay_reports_memory(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"memory"
            env = dict(os.environ, ONE_REPORT_RESOURCE="memory")
            subprocess.run([sys.executable, "-B", str(EXPERIMENT/"run.py"), "--synthetic", "--out", str(out),
                            "--draws", "20"], cwd=EXPERIMENT, env=env, check=True, capture_output=True)
            summary = json.loads((out/"summary.json").read_text())
            self.assertEqual(summary["resource"], "memory")
            self.assertIn("limits 0.002, 0, 1", (out/"report.md").read_text())
            issued = [json.loads(line) for line in (out/"issues.ndjson").read_text().splitlines()]
            issued = [r for r in issued if r["action"] == "issue"]
            self.assertIn("eps 0.01",summary["dose"])
            self.assertTrue(all(r["resource"]=="memory" and r["unit"]=="normalized_memory" for r in issued))
            self.assertTrue(issued)
            for record in issued:
                # Every selectable policy holds one request for the week; at issue, E is P.
                for method, transitions in record["issued"].items():
                    if method != "last-hour":
                        self.assertEqual(len(transitions), 1, (method, transitions))
                self.assertTrue(all(len(t) == 1 for t in record["grid"].values()))
                if record["issue"] == issued[0]["issue"]:
                    self.assertEqual(record["issued"]["E"], record["issued"]["P"])

    def test_extraction_projects_memory_and_replay_checks_resource(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            data = work/"processed/a"
            for table in ("instance_events", "collection_events", "instance_usage"):
                (data/table).mkdir(parents=True)
            t = 600000000 + 86400000000
            ident = 7
            sql = f"""
            COPY (SELECT {ident} AS collection_id) TO '{work}/candidates.parquet';
            COPY (SELECT {ident} AS collection_id,0 AS collection_type,0 AS time,'u' AS "user",
                'n' AS collection_logical_name,0 AS parent_collection_id,1 AS vertical_scaling,
                0 AS alloc_collection_id) TO '{data}/collection_events/c.parquet';
            COPY (SELECT {ident} AS collection_id,0 AS collection_type,0 AS instance_index,5 AS machine_id,
                  NULL::INT AS missing_type,0 AS alloc_collection_id,* FROM (VALUES
                  ({t},0,.5,.25),({t}+1,3,.5,.25)) v(time,type,request_cpus,request_memory))
                TO '{data}/instance_events/e.parquet';
            COPY (SELECT {ident} AS collection_id,0 AS collection_type,0 AS instance_index,5 AS machine_id,
                  0 AS alloc_collection_id,1 AS sample_rate,.4 AS avg_cpu,.11 AS avg_mem,.2 AS max_mem,
                  {t}+1+k*300000000 AS start_time,{t}+1+(k+1)*300000000 AS end_time FROM range(3) r(k))
                TO '{data}/instance_usage/u.parquet';
            """
            subprocess.run([CLI, "-batch", "-bail", "-c", sql], check=True)
            child(f"""
                from pathlib import Path
                from unittest.mock import patch
                from sql.duckdb import extract, run as funnel
                work = Path({str(work)!r})
                shards = sorted((work/"processed/a/instance_usage").glob("*.parquet"))
                with patch.object(extract, "DATA", work), patch.object(funnel, "DATA", work):
                    extract.partition_inputs(work, "a", work/"candidates.parquet", shards)
                    extract.reduce(work, work/"out", "a")
                    extract.finish(work, work/"out", work/"audit", "a", shards, work/"candidates.parquet", "partial")
            """)
            snapshot = json.loads((work/"out/snapshot.json").read_text())
            self.assertEqual(snapshot["resource"], "memory")
            rows = subprocess.check_output([CLI, "-csv", "-c", f"""SELECT DISTINCT cpu, request_cpu
                FROM read_parquet('{work}/out/pieces/*.parquet')"""], text=True)
            # The replay's value column carries peak memory and its request the memory request.
            self.assertEqual(list(csv.DictReader(rows.splitlines())), [dict(cpu="0.2", request_cpu="0.25")])
            args = [sys.executable, "-B", str(EXPERIMENT/"run.py"), "--local-extraction", str(work/"out"),
                    "--input-smoke", "--out"]
            mismatch = subprocess.run(args+[str(work/"cpu-smoke")], cwd=EXPERIMENT, capture_output=True, text=True,
                                      env=dict(os.environ, ONE_REPORT_RESOURCE="cpu", DUCKDB=CLI))
            self.assertNotEqual(mismatch.returncode, 0)
            self.assertIn("replays memory, not cpu", mismatch.stderr)
            clean = work/"clean/experiments"/EXPERIMENT.name
            shutil.copytree(EXPERIMENT,clean,ignore=shutil.ignore_patterns("results","__pycache__"))
            args[2] = str(clean/"run.py")
            self.assertFalse((work/"clean/.state").exists())
            subprocess.run(args+[str(work/"memory-smoke")], cwd=EXPERIMENT, check=True, capture_output=True,
                           env=dict(os.environ, ONE_REPORT_RESOURCE="memory", DUCKDB=CLI))
            smoke = json.loads((work/"memory-smoke/input-smoke.json").read_text())
            self.assertEqual(smoke["rows"]["usage"], 3)


if __name__ == "__main__":
    unittest.main()
