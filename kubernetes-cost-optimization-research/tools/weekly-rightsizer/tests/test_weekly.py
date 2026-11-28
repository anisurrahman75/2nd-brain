import json
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from replay import FIRST, FixtureKubernetes, FixturePrometheus, issue
from weekly_rightsizer.engine import Settings, select
from weekly_rightsizer.inputs import SPAN, inventory, observations
from weekly_rightsizer.paper import GRID, policies


class WeeklyReportTests(unittest.TestCase):
    def test_two_issues_and_retry(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first = issue(root, FIRST)
            state = json.loads((root / "state.json").read_text())
            key = "Deployment/web"
            row = first["workloads"][key]
            self.assertEqual(row["replicas"], 2)
            self.assertAlmostEqual(row["observed_pod_hours"], 336)
            self.assertAlmostEqual(row["current_cores"], .6)
            self.assertEqual(row["policy"], row["pooled_policy"])
            self.assertIsNone(row["estimated_shortfall_risk"])
            self.assertEqual(row["closed_weeks"], 0)
            archive = state["pending"][key]
            self.assertEqual(len(archive["schedules"]), 12)
            sched = archive["schedules"][GRID.index(row["policy"])]
            self.assertAlmostEqual(row["expected_reserved_cpu_hours_saved"], 2*(168*.6-sum(sched)))
            self.assertEqual(row["changes"], sum(a != b for a,b in zip([.6]+sched,sched)))
            self.assertEqual(len(row["blocks"]), 7*row["policy"][1])

            when = FIRST + SPAN
            second = issue(root, when)
            saved = (root / "state.json").read_bytes()
            state = json.loads(saved)
            self.assertEqual(second["closes"][key], "scored")
            self.assertEqual(second["workloads"][key]["closed_weeks"], 1)
            self.assertEqual(second["workloads"][key]["prior_workloads"], 1)
            own, = state["history"]["deployment-1"]
            peer, = state["history"]["statefulset-1"]
            actual = observations(FixturePrometheus(), when, inventory(FixtureKubernetes()))[key]
            personal = {}
            prior = {}
            for p, schedule, stored, donor in zip(GRID, archive["schedules"], own["scores"], peer["scores"]):
                expected = policies.score(schedule, .6, actual, archive["scale"])
                self.assertEqual(stored, vars(expected))
                personal[p] = expected.pair
                prior[p] = Fraction(donor["hits"], donor["count"]), donor["cost"]
            pooled, _ = policies.choose(prior)
            estimate = policies.shrink(prior, personal)
            chosen, _ = policies.choose(estimate, pooled)
            row = second["workloads"][key]
            self.assertEqual(row["policy"], chosen)
            self.assertAlmostEqual(row["estimated_shortfall_risk"], float(estimate[chosen][0]))
            issue(root, when)
            self.assertEqual(json.loads(saved), json.loads((root / "state.json").read_bytes()))
            dest = root / "reports" / str(when)
            self.assertEqual(json.loads((dest / "report.json").read_text()), state["report"])
            self.assertIn("Deployment/web", (dest / "report.md").read_text())
            self.assertIn("weekly_rightsizer_changes", (dest / "report.prom").read_text())

    def test_missing_usage_and_heterogeneous_requests(self):
        kube = FixtureKubernetes()
        kube.resources["pods"][0]["spec"]["containers"][0]["resources"]["requests"]["cpu"] = "450m"
        live = inventory(kube)
        self.assertIsNone(live["Deployment/web"].request)
        prom = FixturePrometheus()
        fetch = prom.fetch
        def missing(url):
            result = fetch(url)
            if "container_cpu_usage_seconds_total" in url:
                result["data"]["result"] = []
            return result
        prom.fetch = missing
        week = observations(prom, FIRST, live)["Deployment/web"]
        self.assertGreater(week.running, 0)
        self.assertFalse(week.usable)
        self.assertEqual(week.exposure, 0)

    def test_history_without_peers(self):
        scores = [dict(hits=0, count=10, r=12-i/2, time=12, changes=0) for i in range(12)]
        row = select([dict(scale=1, scores=scores)], [], Settings())
        self.assertEqual(row["policy"], GRID[-1])
        self.assertEqual(row["estimated_shortfall_risk"], 0)


if __name__ == "__main__":
    unittest.main()
