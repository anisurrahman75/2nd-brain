import unittest

import study


class SyntheticStudyTests(unittest.TestCase):
    def test_generator_controls(self):
        args = (42, "eval", 0)
        for week in range(1, 4):
            common = study.series(*args, week, "homogeneous", 1)
            self.assertEqual(common, study.series(*args, week, "heterogeneous", 0))
            self.assertEqual(common, study.series(*args, week, "homogeneous", 1))
            self.assertEqual(study.series(*args, week, "freshness", 1),
                             study.series(42, "eval", 1, week, "freshness", 1))
            stationary = study.series(*args, week, "heterogeneous", 1)
            reversal = study.series(*args, week, "nonstationary", 1)
            self.assertEqual(stationary == reversal, week < 3)

    def test_synthetic_exposure_and_cutoff(self):
        hist = study.make_week([.4]*168, 1)
        self.assertTrue(hist.usable)
        with self.assertRaises(ValueError):
            study.Forecast(hist, study.time_at(3), "UTC")
        forecast = study.Forecast(hist, study.time_at(2), "UTC")
        self.assertEqual(len(study.GRID), 12)
        result = study.score(forecast.schedule((.95, 2)), .3, hist, forecast.scale)
        self.assertEqual((result.hits, result.count, result.time, result.changes), (0, 168, 168, 1))
        self.assertAlmostEqual(result.cost, 1.005)

    def test_shared_shocks_leave_no_own_signal(self):
        result = study.simulate(123, 2, "freshness", 1)
        self.assertEqual(result["cold_equal"], 2)
        for peer in ("refresh", "matched"):
            gain, excess, _, changes = result["contrasts"]["E/"+peer]
            self.assertEqual((gain, excess, changes), (0, 0, 0))
            self.assertEqual(result["frequency"]["E"], result["frequency"][peer])
            self.assertEqual(result["contrasts"]["E/P"], result["contrasts"][peer+"/P"])


if __name__ == "__main__":
    unittest.main()
