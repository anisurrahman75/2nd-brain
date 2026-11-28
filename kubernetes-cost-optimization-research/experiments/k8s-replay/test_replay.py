import asyncio
import io
import itertools
import json
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

import run
import service
from measure import arrivals, summarize
from plan import ARMS, METHODS, order, schedule
from render import NAME, PORT, cluster, deployment, shared


class Protocol(unittest.TestCase):
    def test_schedule(self):
        row = {"policy": {"E": [.95, 4]}, "audit": {"starts": {"E": .07}},
               "issued": {"E": [[0, .0701], [6, .0702], [18, .10], [162, .07]]}}
        self.assertEqual(schedule(row, "E", Decimal("1")), {
            "start_m": 70, "events": [dict(offset_s=h*15, block_s=90, cpu_m=m)
                                     for h, m in [(0, 71), (18, 100), (162, 70)]]})
        row["issued"]["E"].append([168, .08])
        with self.assertRaises(ValueError):
            schedule(row, "E", Decimal("1"))

    def test_order(self):
        for repeats in range(3, 6):
            runs = order(17, repeats)
            self.assertEqual(runs, order(17, repeats))
            self.assertNotEqual(runs, order(18, repeats))
            for r in range(1, repeats+1):
                self.assertCountEqual(runs[(r-1)*6:r*6], itertools.product([r], METHODS, ARMS))
        with self.assertRaises(ValueError):
            order(17, 2)

    def test_recorded_results(self):
        metrics = summarize(Path(__file__).with_name("fixtures"), 3, 2)
        self.assertEqual(metrics, dict(offered=6, successes=5, errors=1, throughput_rps=5/3,
                                       p99_ms=550, max_send_lag_ms=2, throttle_intervals=1,
                                       throttle_coverage=1/3, observed_throttled_usec=50))

    def test_render(self):
        worker = cluster()["nodes"][1]
        self.assertEqual(worker["extraPortMappings"][0]["hostPort"], PORT)
        config, service, stress = shared()
        self.assertEqual(service["spec"]["ports"][0]["nodePort"], PORT)
        for arm in ARMS:
            spec = deployment(250, arm)["spec"]
            pod = spec["template"]["spec"]
            self.assertEqual(spec["replicas"], 1)
            self.assertEqual(service["spec"]["selector"], spec["template"]["metadata"]["labels"])
            self.assertEqual(pod["nodeSelector"], stress["spec"]["nodeSelector"])
            self.assertIn(NAME+"-worker", pod["nodeSelector"].values())
            self.assertEqual(pod["volumes"][0]["configMap"]["name"], config["metadata"]["name"])
            self.assertTrue(run.matches(pod["containers"][0]["resources"], 250, arm))
        self.assertNotIn("limits", deployment(250, ARMS[0])["spec"]["template"]["spec"]["containers"][0]["resources"])

    def test_resize_fallback_and_effective_status(self):
        event = dict(cpu_m=250, offset_s=0, block_s=90)
        for fallback in [False, True]:
            current = deployment(250, ARMS[0])["spec"]["template"]
            current["metadata"].update(name="cpu-1", uid="1")
            current["status"] = {"conditions": [{"type": "Ready", "status": "True"}],
                                 "containerStatuses": [{"resources": {"requests": {"cpu": "250m"}}}]}
            def call(*args, obj=None):
                if args[0] == "patch":
                    self.assertIn("--subresource=resize", args)
                    if fallback:
                        raise RuntimeError("unsupported")
                elif args[0] == "apply":
                    current["metadata"].update(obj["spec"]["template"]["metadata"])
            stream = io.StringIO()
            with patch.object(run, "pods", return_value=[current]), patch.object(run, "kube", side_effect=call):
                now = run.time.monotonic()
                result = run.resize(event, ARMS[0], now, now+90, stream)
            self.assertEqual(result, json.loads(stream.getvalue()))
            self.assertEqual(result["status"], "effective")
            self.assertEqual(result["route"], "rollout" if fallback else "in-place")
            self.assertEqual(bool(result["failures"]), fallback)
            self.assertEqual(result["delay_fraction"], result["delay_s"]/90)

    def test_failed_fallback(self):
        stream = io.StringIO()
        with patch.object(run, "pods", return_value=[]), patch.object(run, "kube", side_effect=RuntimeError("failed")):
            now = run.time.monotonic()
            result = run.resize(dict(cpu_m=400, offset_s=0, block_s=90), ARMS[0], now, now+90, stream)
        self.assertEqual(result["status"], "unresolved")
        self.assertIsNone(result["effective_s"])
        self.assertEqual(len(result["failures"]), 2)

    def test_overload_returns_503_without_starting_cpu_work(self):
        handler = Mock(path="/work")
        with patch.object(service, "WORK_SLOTS") as slots, patch.object(service.hashlib, "pbkdf2_hmac") as work:
            slots.acquire.return_value = False
            service.Handler.do_GET(handler)
            handler.send_error.assert_called_once_with(503, "CPU workers busy")
            work.assert_not_called()
            slots.release.assert_not_called()

    def test_rollout_waits_for_enacted_allocation(self):
        arm = "limit-equals-request"
        current = deployment(250, arm)["spec"]["template"]
        current["metadata"].update(name="cpu-1", uid="one")
        status = {"resources": run.resources(100, arm)}
        current["status"] = {"conditions": [{"type": "Ready", "status": "True"}],
                             "containerStatuses": [status]}

        def api(*args, obj=None):
            if args[0] == "patch":
                raise RuntimeError("resize rejected")
            current["metadata"].update(obj["spec"]["template"]["metadata"], uid="two")

        def enact(_):
            status.update(resources=run.resources(250, arm))

        with patch.object(run, "pods", return_value=[current]), patch.object(run, "kube", side_effect=api), \
                patch.object(run.time, "sleep", side_effect=enact) as poll:
            now = run.time.monotonic()
            result = run.resize(dict(cpu_m=250, offset_s=0, block_s=90), arm, now, now+90, io.StringIO())
        poll.assert_called_once()
        self.assertEqual(result["effective_evidence"], "container status")
        self.assertEqual(result["status"], "effective")

    def test_identical_offered_arrivals_despite_errors(self):
        async def replay(start, failing):
            async def response(path):
                if failing:
                    raise ConnectionResetError()
                return b"ok"

            log = io.StringIO()
            # Use origins in the past so all open-loop arrivals are due.
            with patch("measure.get", side_effect=response):
                await arrivals(start, 2, 3, log)
            return sorted((json.loads(line) for line in log.getvalue().splitlines()),
                          key=lambda row: row["id"])

        for failing in (True, False):
            rows = asyncio.run(replay(run.time.monotonic() - 10, failing))
            self.assertEqual([(r["id"], r["due_s"]) for r in rows],
                             [(i, i/3) for i in range(6)])
            self.assertTrue(all(bool(r["error"]) == failing for r in rows))
