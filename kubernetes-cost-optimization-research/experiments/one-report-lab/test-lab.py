import csv
import json
import subprocess
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from analyze import analyze
from controller import ARMS, control, resources
from load import arrivals
from run import HERE, METHODS, order, select


class FakeAPI:
    def __init__(self, effective=True, reason="Deferred"):
        self.reason = reason
        self.now = 0
        self.effective = effective
        self.calls = 0

    def sleep(self, delta):
        self.now += delta

    def __call__(self, verb, *args):
        if verb == "patch":
            assert "--subresource=resize" in args
            self.desired = json.loads(args[args.index("-p")+1])["spec"]["containers"][0]["resources"]
            return '{"metadata":{"generation":2}}'
        self.calls += 1
        condition = dict(type="PodResizePending", reason=self.reason, status="True", observedGeneration=2)
        effective = self.effective and self.calls >= 3
        status = dict(state={"running": {}}, restartCount=0,
                      resources=self.desired if effective else resources(100, ARMS[0]))
        return json.dumps(dict(status=dict(observedGeneration=2, containerStatuses=[status],
                                           conditions=[condition, dict(condition, observedGeneration=1)]
                                           if not effective else [])))


class LabTest(unittest.TestCase):
    def test_effective_and_pending(self):
        for arm in ARMS:
            api = FakeAPI()
            rows = []
            control([100, 150, 150], 100, arm, 4, 0, rows.append, api, lambda: api.now, api.sleep)
            row, = rows
            self.assertEqual((row["requested_s"], row["effective_s"]), (4, 6))
            self.assertEqual(len(row["conditions"][0]["values"]), 1)
            self.assertEqual(api.desired, resources(150, arm))

    def test_unresolved_and_rejection(self):
        api = FakeAPI(False, reason="Infeasible")
        rows = []
        control([150, 160], 100, ARMS[0], 3, 0, rows.append, api, lambda: api.now, api.sleep)
        self.assertEqual([r["requested_s"] for r in rows], [0, 3])
        self.assertTrue(all(r["outcome"] == "unobserved-by-boundary" for r in rows))
        self.assertEqual(rows[0]["conditions"][0]["values"][0]["reason"], "Infeasible")

        def reject(*args):
            raise subprocess.CalledProcessError(1, "patch", stderr="refused")
        control([150], 100, ARMS[0], 4, api.now, rows.append, reject, lambda: api.now, api.sleep)
        self.assertEqual(rows[-1]["outcome"], "patch-error")

    def test_schedule_and_blocks(self):
        label, schedules = select(HERE.parent/"one-report-google2019/results/synthetic/ledger.ndjson",
                                  "a", "1", 1815000000000, Decimal("1.01"),
                                  "a5fcad52c28103f6458266e6e893d6d273b95ab5dfc08409a7c3e375beab6568")
        self.assertIn("SYNTHETIC", label)
        self.assertEqual(len(schedules["E"]["hours"]), 168)
        self.assertEqual(schedules["P"]["hours"][0], 8)
        runs = order(4, 20261124)
        self.assertEqual(runs, order(4, 20261124))
        for rep in range(1, 5):
            self.assertCountEqual([(a,m) for r,a,m in runs if r == rep],
                                  [(a,m) for a in ARMS for m in METHODS])

    def test_paired_summary_and_missing_arrival(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            plan = dict(source_label="fixture", hours=1, seconds_per_hour=1, rps=[2]*24,
                        runs=[[1, ARMS[0], m] for m in ("P", "E")])
            (path/"plan.json").write_text(json.dumps(plan))
            for i in (1, 2):
                run = path/f"run-{i:02d}"
                run.mkdir()
                (run/"complete.json").write_text('{"before":{"nr_throttled":2},"after":{"nr_throttled":5}}')
                (run/"resize.ndjson").touch()
                with (run/"requests.csv").open("w") as f:
                    w = csv.writer(f)
                    w.writerow(["due_s", "sent_s", "end_s", "outcome"])
                    for t in arrivals([2]*24, 1, 1):
                        w.writerow([t, t, t+i/8, "200" if not t else "timeout"])
            report = analyze(path)
            self.assertEqual(report["runs"][0]["nr_throttled"], 3)
            self.assertEqual(report["runs"][0]["errors"], 1)
            self.assertIsNone(report["runs"][0]["throttled_usec"])
            self.assertEqual(report["contrasts"][0]["median_difference"], 125)
            with (run/"requests.csv").open("a") as f:
                f.write("0,0,0,200\n")
            with self.assertRaisesRegex(ValueError, "arrival mismatch"):
                analyze(path)
